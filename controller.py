"""CONTROLLER: the logic of StartBy.

Only calculations and checks. This file does not know about the screens or
the Google Sheet. It gets values and tables, and returns answers.
"""

import math
import re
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

def notebook_result(plan, notebook_factors):
    """Our notebook's row for this task type, or None if we can't use one."""
    if notebook_factors is None or plan["estimate_from"] != config.FROM_USER:
        return None  # the notebook studies only the estimates that students made themselves
    same_type = notebook_factors["type_id"] == plan["type_id"]
    enough_reports = notebook_factors["n"] >= config.MIN_NOTEBOOK_REPORTS
    rows = notebook_factors[same_type & enough_reports]
    if rows.empty:
        return None
    return rows.iloc[0]


def weighted_factor(ratios, prior):
    """The average of the ratios, but the prior counts like PRIOR_STRENGTH extra reports.

    With few reports the factor stays close to the prior, and with many it follows the reports.
    """
    total = ratios.sum() + config.PRIOR_STRENGTH * prior
    return total / (len(ratios) + config.PRIOR_STRENGTH)


def correction_factor(plan, tasks, start_factor, notebook_factors=None):
    """The number we multiply the estimate of this plan by.

    Returns two values: the factor, and how many reports are behind it.
    """
    # Learn only from tasks of the same type, whose estimate was made in the same way.
    same_type = tasks["type_id"] == plan["type_id"]
    same_way = tasks["estimate_from"] == plan["estimate_from"]
    tasks = tasks[same_type & same_way]
    notebook = notebook_result(plan, notebook_factors)

    if notebook is not None:
        # The notebook already used the older reports, so count only the newer ones.
        prior = notebook["mean_ratio"]
        notebook_reports = notebook["n"]
        tasks = tasks[tasks["submitted_at"] > notebook["cutoff"]]
    else:
        prior = start_factor
        notebook_reports = 0

    # First the reports from other subjects move the prior. Then the reports from this
    # subject correct it. So every report counts once, and this subject counts the most.
    same_subject = tasks["subject_id"] == plan["subject_id"]
    prior = weighted_factor(tasks[~same_subject]["ratio"], prior)
    factor = weighted_factor(tasks[same_subject]["ratio"], prior)

    return float(factor), int(notebook_reports + len(tasks))


def evidence_level(report_count):
    """How much the user can trust the factor."""
    if report_count >= config.HIGH_EVIDENCE_REPORTS:
        return "High"
    if report_count >= config.MEDIUM_EVIDENCE_REPORTS:
        return "Medium"
    return "Low"


# ---------- Estimating from a PDF ----------

def question_level(line):
    """What kind of question starts on this line: 1 is the largest kind and 5 the smallest.

    None means that the line is ordinary text.
    """
    for level, pattern in enumerate(config.QUESTION_PATTERNS, start=1):
        if re.match(pattern, line.strip(), re.IGNORECASE):
            return level
    return None


def count_questions(text):
    """How many questions there are to solve in this text.

    A question with parts counts as its parts: question 1 with a, b and c is 3 questions.
    If there are no numbered questions, the whole assignment counts as one.
    """
    levels = [question_level(line) for line in text.splitlines()]
    levels = [level for level in levels if level is not None]

    question_count = 0
    for level, next_level in zip(levels, levels[1:] + [0]):
        has_parts = next_level > level  # the next line belongs to a smaller kind
        if not has_parts:
            question_count += 1
    return min(max(question_count, config.MIN_QUESTIONS), config.MAX_QUESTIONS)


def hours_from_counting(type_id, question_count, page_count):
    """Our first guess for a task, from what we counted in its PDF."""
    start, for_question, for_page = config.PDF_HOURS.get(type_id, config.PDF_HOURS_OTHER)
    return start + for_question * question_count + for_page * page_count


def pdf_estimate(counted_hours, ai_hours):
    """The estimate for a PDF: our counting together with the AI, if the AI answered."""
    if ai_hours is None:
        hours = counted_hours
    else:
        hours = (1 - config.AI_WEIGHT) * counted_hours + config.AI_WEIGHT * ai_hours
    hours = min(max(hours, config.MIN_ESTIMATED_HOURS), config.MAX_ESTIMATED_HOURS)
    return round(hours, 1)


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


# ---------- The calendar ----------

def find_calendar(plan_code, plans):
    """The code of the calendar that this plan is in, or None if there is no such plan."""
    codes = plans[plans["plan_code"] == plan_code]["calendar_code"]
    return None if codes.empty else codes.iloc[0]


def work_period(plan):
    """The first and last day to work on a task, and the hours for each day.

    The work starts on the start date, or on the day of planning if that was later.
    The expected hours are spread evenly until the last work day.
    """
    first_day = max(plan["start_by"], plan["created_at"].date())
    last_day = max(finish_date(plan["deadline"]), first_day)
    day_count = (last_day - first_day).days + 1
    return {
        "first_day": first_day,
        "last_day": last_day,
        "hours_each_day": plan["expected_hours"] / day_count,
    }


