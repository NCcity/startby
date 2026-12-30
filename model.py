"""MODEL: the data of StartBy.

Reads and adds rows in a private Google Sheet with three tabs, reads the list of
courses, and asks Google's AI about an assignment. This is the only file that talks
to Google. It does not calculate recommendations.
"""

import base64
import json
import logging
import random
import time
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import gspread
import pandas as pd
import requests
import streamlit as st

import config

# The three tables in the sheet and their fields. Each table is one tab.
# plans.type_id refers to task_types, plans.course_id refers to the courses in
# data/courses.csv, and reports.plan_code refers to plans.
# Add new fields only at the end of a list.
TABLES = {
    "task_types": ["type_id", "name", "start_factor"],
    "plans": ["plan_code", "created_at", "course_id", "type_id", "estimated_hours",
              "factor_used", "expected_hours", "deadline", "hours_per_day", "start_by",
              "is_retro", "own_hours", "source", "calendar_code"],
    "reports": ["report_id", "submitted_at", "plan_code", "actual_hours", "on_time", "source"],
}

# The rows we write ourselves when a tab is new
FIRST_ROWS = {"task_types": config.TASK_TYPES}


class SheetError(Exception):
    """We could not use the Google Sheet. The text is a message for the user."""


class AIError(Exception):
    """We got no estimate from the AI. The text is a message for the user."""

    def __init__(self, message, reason):
        super().__init__(message)
        self.reason = reason  # what really happened, for our team


def current_time():
    """The time in Israel now, without fractions of a second."""
    return datetime.now(ZoneInfo(config.TIMEZONE)).replace(microsecond=0)


# ---------- Connecting to the sheet ----------

@st.cache_resource(show_spinner=False)
def open_tabs():
    """Connect to the sheet and return its tabs by name.

    The first time, it also creates the tabs with their headings.
    """
    key = json.loads(st.secrets["service_account"])
    client = gspread.service_account_from_dict(key)
    client.set_timeout(config.WAIT_SECONDS)
    sheet = client.open_by_url(st.secrets["sheet_url"])
    tabs = {tab.title: tab for tab in sheet.worksheets()}

    for name, columns in TABLES.items():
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

def read_table(name):
    """All the rows of one tab, as a DataFrame."""
    try:
        rows = open_tabs()[name].get_all_records(
            expected_headers=TABLES[name],
            value_render_option="UNFORMATTED_VALUE",  # numbers as numbers, not as text
            numericise_ignore=["all"],  # a plan code such as 23E45 must stay text
        )
    except Exception as error:
        raise sheet_problem() from error
    return pd.DataFrame(rows, columns=TABLES[name])


def to_numbers(table, columns):
    """Turn these columns into numbers. Empty or broken cells become missing values."""
    for column in columns:
        table[column] = pd.to_numeric(table[column], errors="coerce")
    return table


def to_dates(table, columns):
    """Turn these columns into dates. Empty or broken cells become missing values."""
    for column in columns:
        table[column] = pd.to_datetime(table[column], errors="coerce").dt.date
    return table


def to_israel_time(column):
    """Turn a column of saved times into real times, in Israel time."""
    return pd.to_datetime(column, utc=True, errors="coerce").dt.tz_convert(config.TIMEZONE)


@st.cache_data(ttl=config.CACHE_SECONDS, show_spinner=False)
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


@st.cache_data(ttl=config.CACHE_SECONDS, show_spinner=False)
def load_plans():
    """All plans. Skips rows with impossible hours, in case someone edited the sheet by hand."""
    plans = to_numbers(read_table("plans"), ["estimated_hours", "factor_used", "expected_hours",
                                             "hours_per_day", "own_hours"])
    plans = to_dates(plans, ["deadline", "start_by"])
    plans["created_at"] = to_israel_time(plans["created_at"])

    # The first task of a calendar has no calendar code. The calendar gets the task's plan code.
    is_first = plans["calendar_code"] == ""
    plans["calendar_code"] = plans["calendar_code"].mask(is_first, plans["plan_code"])

    possible = plans["estimated_hours"].between(config.MIN_ESTIMATED_HOURS,
                                                config.MAX_ESTIMATED_HOURS)
    return plans[possible]


@st.cache_data(ttl=config.CACHE_SECONDS, show_spinner=False)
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

