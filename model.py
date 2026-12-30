"""MODEL: the data of StartBy.

Reads and adds rows in a private Google Sheet with three tabs. This is the
only file that talks to Google. It does not calculate recommendations.
"""

import json
import logging
import random
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import gspread
import pandas as pd
import streamlit as st

import config

# The three tables and their fields. Each table is one tab in the sheet.
# plans.type_id refers to task_types, and reports.plan_code refers to plans.
TABLES = {
    "task_types": ["type_id", "name", "start_factor"],
    "plans": ["plan_code", "created_at", "type_id", "estimated_hours", "factor_used",
              "expected_hours", "deadline", "hours_per_day", "start_by", "is_retro", "source"],
    "reports": ["report_id", "submitted_at", "plan_code", "actual_hours", "on_time", "source"],
}


class SheetError(Exception):
    """We could not use the Google Sheet. The text is a message for the user."""


def current_time():
    """The time in Israel now, without fractions of a second."""
    return datetime.now(ZoneInfo(config.TIMEZONE)).replace(microsecond=0)


# ---------- Connecting to the sheet ----------

@st.cache_resource(show_spinner=False)
def open_tabs():
    """Connect to the sheet and return its tabs by name.

    The first time, it also creates the three tabs with their headings.
    """
    key = json.loads(st.secrets["service_account"])
    client = gspread.service_account_from_dict(key)
    client.set_timeout(config.WAIT_SECONDS)
    sheet = client.open_by_url(st.secrets["sheet_url"])
    tabs = {tab.title: tab for tab in sheet.worksheets()}

    for name, columns in TABLES.items():
        if name not in tabs:
            first_rows = [columns]
            if name == "task_types":
                first_rows = first_rows + config.TASK_TYPES
            tabs[name] = sheet.add_worksheet(name, rows=100, cols=len(columns))
            tabs[name].append_rows(first_rows, value_input_option="RAW")

    return tabs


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


def to_israel_time(column):
    """Turn a column of saved times into real times, in Israel time."""
    return pd.to_datetime(column, utc=True, errors="coerce").dt.tz_convert(config.TIMEZONE)


@st.cache_data(ttl=config.CACHE_SECONDS, show_spinner=False)
def load_task_types():
    """The task types a user can choose from."""
    task_types = to_numbers(read_table("task_types"), ["start_factor"])
    return task_types.dropna(subset="start_factor")


@st.cache_data(ttl=config.CACHE_SECONDS, show_spinner=False)
def load_plans():
    """All plans. Skips rows with impossible hours, in case someone edited the sheet by hand."""
    plans = to_numbers(read_table("plans"), ["estimated_hours", "factor_used", "expected_hours",
                                             "hours_per_day"])
    plans["created_at"] = to_israel_time(plans["created_at"])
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
    """Add one row at the end of a tab. Rows that are already there never change."""
    cells = [to_cell(row[column]) for column in TABLES[name]]
    try:
        open_tabs()[name].append_row(
            cells,
            value_input_option="RAW",  # store exactly what we send
            insert_data_option="INSERT_ROWS",  # always a new row, never over an old one
            table_range="A1",
        )
    except Exception as error:
        raise sheet_problem() from error


def save_plan(type_id, estimated_hours, factor_used, expected_hours, deadline=None,
              hours_per_day=None, start_by=None, is_retro=False, source=config.SOURCE_WEB):
    """Save a plan that the controller has already checked. Returns its plan code."""
    plan_code = new_code(load_plans()["plan_code"])
    append_row("plans", {
        "plan_code": plan_code,
        "created_at": current_time(),
        "type_id": type_id,
        "estimated_hours": estimated_hours,
        "factor_used": factor_used,
        "expected_hours": expected_hours,
        "deadline": deadline,
        "hours_per_day": hours_per_day,
        "start_by": start_by,
        "is_retro": is_retro,
        "source": source,
    })
    load_plans.clear()  # so the next read includes the new row
    return plan_code


def save_report(plan_code, actual_hours, on_time, source=config.SOURCE_WEB):
    """Save a report that the controller has already checked."""
    append_row("reports", {
        "report_id": new_code(load_reports()["report_id"]),
        "submitted_at": current_time(),
        "plan_code": plan_code,
        "actual_hours": actual_hours,
        "on_time": on_time,
        "source": source,
    })
    load_reports.clear()


def save_past_task(type_id, estimated_hours, factor_used, expected_hours, actual_hours, on_time,
                   source=config.SOURCE_WEB):
    """Save a task that is already done: first its plan, then its report."""
    plan_code = save_plan(type_id, estimated_hours, factor_used, expected_hours,
                          is_retro=True, source=source)
    save_report(plan_code, actual_hours, on_time, source)
