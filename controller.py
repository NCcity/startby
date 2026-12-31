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


# ---------- Free time in the user's own calendar ----------

def half_hours(day, now):
    """When the half hours of this day start, from DAY_STARTS to DAY_ENDS. Only the ones to come."""
    midnight = datetime.combine(day, time(), now.tzinfo)
    starts = [midnight + number * timedelta(minutes=30)
              for number in range(config.DAY_STARTS * 2, config.DAY_ENDS * 2)]
    return [start for start in starts if start >= now]


def is_free(start, end, events):
    """Is the time from start to end free, with a break before and after every event?

    An event is a pair: its start and its end.
    """
    pause = timedelta(minutes=config.BREAK_MINUTES)
    return not any(first < end + pause and start < last + pause for first, last in events)


def free_hours_by_day(events, deadline, now):
    """The free hours of every day from today to the last work day: a dictionary.

    We count the half hours that are still to come and that are not too close to an event.
    """
    free_hours = {}
    for number in range(days_left(deadline, now.date())):
        day = now.date() + timedelta(days=number)
        events_today = [(start, end) for start, end in events
                        if start.date() <= day <= end.date()]  # a calendar has hundreds of others
        free = [start for start in half_hours(day, now)
                if is_free(start, start + timedelta(minutes=30), events_today)]
        free_hours[day] = len(free) / 2
    return free_hours


def average_free_hours(free_hours):
    """The average free time a day."""
    return sum(free_hours.values()) / len(free_hours)


def hours_for_one_task(free_hours):
    """How many hours a day we suggest for one task, on average: a part of the free time."""
    hours = average_free_hours(free_hours) * config.FREE_TIME_SHARE
    return max(round(hours * 2) / 2, config.MIN_HOURS_PER_DAY)  # in steps of half an hour


def share_out(hours_per_day, free_hours, knows_calendar):
    """How many hours of work each day can take: a dictionary.

    If we know the user's calendar, every day gives the same part of its free time, and on average
    that is hours_per_day. So a free day takes a lot of the work, and a busy day little or nothing.
    If we don't know it, every day takes hours_per_day. We round down to half hours.
    """
    average = average_free_hours(free_hours) or 1  # never divide by zero
    hours_by_day = {}
    for day, free in free_hours.items():
        hours = hours_per_day * free / average if knows_calendar else hours_per_day
        hours = min(hours, free, config.MAX_HOURS_PER_DAY)
        if hours < min(config.SHORTEST_WORK, hours_per_day):
            hours = 0
        hours_by_day[day] = math.floor(round(hours * 2, config.ROUNDING_DIGITS)) / 2
    return hours_by_day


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


def start_date_in_calendar(expected, hours_by_day):
    """The latest day to start, if every day can take a different number of hours.

    We go back from the last work day, and take every day that has time, until the hours are
    enough. If they never are, the work starts on the first day that has time.
    """
    start_by = min(hours_by_day)  # the first day, in case no day has any time
    hours = 0
    for day in reversed(hours_by_day):
        if hours_by_day[day] > 0 and hours < round(expected, config.ROUNDING_DIGITS):
            hours += hours_by_day[day]
            start_by = day
    return start_by


def days_left(deadline, today):
    """How many work days are left, counting both today and the last work day."""
    days = (finish_date(deadline) - today).days + 1
    return max(days, 1)  # a task that is due today still has today


def due_moment(task, now):
    """The last moment to submit a task: the hour of its deadline, or the end of that day."""
    if task.get("due_time"):
        return datetime.combine(task["deadline"], time.fromisoformat(task["due_time"]), now.tzinfo)
    return datetime.combine(task["deadline"] + timedelta(days=1), time(), now.tzinfo)


def catch_up_hours(expected, deadline, today):
    """Hours per day needed when the start date has already passed."""
    return round(expected / days_left(deadline, today), config.ROUNDING_DIGITS)


def recommend(estimated_hours, factor, deadline, hours_per_day, today, free_hours=None):
    """Everything the Plan screen shows about one task.

    free_hours are the free hours of every day, if we know them from the user's own calendar.
    """
    expected = expected_hours(estimated_hours, factor)
    start_by = start_date(expected, hours_per_day, deadline)

    if start_by >= today:
        status = "on track"
        needed = None
        fits = True
        if free_hours is not None:
            hours_by_day = share_out(hours_per_day, free_hours, knows_calendar=True)
            start_by = start_date_in_calendar(expected, hours_by_day)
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


