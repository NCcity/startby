"""MODEL: the data of StartBy.

Reads and adds rows in a private Google Sheet with four tabs, reads the text
of a PDF, and asks Google's AI. This is the only file that talks to Google.
It does not calculate recommendations.
"""

import json
import logging
import random
import threading
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import gspread
import pandas as pd
import pypdfium2
import requests
import streamlit as st

import config

# The four tables and their fields. Each table is one tab in the sheet.
# plans.type_id refers to task_types, plans.subject_id refers to subjects, and
# reports.plan_code refers to plans. Add new fields only at the end of a list.
TABLES = {
    "task_types": ["type_id", "name", "start_factor"],
    "subjects": ["subject_id", "name"],
    "plans": ["plan_code", "created_at", "type_id", "estimated_hours", "factor_used",
              "expected_hours", "deadline", "hours_per_day", "start_by", "is_retro", "source",
              "subject_id", "estimate_from", "question_count", "page_count", "counted_hours",
              "ai_hours", "calendar_code"],
    "reports": ["report_id", "submitted_at", "plan_code", "actual_hours", "on_time", "source"],
}

# The rows we write ourselves when a tab is new
FIRST_ROWS = {"task_types": config.TASK_TYPES, "subjects": config.SUBJECTS}


class SheetError(Exception):
    """We could not use the Google Sheet. The text is a message for the user."""


class AIError(Exception):
    """Google refused our question to the AI. The text is Google's own reason."""


def current_time():
    """The time in Israel now, without fractions of a second."""
    return datetime.now(ZoneInfo(config.TIMEZONE)).replace(microsecond=0)


# ---------- Connecting to the sheet ----------

@st.cache_resource(show_spinner=False)
def open_tabs():
    """Connect to the sheet and return its tabs by name.

    The first time, it also creates the four tabs with their headings.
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
def load_subjects():
    """The subjects a user can choose from."""
    return read_table("subjects")


@st.cache_data(ttl=config.CACHE_SECONDS, show_spinner=False)
def load_plans():
    """All plans. Skips rows with impossible hours, in case someone edited the sheet by hand."""
    plans = to_numbers(read_table("plans"), ["estimated_hours", "factor_used", "expected_hours",
                                             "hours_per_day"])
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


# ---------- Reading a PDF ----------

one_at_a_time = threading.Lock()  # pypdfium2 breaks if two users read a PDF at the same moment


def read_pdf(file):
    """The text of a PDF and its number of pages. The file is not saved anywhere.

    We read at most MAX_PDF_PAGES pages. If we can't open the file, there are 0 pages.
    """
    with one_at_a_time:
        try:
            with pypdfium2.PdfDocument(file.getvalue()) as pdf:
                page_count = min(len(pdf), config.MAX_PDF_PAGES)
                pages = [pdf[number].get_textpage().get_text_range()
                         for number in range(page_count)]
        except pypdfium2.PdfiumError:
            return "", 0
    return "\n".join(pages), page_count


# ---------- Asking the AI ----------

def ai_is_ready():
    """Is there a key for the AI? Without one, the app works with our counting alone."""
    return "gemini_key" in st.secrets


@st.cache_data(max_entries=100, show_spinner=False)  # the same question gets the same answer
def ask_gemini(question):
    """Send a question to Google's AI. The answer is a number of hours."""
    address = "https://generativelanguage.googleapis.com/v1beta/models/"
    response = requests.post(
        f"{address}{config.AI_MODEL}:generateContent",
        headers={"x-goog-api-key": st.secrets["gemini_key"].strip()},
        json={
            "systemInstruction": {"parts": [{"text": config.AI_ROLE}]},
            "contents": [{"parts": [{"text": question}]}],
            "generationConfig": {
                "thinkingConfig": {"thinkingLevel": "MEDIUM"},  # think before you answer
                "responseMimeType": "application/json",  # the answer looks like {"hours": 4.5}
                "responseJsonSchema": {
                    "type": "object",
                    "properties": {"hours": {"type": "number"}},
                    "required": ["hours"],
                },
            },
        },
        timeout=config.AI_WAIT_SECONDS,
    )
    answer = response.json()
    if "error" in answer:
        raise AIError(answer["error"]["message"])
    text = answer["candidates"][0]["content"]["parts"][0]["text"]
    return float(json.loads(text)["hours"])


def ai_estimate(text, type_name, subject_name, question_count):
    """How many hours the AI expects for an assignment.

    The AI can fail for many reasons, such as a daily limit. Then the app goes on without it.
    Returns two values: the hours, and the problem. One of them is always None.
    """
    question = (f"Task type: {type_name}\nSubject: {subject_name}\n"
                f"Number of questions to solve: {question_count}\n"
                f"<assignment>\n{text[:config.AI_MAX_TEXT]}\n</assignment>")
    try:
        hours = ask_gemini(question)
    except AIError as error:
        logging.exception("Google refused our question to the AI")
        return None, str(error)
    except Exception as error:
        logging.exception("The AI did not answer")
        return None, type(error).__name__  # only its name, because its text could show our key

    if config.MIN_ESTIMATED_HOURS <= hours <= config.MAX_ESTIMATED_HOURS:
        return hours, None
    return None, f"The AI answered {hours} hours"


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
    append_row("plans", {**plan, "plan_code": plan_code, "created_at": current_time()})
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
