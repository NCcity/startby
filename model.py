"""MODEL: the data of StartBy.

Reads and adds rows in a private Google Sheet with five tabs, reads the list of
courses, asks Google's AI about an assignment, reads a calendar through its link,
and packs our Chrome extension. Only this file and google_account.py talk to Google
and Apple. They do not calculate recommendations.
"""

import base64
import io
import json
import logging
import random
import re
import time
from datetime import date, datetime, timedelta
from itertools import zip_longest
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
from zoneinfo import ZoneInfo

import gspread
import icalendar
import pandas as pd
import recurring_ical_events
import requests
import streamlit as st
from PIL import Image, ImageOps

import config

# The five tables in the sheet and their fields. Each table is one tab.
# plans.type_id refers to task_types, plans.course_id refers to the courses in
# data/courses.csv, and the plan_code in the last three tables refers to plans.
# due_time is the hour of a deadline, such as 14:00. Add new fields only at the end of a list.
TABLES = {
    "task_types": ["type_id", "name", "start_factor"],
    "plans": ["plan_code", "created_at", "course_id", "type_id", "estimated_hours",
              "factor_used", "expected_hours", "deadline", "hours_per_day", "start_by",
              "is_retro", "own_hours", "source", "calendar_code", "due_time"],
    "reports": ["report_id", "submitted_at", "plan_code", "actual_hours", "on_time", "source"],
    "deleted": ["plan_code", "deleted_at"],  # the plans that a user deleted
    "changes": ["plan_code", "changed_at", "deadline", "due_time", "start_by", "course_id",
                "type_id"],  # the plans that the user changed
}

# The rows we write ourselves when a tab is new
FIRST_ROWS = {"task_types": config.TASK_TYPES}

# The tab of every row that we added since the app started. See read_tables.
added_rows = []

EXTENSION = Path(__file__).parent / "extension"  # our Chrome extension for Moodle


class SheetError(Exception):
    """We could not use the Google Sheet. The text is a message for the user."""


class AIError(Exception):
    """We got no estimate from the AI. The text is a message for the user."""

    def __init__(self, message, reason):
        super().__init__(message)
        self.reason = reason  # what really happened, for our team


class CalendarError(Exception):
    """We could not read the user's own calendar. The text is a message for the user."""


def current_time():
    """The time in Israel now, without fractions of a second."""
    return datetime.now(ZoneInfo(config.TIMEZONE)).replace(microsecond=0)


# ---------- Connecting to the sheet ----------

class PatientClient(gspread.HTTPClient):
    """Google accepts only 60 requests a minute from our app. After that, we wait and try again."""

    def request(self, *args, **options):
        for seconds in config.SHEET_PAUSES:
            try:
                return super().request(*args, **options)
            except gspread.exceptions.APIError as error:
                if error.code != 429:  # another problem, so waiting does not help
                    raise
                time.sleep(seconds)
        return super().request(*args, **options)


@st.cache_resource(show_spinner=False)
def open_tabs(tables):
    """Connect to the sheet and return its tabs by name.

    The first time, it also creates the tabs with their headings. If we change TABLES, Streamlit
    runs this function again, because it gets something new.
    """
    key = json.loads(st.secrets["service_account"])
    client = gspread.service_account_from_dict(key, http_client=PatientClient)
    client.set_timeout(config.WAIT_SECONDS)
    sheet = client.open_by_url(st.secrets["sheet_url"])
    tabs = {tab.title: tab for tab in sheet.worksheets()}

    for name, columns in tables.items():
        if name not in tabs:
            tabs[name] = sheet.add_worksheet(name, rows=100, cols=len(columns))
            tabs[name].append_rows([columns] + FIRST_ROWS.get(name, []), value_input_option="RAW")
        else:
            add_new_headings(tabs[name], columns)

    return tabs


def add_new_headings(tab, columns):
    """If we added fields to a table, write their headings after the old ones."""
    old_count = len(tab.row_values(1))
    new_headings = columns[old_count:]
    if new_headings:
        tab.resize(cols=max(tab.col_count, len(columns)))
        first_cell = gspread.utils.rowcol_to_a1(1, old_count + 1)
        tab.update([new_headings], first_cell)


def sheet_problem():
    """Write the real problem in the log for us, and return a friendly one for the user."""
    logging.exception("Could not use the Google Sheet")
    open_tabs.clear()  # connect again next time
    return SheetError("We can't reach our data right now. Please try again in a minute.")