def open_tasks(calendar_codes, plans, reports):
    """The tasks in these calendars that have no report yet, sorted by deadline.

    Each task is a dictionary with the fields of its plan and its number. A task keeps its number
    when another one is finished, so its colour never changes.
    """
    plans = plans[plans["calendar_code"].isin(calendar_codes)]
    plans = plans.dropna(subset=["created_at", "expected_hours", "deadline", "hours_per_day",
                                 "start_by"]).sort_values("created_at")
    finished_codes = set(reports["plan_code"])

    tasks = []
    for number, plan in enumerate(plans.to_dict("records")):
        if plan["plan_code"] not in finished_codes:
            tasks.append({**plan, "number": number})
    return sorted(tasks, key=lambda task: task["deadline"])


def slot_hours(slots):
    """How many hours these time slots have together."""
    return sum((end - start) / timedelta(hours=1) for start, end in slots)


def calendar_day(tasks, day):
    """What the calendar shows on one day: the hours of work, their total and the deadlines.

    Every task has its time slots. The work is a list of pairs: a task and its hours on this day.
    """
    work = []
    for task in tasks:
        slots = [(start, end) for start, end in task["slots"] if start.date() == day]
        if slots:
            work.append((task, slot_hours(slots)))
    return {
        "date": day,
        "work": work,
        "total": sum(hours for task, hours in work),
        "due": [task for task in tasks if task["deadline"] == day],
    }