# What we want to know about each question. The AI fills in the fields in this order, so it
# thinks about the steps of a question before it decides how much work it is.
QUESTION_FIELDS = {
    "name": {"type": "string", "description": "The number of the question, such as 2b"},
    "work": {"type": "string", "description": "What to do, in 3 to 8 words"},
    "steps": {"type": "string", "description": "How an average student does it, step by step, "
              "and where the student gets stuck"},
    "level": {"type": "string", "enum": list(config.STUDENT_FACTOR)},
    "words_to_read": {"type": "integer", "description": "Words the student reads for it: the "
                      "question, its texts, and the lecture notes or sources that it needs"},
    "lecturer_minutes": {"type": "integer", "description": "Minutes a lecturer needs to do it by "
                         "hand and show every step: calculations, drawings, code, finding data. "
                         "Not the reading, and not the writing of text"},
    "words_to_write": {"type": "integer", "description": "Words of text in the answer, such as "
                       "explanations or an essay. Calculations and code don't count"},
    "text": {"type": "string", "enum": list(config.WRITING_SPEED), "description": "essay: a part "
             "of an essay, a report or another long text that needs planning, drafting and "
             "correcting. short answer: everything else"},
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


def ask_gemini(ai_model, request):
    """Send our request to one of Google's AIs. Returns Google's whole answer."""
    address = f"https://generativelanguage.googleapis.com/v1beta/models/{ai_model}:generateContent"
    key = st.secrets["gemini_key"].strip()
    response = requests.post(address, headers={"x-goog-api-key": key}, json=request,
                             timeout=config.AI_WAIT_SECONDS)
    return response.json()


@st.cache_data(max_entries=100, show_spinner=False)  # the same request gets the same answer
def first_answer(request):
    """Ask Google's AIs one after the other, until one of them answers. Returns its text."""
    for ai_model in config.AI_MODELS:
        answer = ask_gemini(ai_model, request)
        if "error" not in answer:
            return answer["candidates"][0]["content"]["parts"][0]["text"]
        time.sleep(config.AI_PAUSE_SECONDS)
    raise AIError(NO_ANSWER, answer["error"]["message"])


def is_complete(question):
    """Did the AI fill in all the fields, with words that we know?"""
    return (set(QUESTION_FIELDS) <= set(question) and question["level"] in config.STUDENT_FACTOR
            and question["text"] in config.WRITING_SPEED)


def read_assignment(pdf, text, about, language):
    """The questions of an assignment, how a student answers them, and how much work each one is.

    pdf is the content of a file, or None. text is what the user pasted, or an empty text.
    We save nothing of the assignment. The answer is a list of dictionaries.
    """
    parts = [{"text": f"{about}\nWrite the work and the steps of each question in {language}."}]
    if pdf is not None:
        content = base64.b64encode(pdf).decode()  # Google wants a file as letters
        parts.append({"inlineData": {"mimeType": "application/pdf", "data": content}})
    if text:
        parts.append({"text": f"<assignment>\n{text}\n</assignment>"})

    request = {
        "systemInstruction": {"parts": [{"text": config.AI_ROLE}]},
        "contents": [{"parts": parts}],
        "generationConfig": {
            "thinkingConfig": {"thinkingLevel": "MEDIUM"},  # think before you answer
            "responseMimeType": "application/json",
            "responseJsonSchema": AI_ANSWER,
        },
    }
    try:
        questions = json.loads(first_answer(request))["questions"]
        if not all(is_complete(question) for question in questions):
            raise ValueError("The AI left out a field")
    except AIError:
        raise
    except Exception as error:
        logging.exception("The AI gave no estimate")
        first_answer.clear(request)  # forget a broken answer, so the next try asks again
        # Only the kind of error, because its text could show our key
        raise AIError(NO_ANSWER, type(error).__name__) from error

    if not questions:
        raise AIError("We found no questions in this assignment. Is it the right one?",
                      "The AI found no questions")
    return questions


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
        open_tabs()[name].append_row(
            cells,
            value_input_option="RAW",  # store exactly what we send
            insert_data_option="INSERT_ROWS",  # always a new row, never over an old one
            table_range="A1",
        )
    except Exception as error:
        raise sheet_problem() from error


def save_plan(plan):
    """Save a plan that the controller has already checked. Returns its plan code."""
    plan_code = new_code(load_plans()["plan_code"])
    append_row("plans", {**plan, "plan_code": plan_code})
    load_plans.clear()  # so the next read includes the new row
    return plan_code


def save_report(report):
    """Save a report that the controller has already checked."""
    report_id = new_code(load_reports()["report_id"])
    append_row("reports", {**report, "report_id": report_id, "submitted_at": current_time()})
    load_reports.clear()


def save_past_task(plan, report):
    """Save a task that is already done: first its plan, then its report."""
    plan_code = save_plan(plan)
    save_report({**report, "plan_code": plan_code})