# ---------- Reading ----------

@st.cache_data(ttl=config.CACHE_SECONDS, max_entries=1, show_spinner=False)
def read_tables(number_of_added_rows):
    """All the rows of all our tabs: a dictionary with a DataFrame for each tab.

    We read them with one request, because Google accepts only 60 a minute. The number is there
    for the cache: after every new row it is another number, so we read the sheet again.
    """
    try:
        sheet = open_tabs(TABLES)["plans"].spreadsheet
        answer = sheet.values_batch_get([f"'{name}'" for name in TABLES], {
            "valueRenderOption": "UNFORMATTED_VALUE"})  # numbers as numbers, not as text
        return {name: to_table(tab["values"], TABLES[name])
                for name, tab in zip(TABLES, answer["valueRanges"])}
    except Exception as error:
        raise sheet_problem() from error


def to_table(rows, columns):
    """Turn the rows of a tab into a DataFrame. The first row has the headings."""
    headings, *rows = rows
    # Google leaves out the empty cells at the end of a row, so we fill them in again
    records = [dict(zip_longest(headings, row, fillvalue="")) for row in rows]
    return pd.DataFrame(records, columns=columns)


def read_table(name):
    """All the rows of one tab, as a DataFrame."""
    return read_tables(len(added_rows))[name]


def to_numbers(table, columns):
    """Turn these columns into numbers. Empty or broken cells become missing values."""
    for column in columns:
        table[column] = pd.to_numeric(table[column], errors="coerce")
    return table


def to_dates(table, columns):
    """Turn these columns into dates. Empty or broken cells become missing values."""
    for column in columns:
        # With the format, a cell that somebody changed by hand does not break the other ones
        table[column] = pd.to_datetime(table[column], format="ISO8601", errors="coerce").dt.date
    return table


def to_hours(column):
    """Turn a column into hours such as 14:00. Empty or broken cells become an empty text."""
    hours = pd.to_datetime(column.astype(str), format="%H:%M", errors="coerce")
    return hours.dt.strftime("%H:%M").fillna("")


def to_israel_time(column):
    """Turn a column of saved times into real times, in Israel time."""
    times = pd.to_datetime(column, format="ISO8601", utc=True, errors="coerce")
    return times.dt.tz_convert(config.TIMEZONE)


def load_task_types():
    """The task types a user can choose from."""
    task_types = to_numbers(read_table("task_types"), ["start_factor"])
    return task_types.dropna(subset="start_factor")


@st.cache_data(ttl=config.CACHE_SECONDS, show_spinner=False)
def load_courses():
    """The degrees and their courses, from the file that we made from Reichman's yearbooks.

    A course that belongs to three degrees has three rows, with the same course_id.
    """
    return pd.read_csv(Path(__file__).parent / config.COURSES_FILE)


def load_plans():
    """All plans that nobody deleted, with the last changes of the user.

    Skips rows with impossible hours, in case someone edited the sheet by hand.
    """
    plans = to_numbers(read_table("plans"), ["estimated_hours", "factor_used", "expected_hours",
                                             "hours_per_day", "own_hours"])
    plans = with_changes(to_dates(plans, ["deadline", "start_by"]))
    plans["created_at"] = to_israel_time(plans["created_at"])

    # The first task of a calendar has no calendar code. The calendar gets the task's plan code.
    is_first = plans["calendar_code"] == ""
    plans["calendar_code"] = plans["calendar_code"].mask(is_first, plans["plan_code"])

    possible = plans["estimated_hours"].between(config.MIN_ESTIMATED_HOURS,
                                                config.MAX_ESTIMATED_HOURS)
    is_deleted = plans["plan_code"].isin(deleted_plans())
    return plans[possible & ~is_deleted]


def with_changes(plans):
    """The same plans, but if the user changed one, the last change counts.

    The oldest changes have no course and no kind of task, because then they could not change.
    """
    changes = to_dates(read_table("changes"), ["deadline", "start_by"])
    changes = changes.dropna(subset=["deadline", "start_by"]).set_index("plan_code")
    for field in ["course_id", "type_id"]:
        changes[field] = changes[field].replace("", None)
    for table in [plans, changes]:
        table["due_time"] = to_hours(table["due_time"])

    for field in ["deadline", "due_time", "start_by", "course_id", "type_id"]:
        new = changes[field].dropna().to_dict()  # after many changes, it keeps the last one
        plans[field] = [new.get(plan_code, old)
                        for plan_code, old in zip(plans["plan_code"], plans[field])]
    return plans