def calendar_weeks(tasks, today):
    """The weeks from today to the last deadline. A week is a list of seven days from Sunday.

    A late task can have work after its deadline, so we look at the last day of the work too.
    """
    sunday = today - timedelta(days=(today.weekday() + 1) % 7)
    days = [task["deadline"] for task in tasks]
    days += [end.date() for task in tasks for start, end in task["slots"]]
    weeks_needed = max((max(days) - sunday).days // 7 + 1, 1)  # this week is always there

    weeks = []
    for week_number in range(min(weeks_needed, config.CALENDAR_WEEKS)):
        first_day = sunday + timedelta(weeks=week_number)
        weeks.append([calendar_day(tasks, first_day + timedelta(days=i)) for i in range(7)])
    return weeks


# ---------- Time slots for the work ----------

def work_by_day(task, first_day, free_hours, knows_calendar):
    """How many hours to work on each day from the first day on: a dictionary.

    After a change of the deadline, the first day can be too late for it. Then we start today.
    """
    days = [day for day in free_hours if day >= first_day] or list(free_hours)
    hours_left = math.ceil(round(task["expected_hours"] * 2, config.ROUNDING_DIGITS)) / 2

    # If the user's hours a day are not enough to finish in time, we try half an hour more, and
    # so on, until they are or until it is too much for one day.
    hours_per_day = task["hours_per_day"]
    can_take = share_out(hours_per_day, free_hours, knows_calendar)
    while (sum(can_take[day] for day in days) < hours_left
           and hours_per_day < config.MAX_HOURS_PER_DAY):
        hours_per_day += 0.5
        can_take = share_out(hours_per_day, free_hours, knows_calendar)

    work = {}
    for day in days:
        work[day] = min(can_take[day], hours_left)
        hours_left -= work[day]
    return work


def free_slots(day, hours, events, now):
    """All the free time slots of this length on a day. One can start at every half hour.

    A time slot is a pair, like an event: its start and its end.
    """
    end_of_day = datetime.combine(day, time(config.DAY_ENDS), now.tzinfo)
    slots = [(start, start + timedelta(hours=hours)) for start in half_hours(day, now)]
    return [(start, end) for start, end in slots
            if end <= end_of_day and is_free(start, end, events)]


def best_slot(day, best_time, hours, events, now):
    """The free time slot on this day that starts closest to the best time, or None."""
    best_start = datetime.combine(day, best_time, now.tzinfo)
    return min(free_slots(day, hours, events, now),
               key=lambda slot: abs(slot[0] - best_start), default=None)


def slots_to_choose(slot, day, events, now):
    """The free time slots on this day that the user can choose from, in place of this one.

    They are just as long. If the one that we have now is on this day, it is always there too.
    """
    choice = [slot] if slot[0].date() == day else []
    last_start = None
    for start, end in free_slots(day, slot_hours([slot]), events, now):
        if last_start is None or start - last_start >= timedelta(minutes=config.CHOICE_MINUTES):
            choice.append((start, end))
            last_start = start
    return sorted(set(choice))


def on_day(slot, day):
    """A time slot at the same time on another day."""
    start, end = slot
    later = day - start.date()
    return start + later, end + later


def after_deadline(task, now):
    """The time from the hour of the deadline to the end of that day, so no work gets there.

    It is a list with one event, like the ones in the user's calendar. If the deadline is over,
    the list is empty, because then all the work comes after it.
    """
    due = due_moment(task, now)
    end_of_day = datetime.combine(task["deadline"] + timedelta(days=1), time(), now.tzinfo)
    return [(due, end_of_day)] if due > now else []


def ends_too_late(slots, task, now):
    """Is some of the work planned for after the deadline, although it is still to come?"""
    due = due_moment(task, now)
    return due > now and any(end > due for start, end in slots)


def time_slots(task, first_day, events, knows_calendar, now, first_time=time(config.WORK_STARTS)):
    """When to work on a task from the first day on: its time slots, in the order of the calendar.

    On the first day the work starts as close to the first time as possible, and on the other days
    as close to WORK_STARTS as possible.

    events are the times when the user is busy, and knows_calendar says if their own calendar is
    among them. A day gets one time slot for all its hours. If no free time is that long, we look
    for half an hour less, and so on. The rest of the day's hours then get their own time slot.
    """
    free_hours = free_hours_by_day(events, task["deadline"], now)
    slots = []
    for day, hours_left in work_by_day(task, first_day, free_hours, knows_calendar).items():
        best_time = first_time if day == first_day else time(config.WORK_STARTS)
        hours = hours_left
        while hours > 0:
            slot = best_slot(day, best_time, hours, events + slots, now)
            if slot is None:
                hours -= 0.5
            else:
                slots.append(slot)
                hours_left -= hours
                hours = min(hours, hours_left)
    return sorted(slots)


def slots_to_come(slots, now):
    """The time slots that are not over yet."""
    return [(start, end) for start, end in slots if end > now]


def has_time_for_all(task):
    """Do the time slots of a task cover all its work?"""
    hours_left = task["expected_hours"] - slot_hours(task["slots"])
    return round(hours_left, config.ROUNDING_DIGITS) <= 0


# ---------- Google Calendar and Apple Calendar ----------

def calendar_events(task, title, deadline_title, now):
    """What goes into the user's own calendar: the time slots and the deadline, if still to come.

    The deadline lasts all day. So its start and its end are days without a time, and it ends when
    the next day begins.
    """
    events = [{"title": title, "start": start, "end": end, "all_day": False}
              for start, end in slots_to_come(task["slots"], now)]
    if task["deadline"] >= now.date():
        events.append({"title": deadline_title, "start": task["deadline"],
                       "end": task["deadline"] + timedelta(days=1), "all_day": True})
    return events


def google_calendar_link(event, notes):
    """A link that opens Google Calendar with one event filled in. The user presses Save."""
    look = "%Y%m%d" if event["all_day"] else "%Y%m%dT%H%M%S"
    values = {
        "action": "TEMPLATE",
        "text": event["title"],
        "details": notes,
        "dates": f"{event['start']:{look}}/{event['end']:{look}}",
        "ctz": config.TIMEZONE,
        "crm": "AVAILABLE" if event["all_day"] else "BUSY",  # a deadline leaves the day free
    }
    return "https://calendar.google.com/calendar/render?" + urlencode(values)


def file_time(moment):
    """A time the way a calendar file wants it: in world time, without a time zone."""
    if isinstance(moment, datetime):
        return f"{moment.astimezone(timezone.utc):%Y%m%dT%H%M%SZ}"
    return f"{moment:%Y%m%d}"  # a day without a time


def calendar_file(task, events, notes):
    """The events of a task in one file, for Apple Calendar. Its lines follow a standard."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//StartBy//StartBy//EN"]
    for event in events:
        kind = ";VALUE=DATE" if event["all_day"] else ""
        start = file_time(event["start"])
        lines += [
            "BEGIN:VEVENT",
            f"UID:{task['plan_code']}-{start}@startby",  # every event needs its own
            f"DTSTAMP:{file_time(task['created_at'])}",
            f"DTSTART{kind}:{start}",
            f"DTEND{kind}:{file_time(event['end'])}",
            f"SUMMARY:{text_for_file(event['title'])}",
            f"DESCRIPTION:{text_for_file(notes)}",
            f"TRANSP:{'TRANSPARENT' if event['all_day'] else 'OPAQUE'}",  # free or busy
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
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


def deadline_problem(task, now):
    """A message if this can't be the new deadline of a task, otherwise None."""
    if task["deadline"] is None:
        return "Choose a deadline."
    if due_moment(task, now) <= now:
        return "This time is already over. Choose a later one."
    return None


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