def open_tasks(calendar_code, plans, reports):
    """The tasks of one calendar that have no report yet, sorted by deadline.

    Each task is a dictionary with the fields of its plan, its work period and its number.
    A task keeps its number when another one is finished, so its colour never changes.
    """
    plans = plans[plans["calendar_code"] == calendar_code]
    plans = plans.dropna(subset=["created_at", "deadline", "start_by"]).sort_values("created_at")
    finished_codes = set(reports["plan_code"])

    tasks = []
    for number, plan in enumerate(plans.to_dict("records")):
        if plan["plan_code"] not in finished_codes:
            tasks.append({**plan, **work_period(plan), "number": number})
    return sorted(tasks, key=lambda task: task["deadline"])


def calendar_day(tasks, day):
    """What the calendar shows on one day: the work, its total hours and the deadlines."""
    work = [task for task in tasks if task["first_day"] <= day <= task["last_day"]]
    return {
        "date": day,
        "work": work,
        "total": sum(task["hours_each_day"] for task in work),
        "due": [task for task in tasks if task["deadline"] == day],
    }


def calendar_weeks(tasks, today):
    """The weeks from today to the last deadline. A week is a list of seven days from Sunday."""
    sunday = today - timedelta(days=(today.weekday() + 1) % 7)
    last_deadline = max(task["deadline"] for task in tasks)
    weeks_needed = max((last_deadline - sunday).days // 7 + 1, 1)  # this week is always there

    weeks = []
    for week_number in range(min(weeks_needed, config.CALENDAR_WEEKS)):
        first_day = sunday + timedelta(weeks=week_number)
        weeks.append([calendar_day(tasks, first_day + timedelta(days=i)) for i in range(7)])
    return weeks


# ---------- Insights ----------

def summary_by(id_column, tasks):
    """Average estimated and actual hours for each task type or each subject with reports.

    id_column is type_id or subject_id.
    """
    return tasks.groupby(id_column, as_index=False).agg(
        report_count=("actual_hours", "size"),
        estimated_hours=("estimated_hours", "mean"),
        actual_hours=("actual_hours", "mean"),
    )


# ---------- Checking what the user typed ----------

def clean_plan_code(text):
    """The code as we store it, even if the user typed small letters or spaces."""
    return text.replace(" ", "").upper()


def hours_problem(hours, smallest, largest):
    """A message if the hours are missing or out of range, otherwise None."""
    if hours is None or not smallest <= hours <= largest:
        return f"Enter a number of hours from {smallest} to {largest}."
    return None


def questions_problem(question_count):
    """The same check for a number of questions."""
    smallest, largest = config.MIN_QUESTIONS, config.MAX_QUESTIONS
    if question_count is None or not smallest <= question_count <= largest:
        return f"Enter a number of questions from {smallest} to {largest}."
    return None


def without_empty(problems):
    """Keep only the fields that have a problem."""
    return {field: message for field, message in problems.items() if message}


def validate_plan(plan, known_types, known_subjects, today=None):
    """Check a plan before saving it.

    A plan is a dictionary with the fields of the plans table. The answer is a dictionary
    of field name and message. Empty means the plan is fine.
    A past task (is_retro) has no deadline and no hours per day, so it doesn't need today.
    """
    problems = {}

    if plan["type_id"] not in known_types:
        problems["type_id"] = "Choose a task type from the list."

    if plan["subject_id"] not in known_subjects:
        problems["subject_id"] = "Choose a subject from the list."

    if plan["estimate_from"] == config.FROM_PDF:
        problems["question_count"] = questions_problem(plan["question_count"])
    else:
        problems["estimated_hours"] = hours_problem(
            plan["estimated_hours"], config.MIN_ESTIMATED_HOURS, config.MAX_ESTIMATED_HOURS)

    if not plan["is_retro"]:
        problems["hours_per_day"] = hours_problem(
            plan["hours_per_day"], config.MIN_HOURS_PER_DAY, config.MAX_HOURS_PER_DAY)

        if plan["deadline"] is None:
            problems["deadline"] = "Choose a deadline."
        elif plan["deadline"] < today:
            problems["deadline"] = "The deadline has already passed. Choose today or a later day."

    return without_empty(problems)


def validate_report(report, plan_codes=None, reported_codes=()):
    """Check a report before saving it. Returns a dictionary, like validate_plan.

    plan_codes are the codes of all plans. reported_codes are the codes that already
    have a report. For a past task there are no plan_codes, because it has no code yet.
    """
    problems = {}

    if plan_codes is not None:
        if report["plan_code"] not in plan_codes:
            problems["plan_code"] = "We can't find this plan code. Check it and try again."
        elif report["plan_code"] in reported_codes:
            problems["plan_code"] = "This plan already has a report."

    problems["actual_hours"] = hours_problem(
        report["actual_hours"], config.MIN_ACTUAL_HOURS, config.MAX_ACTUAL_HOURS)

    if report["on_time"] is None:
        problems["on_time"] = "Choose Yes or No."

    return without_empty(problems)