def deleted_plans():
    """The codes of the plans that a user deleted."""
    return set(read_table("deleted")["plan_code"])


def load_reports():
    """All reports. Skips rows with impossible hours, like load_plans."""
    reports = to_numbers(read_table("reports"), ["actual_hours"])
    reports["submitted_at"] = to_israel_time(reports["submitted_at"])
    possible = reports["actual_hours"].between(config.MIN_ACTUAL_HOURS, config.MAX_ACTUAL_HOURS)
    return reports[possible]


def load_notebook_factors():
    """The factors from our notebook, or None if there is no file yet."""
    path = Path(__file__).parent / config.FACTORS_FILE
    if not path.exists():
        return None
    factors = pd.read_csv(path)
    factors["cutoff"] = to_israel_time(factors["cutoff"])
    return factors


# ---------- Asking the AI ----------

NO_ANSWER = "The AI can't read the assignment right now. Please try again in a minute."
CANT_OPEN = ("The AI can't open this file. It may be broken or have a password. Take pictures of "
             "the pages instead, or paste the text.")

# What we want to know about each question. The AI fills in the fields in this order.
QUESTION_FIELDS = {
    "name": {"type": "string", "description": "The number of the question, such as 2b"},
    "work": {"type": "string", "description": "What to do, in 3 to 8 words"},
    "level": {"type": "string", "enum": config.LEVELS},
    "steps": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "step": {"type": "string", "description": "What the student does, in 3 to 10 words"},
            "minutes": {"type": "integer"},
        },
        "required": ["step", "minutes"],
    }},
    "trial_and_error": {"type": "integer", "description": "The minutes for trial and error"},
}

# What an answer must look like: a list of questions with these fields
AI_ANSWER = {
    "type": "object",
    "properties": {"questions": {"type": "array", "items": {
        "type": "object",
        "properties": QUESTION_FIELDS,
        "required": list(QUESTION_FIELDS),
    }}},
    "required": ["questions"],
}

# The answer when we only ask what the assignment says about itself
DETAILS_ANSWER = {
    "type": "object",
    "properties": {
        "deadline": {"type": "string", "description": "A day such as 2027-01-10, or an empty text"},
        "course": {"type": "string", "description": "A code from the list, or an empty text"},
        "kind": {"type": "string", "description": "A code from the list"},
    },
    "required": ["deadline", "course", "kind"],
}


def ask_gemini(ai_model, request):
    """Send our request to one of Google's AIs. Returns Google's whole answer."""
    address = f"https://generativelanguage.googleapis.com/v1beta/models/{ai_model}:generateContent"
    key = st.secrets["gemini_key"].strip()
    try:
        return requests.post(address, headers={"x-goog-api-key": key}, json=request,
                             timeout=config.AI_WAIT_SECONDS).json()
    except requests.RequestException as error:  # too slow, no connection, or not a real answer
        return {"error": {"message": f"No answer: {type(error).__name__}"}}


@st.cache_data(max_entries=100, show_spinner=False)  # the same request gets the same answer
def first_answer(request):
    """Ask Google's AIs one after the other, until one of them answers. Returns its text."""
    for ai_model in config.AI_MODELS:
        answer = ask_gemini(ai_model, request)
        if "error" not in answer:
            parts = answer["candidates"][0]["content"]["parts"]  # a long text can have many parts
            return "".join(part.get("text", "") for part in parts)
        problem = answer["error"]
        logging.warning("%s did not answer: %s", ai_model, problem["message"])
        if problem.get("code") == 400 and "API key" not in problem["message"]:
            raise AIError(CANT_OPEN, problem["message"])  # the other AIs can't open it either
        time.sleep(config.AI_PAUSE_SECONDS)
    raise AIError(NO_ANSWER, problem["message"])


def ask_ai(instructions, thinking, parts, answer_form, read_answer):
    """Ask the AI about an assignment.

    thinking is how long it thinks before it answers. answer_form is what the answer must look
    like, and read_answer is the function that checks the answer and gives us what we need.
    """
    request = {
        "systemInstruction": {"parts": [{"text": instructions}]},
        "contents": [{"parts": parts}],
        "generationConfig": {
            "thinkingConfig": {"thinkingLevel": thinking},
            "responseMimeType": "application/json",
            "responseJsonSchema": answer_form,
        },
    }
    try:
        return read_answer(json.loads(first_answer(request)))
    except AIError:
        raise
    except Exception as error:
        logging.exception("The AI gave no useful answer")
        first_answer.clear(request)  # forget a broken answer, so the next try asks again
        # Only the kind of error, because its text could show our key
        raise AIError(NO_ANSWER, type(error).__name__) from error


