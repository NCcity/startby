"""CONTROLLER: the logic of StartBy.

Only calculations and checks. This file does not know about the screens or
the Google Sheet. It gets values and tables, and returns answers.
"""

import math
from datetime import timedelta

import config


# ---------- Which reports count ----------

def rows_that_count(rows, test_mode):
    """In test mode every row counts. In normal mode only real (web) rows count."""
    if test_mode:
        return rows
    return rows[rows["source"] == config.SOURCE_WEB]


def task_ratio(actual_hours, estimated_hours):
    """How many times longer than the estimate the task took. 2 means double."""
    return actual_hours / estimated_hours


def finished_tasks(plans, reports, test_mode):
    """Join each report to its plan, and add the ratio of each task."""
    plans = rows_that_count(plans, test_mode)
    reports = rows_that_count(reports, test_mode)

    # A plan has one report. If two were saved at the same moment, keep the first.
    reports = reports.drop_duplicates("plan_code")

    tasks = reports.merge(plans, on="plan_code", suffixes=("_report", "_plan"))
    tasks["ratio"] = task_ratio(tasks["actual_hours"], tasks["estimated_hours"])
    return tasks


# ---------- The correction factor ----------

def notebook_result(type_id, notebook_factors):
    """Our notebook's row for this task type, or None if we can't use one."""
    if notebook_factors is None:
        return None
    same_type = notebook_factors["type_id"] == type_id
    enough_reports = notebook_factors["n"] >= config.MIN_NOTEBOOK_REPORTS
    rows = notebook_factors[same_type & enough_reports]
    if rows.empty:
        return None
    return rows.iloc[0]


def correction_factor(type_id, tasks, start_factor, notebook_factors=None):
    """The number we multiply an estimate by, for one task type.

    Returns two values: the factor, and how many reports are behind it.
    """
    tasks = tasks[tasks["type_id"] == type_id]
    notebook = notebook_result(type_id, notebook_factors)

    if notebook is not None:
        # The notebook already used the older reports, so count only the newer ones.
        prior = notebook["mean_ratio"]
        notebook_reports = notebook["n"]
        tasks = tasks[tasks["submitted_at"] > notebook["cutoff"]]
    else:
        prior = start_factor
        notebook_reports = 0

    # The prior counts like PRIOR_STRENGTH extra reports. With few reports the
    # factor stays close to the prior, and with many it follows the reports.
    total = tasks["ratio"].sum() + config.PRIOR_STRENGTH * prior
    factor = total / (len(tasks) + config.PRIOR_STRENGTH)

    return float(factor), int(notebook_reports + len(tasks))


def evidence_level(report_count):
    """How much the user can trust the factor."""
    if report_count >= config.HIGH_EVIDENCE_REPORTS:
        return "High"
    if report_count >= config.MEDIUM_EVIDENCE_REPORTS:
        return "Medium"
    return "Low"


# ---------- The recommendation ----------

def expected_hours(estimated_hours, factor):
    """The estimate after the correction."""
    return estimated_hours * factor


def finish_date(deadline):
    """The last work day. It leaves the buffer free before the deadline."""
    return deadline - timedelta(days=config.BUFFER_DAYS)


def work_days(expected, hours_per_day):
    """How many days of work are needed. Part of a day counts as a full day."""
    days = round(expected / hours_per_day, config.ROUNDING_DIGITS)
    return math.ceil(days)


def start_date(expected, hours_per_day, deadline):
    """The latest day to start.

    The last work day is itself a work day, so we go back one day less
    than the number of work days.
    """
    return finish_date(deadline) - timedelta(days=work_days(expected, hours_per_day) - 1)


def days_left(deadline, today):
    """How many work days are left, counting both today and the last work day."""
    days = (finish_date(deadline) - today).days + 1
    return max(days, 1)  # a task that is due today still has today


def catch_up_hours(expected, deadline, today):
    """Hours per day needed when the start date has already passed."""
    return round(expected / days_left(deadline, today), config.ROUNDING_DIGITS)


def recommend(estimated_hours, factor, deadline, hours_per_day, today):
    """Everything the Plan screen shows about one task."""
    expected = expected_hours(estimated_hours, factor)
    start_by = start_date(expected, hours_per_day, deadline)

    if start_by >= today:
        status = "on track"
        needed = None
        fits = True
    else:
        status = "late start"
        needed = catch_up_hours(expected, deadline, today)
        fits = needed <= config.MAX_HOURS_PER_DAY

    return {
        "status": status,
        "expected_hours": expected,
        "work_days": work_days(expected, hours_per_day),
        "start_by": start_by,
        "days_left": days_left(deadline, today),
        "needed_hours_per_day": needed,
        "fits": fits,
    }


# ---------- Insights ----------

def summary_by_type(tasks, task_types):
    """Average estimated and actual hours, for each task type that has reports."""
    summary = tasks.groupby("type_id", as_index=False).agg(
        report_count=("actual_hours", "size"),
        estimated_hours=("estimated_hours", "mean"),
        actual_hours=("actual_hours", "mean"),
    )
    return summary.merge(task_types[["type_id", "name"]], on="type_id")


# ---------- Checking what the user typed ----------

def clean_plan_code(text):
    """The code as we store it, even if the user typed small letters or spaces."""
    return text.replace(" ", "").upper()


def hours_problem(hours, smallest, largest):
    """A message if the hours are missing or out of range, otherwise None."""
    if hours is None or not smallest <= hours <= largest:
        return f"Enter a number of hours from {smallest} to {largest}."
    return None


def without_empty(problems):
    """Keep only the fields that have a problem."""
    return {field: message for field, message in problems.items() if message}


def validate_plan(type_id, estimated_hours, known_types, is_retro=False,
                  deadline=None, hours_per_day=None, today=None):
    """Check a plan before saving it.

    Returns a dictionary of field name and message. Empty means the plan is fine.
    A past task (is_retro) has no deadline and no hours per day.
    """
    problems = {}

    if type_id not in known_types:
        problems["type_id"] = "Choose a task type from the list."

    problems["estimated_hours"] = hours_problem(
        estimated_hours, config.MIN_ESTIMATED_HOURS, config.MAX_ESTIMATED_HOURS)

    if not is_retro:
        problems["hours_per_day"] = hours_problem(
            hours_per_day, config.MIN_HOURS_PER_DAY, config.MAX_HOURS_PER_DAY)

        if deadline is None:
            problems["deadline"] = "Choose a deadline."
        elif deadline < today:
            problems["deadline"] = "The deadline has already passed. Choose today or a later day."

    return without_empty(problems)


def validate_report(actual_hours, on_time, is_retro=False,
                    plan_code=None, plan_codes=(), reported_codes=()):
    """Check a report before saving it. Returns a dictionary, like validate_plan.

    plan_codes are the codes of all plans. reported_codes are the codes that
    already have a report. A past task (is_retro) has no plan code yet.
    """
    problems = {}

    if not is_retro:
        if plan_code not in plan_codes:
            problems["plan_code"] = "We can't find this plan code. Check it and try again."
        elif plan_code in reported_codes:
            problems["plan_code"] = "This plan already has a report."

    problems["actual_hours"] = hours_problem(
        actual_hours, config.MIN_ACTUAL_HOURS, config.MAX_ACTUAL_HOURS)

    if on_time is None:
        problems["on_time"] = "Choose Yes or No."

    return without_empty(problems)
