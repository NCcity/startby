"""CONTROLLER: the logic of StartBy.

Only calculations and checks. This file does not know about the screens or
the Google Sheet. It gets values and tables, and returns answers.
"""

import math
from datetime import datetime, time, timedelta, timezone
from urllib.parse import urlencode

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


# ---------- The estimate ----------

def question_minutes(question):
    """The time an average student needs for one question: all its steps, and trial and error."""
    return sum(step["minutes"] for step in question["steps"]) + question["trial_and_error"]


def total_hours(questions):
    """The time for the whole assignment: the minutes of all its questions together, in hours."""
    hours = sum(question_minutes(question) for question in questions) / 60
    hours = min(max(hours, config.MIN_ESTIMATED_HOURS), config.MAX_ESTIMATED_HOURS)
    return round(hours, 1)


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
    tasks = tasks[tasks["type_id"] == plan["type_id"]]  # learn only from the same task type
    notebook = notebook_result(plan["type_id"], notebook_factors)

    if notebook is not None:
        # The notebook already used the older reports, so count only the newer ones.
        prior = notebook["mean_ratio"]
        notebook_reports = notebook["n"]
        tasks = tasks[tasks["submitted_at"] > notebook["cutoff"]]
    else:
        prior = start_factor
        notebook_reports = 0

    # First the reports from other courses move the prior. Then the reports from this
    # course correct it. So every report counts once, and this course counts the most.
    same_course = tasks["course_id"] == plan["course_id"]
    prior = weighted_factor(tasks[~same_course]["ratio"], prior)
    factor = weighted_factor(tasks[same_course]["ratio"], prior)

    return float(factor), int(notebook_reports + len(tasks))


def evidence_level(report_count):
    """How much the user can trust the factor."""
    if report_count >= config.HIGH_EVIDENCE_REPORTS:
        return "High"
    if report_count >= config.MEDIUM_EVIDENCE_REPORTS:
        return "Medium"
    return "Low"


# ---------- Free hours from the user's own calendar ----------

def free_hours_a_day(events, deadline, now):
    """The average free time a day until the last work day, going by the user's own calendar.

    We cut every day into half hours, from DAY_STARTS to DAY_ENDS, and count the ones that are
    still to come and that no event touches. An event is a pair: its start and its end.
    """
    days = min(days_left(deadline, now.date()), config.LOOK_AHEAD_DAYS)
    half_hour = timedelta(minutes=30)
    free_hours = 0
    for day in range(days):
        midnight = datetime.combine(now.date() + timedelta(days=day), time(), now.tzinfo)
        for number in range(config.DAY_STARTS * 2, config.DAY_ENDS * 2):
            start = midnight + number * half_hour
            end = start + half_hour
            is_busy = any(first < end and start < last for first, last in events)
            if start >= now and not is_busy:
                free_hours += 0.5
    return free_hours / days


def hours_for_one_task(free_hours):
    """How much of the free time a day we count for one task, in steps of half an hour."""
    hours = round(free_hours * config.FREE_TIME_SHARE * 2) / 2
    return max(hours, config.MIN_HOURS_PER_DAY)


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


def open_tasks(calendar_codes, plans, reports):
    """The tasks in these calendars that have no report yet, sorted by deadline.

    Each task is a dictionary with the fields of its plan, its work period and its number.
    A task keeps its number when another one is finished, so its colour never changes.
    """
    plans = plans[plans["calendar_code"].isin(calendar_codes)]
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


# ---------- Google Calendar and Apple Calendar ----------

def google_calendar_link(plan, title, notes):
    """A link that opens Google Calendar with the work days filled in. The user presses Save."""
    period = work_period(plan)
    day_after = period["last_day"] + timedelta(days=1)  # Google wants the first day that is free
    event = {
        "action": "TEMPLATE",
        "text": title,
        "details": notes,
        "dates": f"{period['first_day']:%Y%m%d}/{day_after:%Y%m%d}",
    }
    return "https://calendar.google.com/calendar/render?" + urlencode(event)


def calendar_file(plan, title, notes):
    """The same event as a file, for Apple Calendar and Outlook. Its lines follow a standard."""
    period = work_period(plan)
    day_after = period["last_day"] + timedelta(days=1)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//StartBy//StartBy//EN",
        "BEGIN:VEVENT",
        f"UID:{plan['plan_code']}@startby",
        f"DTSTAMP:{plan['created_at'].astimezone(timezone.utc):%Y%m%dT%H%M%SZ}",
        f"DTSTART;VALUE=DATE:{period['first_day']:%Y%m%d}",
        f"DTEND;VALUE=DATE:{day_after:%Y%m%d}",
        f"SUMMARY:{text_for_file(title)}",
        f"DESCRIPTION:{text_for_file(notes)}",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(lines) + "\r\n"


def text_for_file(text):
    """In a calendar file, some characters have a meaning. A backslash turns that off."""
    for character in ["\\", ";", ","]:
        text = text.replace(character, "\\" + character)
    return text.replace("\n", "\\n")


# ---------- Insights ----------

def summary_by(id_column, tasks):
    """Average estimated and actual hours for each task type or each course with reports.

    id_column is type_id or course_id.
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


def without_empty(problems):
    """Keep only the fields that have a problem."""
    return {field: message for field, message in problems.items() if message}


def validate_plan(plan, known_types, known_courses, today=None):
    """Check a plan before we estimate and save it.

    A plan is a dictionary with the fields of the plans table, and with has_assignment. The
    answer is a dictionary of field name and message. Empty means the plan is fine.
    A past task (is_retro) has no deadline and no hours per day, so it doesn't need today. But
    we ask what the student had expected.
    """
    problems = {}

    if plan["course_id"] not in known_courses:
        problems["course_id"] = "Choose a course from the list."

    if plan["type_id"] not in known_types:
        problems["type_id"] = "Choose a task type from the list."

    if not plan["has_assignment"]:
        problems["assignment"] = "Take a picture of the assignment, upload it, or paste its text."

    if plan["is_retro"]:
        problems["own_hours"] = hours_problem(
            plan["own_hours"], config.MIN_ESTIMATED_HOURS, config.MAX_ESTIMATED_HOURS)
        return without_empty(problems)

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
            problems["plan_code"] = "Choose a task from the list."
        elif report["plan_code"] in reported_codes:
            problems["plan_code"] = "This plan already has a report."

    problems["actual_hours"] = hours_problem(
        report["actual_hours"], config.MIN_ACTUAL_HOURS, config.MAX_ACTUAL_HOURS)

    if report["on_time"] is None:
        problems["on_time"] = "Choose Yes or No."

    return without_empty(problems)