def small_picture(file):
    """A picture as a new JPEG: the right way up, and not larger than the AI needs.

    The new JPEG also leaves out what a phone hides in a picture, such as the place.
    """
    try:
        picture = Image.open(file)
        picture.thumbnail((config.PICTURE_SIZE, config.PICTURE_SIZE))  # keeps the proportions
        picture = ImageOps.exif_transpose(picture)
        if picture.has_transparency_data:  # without a white background, it would become black
            white = Image.new("RGBA", picture.size, "white")
            picture = Image.alpha_composite(white, picture.convert("RGBA"))
        picture = picture.convert("RGB")
    except Exception as error:
        raise AIError("We can't open one of the pictures. Please take it again.",
                      type(error).__name__) from error
    jpeg = io.BytesIO()
    picture.save(jpeg, "JPEG")
    return jpeg.getvalue()


def assignment_parts(files, text):
    """The assignment the way Google wants it: the content of a file as letters, then the text."""
    parts = []
    for file in files:
        if file.name.lower().endswith(".pdf"):
            file_type, content = "application/pdf", file.getvalue()
        else:
            file_type, content = "image/jpeg", small_picture(file)
        letters = base64.b64encode(content).decode()
        parts.append({"inlineData": {"mimeType": file_type, "data": letters}})
    if text:
        parts.append({"text": f"<assignment>\n{text}\n</assignment>"})
    return parts


def read_questions(answer):
    """The questions in the AI's answer. Every question needs all its fields and a known level."""
    for question in answer["questions"]:
        if not set(QUESTION_FIELDS) <= set(question) or question["level"] not in config.LEVELS:
            raise ValueError("The AI left out a field")
    return answer["questions"]


def read_details(answer):
    """The AI's answer with our names for the fields. The deadline is a date, or None."""
    deadline = date.fromisoformat(answer["deadline"]) if answer["deadline"] else None
    return {"deadline": deadline, "course_id": answer["course"], "type_id": answer["kind"]}


def read_assignment(files, text, about, language):
    """The questions of an assignment, with the steps and the minutes of each one.

    files are the pictures and PDFs of the user, and text is what the user pasted. Both can be
    empty. We save nothing of the assignment. The answer is a list of dictionaries.
    """
    task = {"text": f"{about}\nWrite the work and the steps of each question in {language}."}
    questions = ask_ai(config.AI_ROLE, "MEDIUM", [task, *assignment_parts(files, text)],
                       AI_ANSWER, read_questions)
    if not questions:
        raise AIError("We found no questions in this assignment. Is it the right one, and easy "
                      "to read?", "The AI found no questions")
    return questions


def find_details(files, text, today, in_moodle, courses, types):
    """What the assignment says about itself: its deadline, its course and its kind.

    in_moodle is a sentence with what we know from Moodle, or an empty text. courses and types are
    the lists to choose from: dictionaries with the name for each code.
    """
    lists = [f"{code} {name}" for code, name in [*courses.items(), *types.items()]]
    about = "\n".join([f"Today is {today:%A}, {today}.", in_moodle, "Our lists:", *lists])
    return ask_ai(config.DETAILS_ROLE, "LOW", [{"text": about}, *assignment_parts(files, text)],
                  DETAILS_ANSWER, read_details)


# ---------- The user's own calendar ----------

NO_CALENDAR = "We can't read your calendar. Check the link, or type the hours yourself."
WRONG_LINK = ("This is not the right link. From Google, copy the **Secret address in iCal format**: "
              "it contains the word **private**. From Apple, copy the **Share Link**.")


def calendar_problem(link):
    """What to tell the user if we can't read the calendar behind this link.

    Google shows a public address too, which looks the same. It only works if the whole calendar
    is public, so many users copy the wrong one.
    """
    is_the_right_kind = "/private-" in link or ".icloud.com/" in link
    return NO_CALENDAR if is_the_right_kind else WRONG_LINK


def takes_time(event):
    """Is the user busy during this event? Not if it lasts all day, such as a birthday."""
    lasts_all_day = not isinstance(event.start, datetime)
    is_cancelled = event.get("STATUS") == "CANCELLED"
    is_marked_as_free = event.get("TRANSP") == "TRANSPARENT"
    return not (lasts_all_day or is_cancelled or is_marked_as_free)


def israel_time(moment):
    """A time from a calendar, in Israel time. Without a time zone, it is already Israel time."""
    zone = ZoneInfo(config.TIMEZONE)
    return moment.astimezone(zone) if moment.tzinfo else moment.replace(tzinfo=zone)


@st.cache_data(ttl=config.CALENDAR_CACHE_SECONDS, show_spinner=False)
def busy_times(link):
    """The start and the end of every event in a Google or Apple calendar, from today on.

    Whoever has the link can see the whole calendar. So we never save the link or write it in
    the log, and we leave out everything else about the events.
    """
    link = link.replace("webcal://", "https://")  # Apple's links start with webcal
    if not re.fullmatch(config.CALENDAR_LINK, link):
        raise CalendarError(calendar_problem(link))
    today = current_time().date()
    try:
        answer = requests.get(link, timeout=config.WAIT_SECONDS, allow_redirects=False)
        if answer.status_code != 200:  # such as 404: there is no calendar behind this link
            logging.warning("A calendar answered with %s", answer.status_code)
        answer.raise_for_status()
        calendar = icalendar.Calendar.from_ical(answer.content)
        # A weekly lecture is in the calendar only once. This gives us every single one.
        events = recurring_ical_events.of(calendar, skip_bad_series=True).between(
            today, today + timedelta(days=config.LOOK_AHEAD_DAYS))
        return [(israel_time(event.start), israel_time(event.end))
                for event in events if takes_time(event)]
    except Exception as error:
        # Only the kind of error, because its text could show the link
        logging.warning("Could not read a calendar: %s", type(error).__name__)
        raise CalendarError(calendar_problem(link)) from None


# ---------- Adding rows ----------

def new_code(used_codes):
    """A random code that nobody has yet."""
    used_codes = set(used_codes)
    while True:
        code = "".join(random.choices(config.CODE_CHARACTERS, k=config.CODE_LENGTH))
        if code not in used_codes:
            return code


def to_cell(value):
    """A value the sheet can store. Dates become text such as 2027-01-10."""
    if value is None:
        return ""
    if isinstance(value, date):  # this includes times
        return value.isoformat()
    return value


def append_row(name, row):
    """Add one row at the end of a tab. Rows that are already there never change.

    A row is a dictionary of field name and value. A field that is missing stays empty.
    """
    cells = [to_cell(row.get(column)) for column in TABLES[name]]
    try:
        open_tabs(TABLES)[name].append_row(
            cells,
            value_input_option="RAW",  # store exactly what we send
            insert_data_option="INSERT_ROWS",  # always a new row, never over an old one
            table_range="A1",
        )
    except Exception as error:
        raise sheet_problem() from error
    added_rows.append(name)  # so the next read includes the new row


def new_plan_code():
    """A plan code that nobody has yet."""
    return new_code(read_table("plans")["plan_code"])


def save_plan(plan):
    """Save a plan that the controller has already checked."""
    append_row("plans", plan)


def change_plan(task):
    """Save a task that the user changed. Its row in plans stays as it was."""
    append_row("changes", {**task, "changed_at": current_time()})


def delete_plan(plan_code):
    """Delete a plan. Its row stays, because rows never change, but a new row says it is gone."""
    append_row("deleted", {"plan_code": plan_code, "deleted_at": current_time()})


def save_report(report):
    """Save a report that the controller has already checked."""
    report_id = new_code(read_table("reports")["report_id"])
    append_row("reports", {**report, "report_id": report_id, "submitted_at": current_time()})


def save_past_task(plan, report):
    """Save a task that is already done: first its plan, then its report."""
    plan_code = new_plan_code()
    save_plan({**plan, "plan_code": plan_code})
    save_report({**report, "plan_code": plan_code})


# ---------- Our Chrome extension ----------

def pack_extension():
    """Put the files of our Chrome extension into one zip file. Chrome can install it as it is."""
    packed = io.BytesIO()
    with ZipFile(packed, "w", ZIP_DEFLATED) as zip_file:
        for file in EXTENSION.rglob("*"):
            zip_file.write(file, file.relative_to(EXTENSION))
    return packed.getvalue()
