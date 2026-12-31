"""Tests for the controller. All the numbers here are invented for testing.

Run them from the main folder with:  python -m pytest
"""

from datetime import date, datetime, time
from urllib.parse import parse_qs
from zoneinfo import ZoneInfo

import icalendar
import pandas as pd
import pytest

import config
import controller
from pretend_ai import make_question

JAN_10 = date(2027, 1, 10)


# ---------- Helpers that build plans and small tables ----------

def make_plan(**changes):
    """A good plan. The changes replace some of its fields."""
    plan = {"course_id": "C1", "type_id": "T1", "has_assignment": True, "deadline": JAN_10,
            "hours_per_day": 1.5, "is_retro": False}
    return {**plan, **changes}


def make_plans(estimates, source="web", course_id="C1"):
    """A table with one plan for each estimate, with the codes P0, P1, P2 and so on."""
    return pd.DataFrame({
        "plan_code": [f"P{i}" for i in range(len(estimates))],
        "type_id": "T1",
        "course_id": course_id,
        "estimated_hours": estimates,
        "source": source,
    })


def make_reports(actual_hours, day="2027-01-05", source="web"):
    """One report for each number of hours. The first belongs to plan P0, and so on."""
    return pd.DataFrame({
        "plan_code": [f"P{i}" for i in range(len(actual_hours))],
        "actual_hours": actual_hours,
        "submitted_at": pd.Timestamp(day, tz="Asia/Jerusalem"),
        "source": source,
    })


def make_tasks(ratios, day="2027-01-05", **plan_fields):
    """Finished tasks with these ratios. Every estimate is 2 hours."""
    plans = make_plans([2] * len(ratios), **plan_fields)
    reports = make_reports([2 * ratio for ratio in ratios], day)
    return controller.finished_tasks(plans, reports, test_mode=False)


def make_notebook_factors(mean_ratio, n):
    """What factors.csv looks like, for task type T1 and a cutoff on January 6."""
    return pd.DataFrame({
        "type_id": ["T1"],
        "mean_ratio": [mean_ratio],
        "n": [n],
        "cutoff": [pd.Timestamp("2027-01-06", tz="Asia/Jerusalem")],
    })


# ---------- The nine cases we checked by hand ----------

def test_1_ten_reports_with_average_ratio_1_6():
    tasks = make_tasks([1.2, 2.0] * 5)
    factor, report_count = controller.correction_factor(make_plan(), tasks, start_factor=1.0)
    assert factor == pytest.approx(1.4)
    assert report_count == 10
    assert controller.expected_hours(4, factor) == pytest.approx(5.6)


def test_2_start_date():
    assert controller.work_days(5.6, 1.5) == 4
    assert controller.start_date(5.6, 1.5, JAN_10) == date(2027, 1, 6)


def test_3_late_start():
    result = controller.recommend(4, 1.4, JAN_10, 1.5, today=date(2027, 1, 8))
    assert result["status"] == "late start"
    assert result["needed_hours_per_day"] == pytest.approx(2.8)
    assert result["fits"]


def test_4_deadline_is_today():
    result = controller.recommend(4, 1.4, JAN_10, 1.5, today=JAN_10)
    assert result["status"] == "late start"
    assert result["needed_hours_per_day"] == pytest.approx(5.6)


def test_5_no_reports():
    tasks = make_tasks([])
    factor, report_count = controller.correction_factor(make_plan(), tasks, start_factor=1.0)
    assert factor == 1.0
    assert report_count == 0
    assert controller.evidence_level(report_count) == "Low"


def test_6_notebook_factor_and_two_later_reports():
    older = make_tasks([3.0, 3.0, 3.0], day="2027-01-05")
    later = make_tasks([2.0, 1.8], day="2027-01-07")
    tasks = pd.concat([older, later])
    factors = make_notebook_factors(mean_ratio=1.5, n=10)
    factor, report_count = controller.correction_factor(make_plan(), tasks, 1.0, factors)
    assert round(factor, 3) == 1.614
    assert report_count == 12


def test_7_exact_days_are_not_rounded_up():
    assert controller.work_days(4.5, 1.5) == 3
    # 12.5 hours x 2.2 = 27.5 hours, which is exactly 5 days of 5.5 hours. Without
    # rounding, the computer gets 5.000000000000001 here, and we would say 6 days.
    assert controller.work_days(12.5 * 2.2, 5.5) == 5


def test_8_test_rows_count_only_in_test_mode():
    plans = pd.concat([make_plans([2]), make_plans([2, 2], source="test").tail(1)])
    reports = pd.concat([make_reports([2]), make_reports([2, 8], source="test").tail(1)])

    normal = controller.finished_tasks(plans, reports, test_mode=False)
    factor, report_count = controller.correction_factor(make_plan(), normal, 1.0)
    assert factor == 1.0
    assert report_count == 1

    testing = controller.finished_tasks(plans, reports, test_mode=True)
    factor, report_count = controller.correction_factor(make_plan(), testing, 1.0)
    assert factor == pytest.approx((1 + 4 + 5) / 7)
    assert report_count == 2


def test_9_second_report_for_the_same_plan_is_rejected():
    assert report_problems(reported_codes=set()) == []
    assert report_problems(reported_codes={"AB2CD"}) == ["plan_code"]


# ---------- More about the correction factor ----------

def test_other_task_types_do_not_change_the_factor():
    tasks = make_tasks([3.0, 3.0])
    assert controller.correction_factor(make_plan(type_id="T2"), tasks, 1.0) == (1.0, 0)


def test_the_same_course_counts_more_than_other_courses():
    same = make_tasks([3.0] * 5, course_id="C1")
    other = make_tasks([2.0] * 5, course_id="C2")
    tasks = pd.concat([same, other])
    # The other course moves the prior from 1 to 1.5. The same course moves it to 2.25.
    factor, report_count = controller.correction_factor(make_plan(course_id="C1"), tasks, 1.0)
    assert factor == pytest.approx(2.25)
    assert report_count == 10


def test_a_course_without_reports_learns_from_the_others():
    tasks = make_tasks([2.0] * 5, course_id="C2")
    assert controller.correction_factor(make_plan(course_id="C1"), tasks, 1.0) == (1.5, 5)


def test_notebook_factor_with_too_few_reports_is_ignored():
    tasks = make_tasks([2.0])
    factors = make_notebook_factors(mean_ratio=9.0, n=2)
    factor, report_count = controller.correction_factor(make_plan(), tasks, 1.0, factors)
    assert factor == pytest.approx((2 + 5) / 6)
    assert report_count == 1


def test_a_web_report_on_a_test_plan_does_not_count():
    tasks = controller.finished_tasks(
        make_plans([2], source="test"), make_reports([8]), test_mode=False)
    assert len(tasks) == 0


def test_only_the_first_report_of_a_plan_counts():
    reports = pd.concat([make_reports([4]), make_reports([20])])
    tasks = controller.finished_tasks(make_plans([2]), reports, test_mode=False)
    assert list(tasks["ratio"]) == [2.0]


@pytest.mark.parametrize("report_count, level", [
    (4, "Low"), (5, "Medium"), (14, "Medium"), (15, "High"),
])
def test_evidence_levels(report_count, level):
    assert controller.evidence_level(report_count) == level


# ---------- The estimate ----------

def test_the_time_of_a_question_is_the_time_of_its_steps_and_of_trial_and_error():
    steps = [{"step": "Draw it", "minutes": 7}, {"step": "Check it", "minutes": 5}]
    assert controller.question_minutes(make_question(steps=steps, trial_and_error=20)) == 32


@pytest.mark.parametrize("minutes, hours", [
    ([60, 60, 60, 60], 4),
    ([240], 4),  # one long question can take as much time as four short ones
    ([20, 25, 33], 1.3),
    ([5], 0.5),  # never less than the smallest estimate
    ([6000, 3000], 100),  # and never more than the largest one
])
def test_the_estimate_is_the_time_of_all_the_questions(minutes, hours):
    questions = [make_question(number) for number in minutes]
    assert controller.total_hours(questions) == hours


# ---------- Free time in the user's own calendar ----------

# From a Monday to a Wednesday
JAN_4, JAN_5, JAN_6 = date(2027, 1, 4), date(2027, 1, 5), date(2027, 1, 6)


def israel_time(text):
    """A time such as 2027-01-04 10:00, in Israel."""
    return datetime.fromisoformat(text).replace(tzinfo=ZoneInfo("Asia/Jerusalem"))


def make_event(start, end):
    return israel_time(start), israel_time(end)


JAN_4_MORNING = israel_time("2027-01-04 07:00")


@pytest.mark.parametrize("events, free_hours", [
    ([], 14),  # from 8:00 to 22:00
    ([make_event("2027-01-04 10:00", "2027-01-04 13:00")], 10),  # 3 hours and two breaks
    ([make_event("2027-01-04 10:15", "2027-01-04 10:45")], 12),  # from 9:45 to 11:15 with breaks
    ([make_event("2027-01-04 10:00", "2027-01-04 13:00"),
      make_event("2027-01-04 12:00", "2027-01-04 14:00")], 9),  # an hour of both counts once
    ([make_event("2027-01-04 06:00", "2027-01-04 08:00"),
      make_event("2027-01-04 22:00", "2027-01-04 23:30")], 13),  # only their breaks count
    ([make_event("2027-01-02 12:00", "2027-01-06 12:00")], 0),
])
def test_the_free_time_on_one_day(events, free_hours):
    # The deadline is tomorrow, so today is the only work day
    assert controller.free_hours_by_day(events, JAN_5, JAN_4_MORNING) == {JAN_4: free_hours}


def test_an_event_in_another_time_zone_takes_the_right_hours():
    utc = ZoneInfo("UTC")
    event = (datetime(2027, 1, 4, 5, tzinfo=utc), datetime(2027, 1, 4, 7, tzinfo=utc))
    # In Israel it goes from 7:00 to 9:00, so with the break it takes the time from 8:00 to 9:30
    assert controller.free_hours_by_day([event], JAN_5, JAN_4_MORNING) == {JAN_4: 12.5}


def test_every_day_until_the_last_work_day_has_its_own_free_time():
    lectures = make_event("2027-01-05 09:00", "2027-01-05 17:00")
    assert controller.free_hours_by_day([lectures], date(2027, 1, 7), JAN_4_MORNING) == {
        JAN_4: 14, JAN_5: 5, JAN_6: 14}


def test_only_the_time_that_is_still_to_come_is_free():
    evening = israel_time("2027-01-04 20:10")
    assert controller.free_hours_by_day([], JAN_6, evening) == {JAN_4: 1.5, JAN_5: 14}


@pytest.mark.parametrize("free_hours, hours", [([14], 3), ([14, 6], 2), ([7], 1.5), ([0, 0], 0.5)])
def test_a_part_of_the_free_time_is_for_one_task(free_hours, hours):
    assert controller.hours_for_one_task(dict(enumerate(free_hours))) == hours


FREE_MONDAY = {JAN_4: 14, JAN_5: 1.5, JAN_6: 5.5}  # and a busy Tuesday. The average is 7 hours


@pytest.mark.parametrize("knows_calendar, hours_by_day", [
    (True, {JAN_4: 4, JAN_5: 0, JAN_6: 1.5}),  # 2 hours a day are 2/7 of the free time
    (False, {JAN_4: 2, JAN_5: 1.5, JAN_6: 2}),  # every day the same, if it has the time
])
def test_a_free_day_takes_more_work_only_if_we_know_the_calendar(knows_calendar, hours_by_day):
    assert controller.share_out(2, FREE_MONDAY, knows_calendar) == hours_by_day


@pytest.mark.parametrize("knows_calendar", [True, False])
@pytest.mark.parametrize("hours_per_day, free, hours", [
    (1.5, [14, 14], [1.5, 1.5]),
    (0.5, [14, 14], [0.5, 0.5]),  # this user wants to work for less than SHORTEST_WORK
    (10, [8, 2], [8, 2]),  # never more than the free time
    (12, [14, 7], [12, 7]),  # and never more than 12 hours
    (2, [0, 0], [0, 0]),
])
def test_a_day_never_takes_more_than_its_free_time(knows_calendar, hours_per_day, free, hours):
    free_hours = dict(zip([JAN_4, JAN_5], free))
    hours_by_day = controller.share_out(hours_per_day, free_hours, knows_calendar)
    assert list(hours_by_day.values()) == hours


def test_a_day_with_only_half_an_hour_left_gets_no_work():
    free_hours = {JAN_4: 0.5, JAN_5: 14}
    assert controller.share_out(2, free_hours, knows_calendar=False) == {JAN_4: 0, JAN_5: 2}


# ---------- The recommendation ----------

def test_starting_today_is_still_on_track():
    result = controller.recommend(4, 1.4, JAN_10, 1.5, today=date(2027, 1, 6))
    assert result["status"] == "on track"
    assert result["start_by"] == date(2027, 1, 6)
    assert result["needed_hours_per_day"] is None


def test_a_task_that_does_not_fit():
    # 30 hours in 2 days is 15 hours a day.
    result = controller.recommend(30, 1.0, JAN_10, 3, today=date(2027, 1, 8))
    assert result["needed_hours_per_day"] == pytest.approx(15)
    assert not result["fits"]


def test_exactly_12_hours_a_day_still_fits():
    result = controller.recommend(24, 1.0, JAN_10, 3, today=date(2027, 1, 8))
    assert result["needed_hours_per_day"] == 12
    assert result["fits"]


@pytest.mark.parametrize("expected, hours, start_by", [
    (1.5, [4, 0, 1.5], JAN_6),
    (1.6, [4, 0, 1.5], JAN_4),  # Tuesday takes no work, so Monday has to
    (5.5, [4, 0, 1.5], JAN_4),
    (9, [4, 0, 1.5], JAN_4),  # it is not enough, so start as early as possible
    (9, [0, 4, 1.5], JAN_5),
    (9, [0, 0, 0], JAN_4),
])
def test_counting_back_over_days_with_different_hours(expected, hours, start_by):
    hours_by_day = dict(zip([JAN_4, JAN_5, JAN_6], hours))
    assert controller.start_date_in_calendar(expected, hours_by_day) == start_by


def test_the_start_date_depends_on_the_free_time_of_every_day():
    task = {"estimated_hours": 2, "factor": 1.0, "deadline": date(2027, 1, 7), "hours_per_day": 2,
            "today": JAN_4}
    assert controller.recommend(**task)["start_by"] == JAN_6
    assert controller.recommend(**task, free_hours=FREE_MONDAY)["start_by"] == JAN_4


def test_days_left_counts_today():
    assert controller.days_left(JAN_10, today=date(2027, 1, 8)) == 2
    assert controller.days_left(JAN_10, today=date(2027, 1, 9)) == 1
    assert controller.days_left(JAN_10, today=JAN_10) == 1


# ---------- The calendar ----------

def make_calendar_plan(plan_code="AAAAA", created="2027-01-01 10:00", **changes):
    """A task of 5.6 hours at 1.5 hours a day, for January 6 to 9. It is in the calendar AAAAA."""
    plan = {"plan_code": plan_code, "calendar_code": "AAAAA", "expected_hours": 5.6,
            "created_at": pd.Timestamp(created, tz="Asia/Jerusalem"), "hours_per_day": 1.5,
            "start_by": date(2027, 1, 6), "deadline": JAN_10}
    return {**plan, **changes}


def make_calendar(*plans, reported_codes=()):
    """The open tasks of the calendar AAAAA, with their time slots."""
    reports = pd.DataFrame({"plan_code": list(reported_codes)})
    tasks = controller.open_tasks(["AAAAA"], pd.DataFrame(plans), reports)
    for task in tasks:
        task["slots"] = controller.time_slots(task, task["start_by"], [], knows_calendar=False,
                                              now=task["created_at"])
    return tasks


def test_a_finished_task_leaves_the_calendar_and_the_others_keep_their_number():
    first = make_calendar_plan("AAAAA")
    second = make_calendar_plan("BBBBB", created="2027-01-02 10:00")
    tasks = make_calendar(first, second, reported_codes=["AAAAA"])
    assert [(task["plan_code"], task["number"]) for task in tasks] == [("BBBBB", 1)]


def test_a_calendar_shows_only_its_own_tasks_by_deadline():
    late = make_calendar_plan("AAAAA", deadline=date(2027, 1, 20))
    early = make_calendar_plan("BBBBB", created="2027-01-02 10:00")
    somebody_else = make_calendar_plan("CCCCC", calendar_code="CCCCC")
    tasks = make_calendar(late, early, somebody_else)
    assert [task["plan_code"] for task in tasks] == ["BBBBB", "AAAAA"]


@pytest.mark.parametrize("field", ["created_at", "expected_hours", "deadline", "hours_per_day",
                                   "start_by"])
def test_a_plan_that_somebody_broke_by_hand_is_not_in_the_calendar(field):
    tasks = make_calendar(make_calendar_plan("AAAAA"), make_calendar_plan("BBBBB", **{field: None}))
    assert [task["plan_code"] for task in tasks] == ["AAAAA"]


def test_every_plan_code_opens_its_calendar():
    plans = pd.DataFrame([make_calendar_plan("AAAAA"), make_calendar_plan("BBBBB")])
    assert controller.find_calendar("BBBBB", plans) == "AAAAA"
    assert controller.find_calendar("ZZZZZ", plans) is None


def test_a_day_shows_its_work_total_and_deadlines():
    tasks = make_calendar(make_calendar_plan("AAAAA"),
                          make_calendar_plan("BBBBB", deadline=date(2027, 1, 8)))
    # BBBBB has 5.6 hours for January 6 and 7, so 3 on both days. AAAAA has 1.5 a day.
    day = controller.calendar_day(tasks, date(2027, 1, 7))
    assert [(task["plan_code"], hours) for task, hours in day["work"]] == [
        ("BBBBB", 3), ("AAAAA", 1.5)]
    assert day["total"] == 4.5
    assert day["due"] == []
    day = controller.calendar_day(tasks, date(2027, 1, 8))
    assert [task["plan_code"] for task in day["due"]] == ["BBBBB"]


def test_the_weeks_go_from_this_sunday_to_the_last_deadline():
    tasks = make_calendar(make_calendar_plan())
    weeks = controller.calendar_weeks(tasks, today=date(2026, 12, 30))
    assert [week[0]["date"] for week in weeks] == [
        date(2026, 12, 27), date(2027, 1, 3), date(2027, 1, 10)]
    assert all(len(week) == 7 for week in weeks)


def test_the_weeks_also_show_work_after_the_deadline():
    task = {**make_calendar_plan(), "slots": [make_event("2027-01-19 17:00", "2027-01-19 18:30")]}
    weeks = controller.calendar_weeks([task], today=date(2027, 1, 12))
    assert [week[0]["date"] for week in weeks] == [JAN_10, date(2027, 1, 17)]


def test_a_far_deadline_does_not_make_the_calendar_too_long():
    tasks = make_calendar(make_calendar_plan(deadline=date(2027, 12, 31)))
    weeks = controller.calendar_weeks(tasks, today=date(2027, 1, 1))
    assert len(weeks) == config.CALENDAR_WEEKS


# ---------- Time slots for the work ----------

def show_slots(task, now, first_day=None, events=(), knows_calendar=False, **options):
    """The time slots of a task, such as 04/01 17:00 to 18:30. They start today, or later."""
    now = israel_time(now)
    slots = controller.time_slots(task, first_day or now.date(), list(events), knows_calendar, now,
                                  **options)
    return [f"{start:%d/%m %H:%M} to {end:%H:%M}" for start, end in slots]


@pytest.mark.parametrize("hours, events, slots", [
    (1.5, [], ["17:00 to 18:30"]),
    # It just fits in between, with a break of half an hour before and after it
    (1.5, [("10:00", "16:30"), ("19:00", "20:00")], ["17:00 to 18:30"]),
    (2, [("16:00", "18:15")], ["19:00 to 21:00"]),  # later is closer to 17:00
    (2, [("17:30", "21:00")], ["15:00 to 17:00"]),  # earlier is closer
    (3, [("08:00", "15:00"), ("17:00", "18:00")], ["18:30 to 21:30"]),
    (4, [("08:00", "15:00"), ("18:00", "19:00")], ["16:00 to 17:30", "19:30 to 22:00"]),  # split
    (5, [("08:00", "13:00"), ("15:00", "17:00")], ["14:00 to 14:30", "17:30 to 22:00"]),
    (2, [("08:00", "20:30")], ["21:00 to 22:00"]),  # there is only one free hour
    (2, [("08:00", "22:00")], []),
])
def test_the_work_gets_the_free_time_closest_to_the_afternoon(hours, events, slots):
    task = make_calendar_plan(expected_hours=hours, deadline=JAN_5)
    events = [make_event(f"2027-01-04 {start}", f"2027-01-04 {end}") for start, end in events]
    assert show_slots(task, "2027-01-04 07:00", events=events) == [f"04/01 {slot}" for slot in slots]


@pytest.mark.parametrize("first_day, days", [
    (None, ["01/01", "02/01", "03/01", "04/01"]),
    (date(2027, 1, 6), ["06/01", "07/01", "08/01", "09/01"]),
])
def test_the_work_starts_today_or_on_the_day_that_the_user_chose(first_day, days):
    # Every day gets the user's hours, and the last day the rest of the 5 hours
    slots = show_slots(make_calendar_plan(expected_hours=4.8), "2027-01-01 10:00", first_day)
    assert slots == [f"{day} 17:00 to 18:30" for day in days[:3]] + [f"{days[3]} 17:00 to 17:30"]


@pytest.mark.parametrize("events, first_slot", [
    ([], "07/01 10:00 to 11:30"),
    ([make_event("2027-01-07 10:00", "2027-01-07 13:00")], "07/01 08:00 to 09:30"),  # the closest
])
def test_the_first_day_starts_close_to_the_time_that_the_user_chose(events, first_slot):
    task = make_calendar_plan(expected_hours=4.5)
    slots = show_slots(task, "2027-01-06 07:00", date(2027, 1, 7), events, first_time=time(10))
    assert slots == [first_slot, "08/01 17:00 to 18:30", "09/01 17:00 to 18:30"]


@pytest.mark.parametrize("now, slot, events, starts", [
    ("07:00", ("17:00", "20:00"), [],
     ["08:00", "09:00", "10:00", "11:00", "12:00", "13:00", "14:00", "15:00", "16:00", "17:00",
      "18:00", "19:00"]),
    ("07:00", ("19:30", "21:00"), [("10:00", "19:00")], ["08:00", "19:30", "20:30"]),
    ("14:10", ("17:00", "20:00"), [], ["14:30", "15:30", "16:30", "17:00", "17:30", "18:30"]),
    ("07:00", ("17:00", "19:00"), [("08:00", "16:30"), ("19:30", "22:00")], ["17:00"]),
    ("17:40", ("17:00", "20:00"), [], ["17:00", "18:00", "19:00"]),  # they have already started
])
def test_the_user_can_choose_from_the_free_times_of_the_day(now, slot, events, starts):
    slot, *events = [make_event(f"2027-01-04 {start}", f"2027-01-04 {end}")
                     for start, end in [slot, *events]]
    choice = controller.slots_to_choose(slot, date(2027, 1, 4), events,
                                        israel_time(f"2027-01-04 {now}"))
    assert [f"{start:%H:%M}" for start, end in choice] == starts
    assert {end - start for start, end in choice} == {slot[1] - slot[0]}  # all just as long


def test_a_work_time_can_move_to_the_free_times_of_another_day():
    lecture = make_event("2027-01-08 09:30", "2027-01-08 20:00")
    choice = controller.slots_to_choose(SLOT, date(2027, 1, 8), [lecture], JAN_4_MORNING)
    assert choice == [make_event("2027-01-08 20:30", "2027-01-08 22:00")]


def test_a_time_slot_on_another_day_has_the_same_hours():
    assert controller.on_day(SLOT, JAN_4) == make_event("2027-01-04 17:00", "2027-01-04 18:30")
    # In summer the clock in Israel is an hour ahead, and it is still 17:00
    assert controller.on_day(SLOT, date(2027, 7, 1)) == make_event("2027-07-01 17:00",
                                                                   "2027-07-01 18:30")


def test_the_hours_stay_the_same_next_to_another_task():
    other_task = make_event("2027-01-07 17:00", "2027-01-07 18:30")
    task = make_calendar_plan(expected_hours=4.5)
    assert show_slots(task, "2027-01-07 07:00", events=[other_task]) == [
        "07/01 15:00 to 16:30", "08/01 17:00 to 18:30", "09/01 17:00 to 18:30"]


def test_after_a_late_start_the_days_that_are_left_take_more_work():
    # 5.6 hours, in half hours, and only two hours are left today
    assert show_slots(make_calendar_plan(), "2027-01-08 20:00") == [
        "08/01 20:00 to 22:00", "09/01 17:00 to 21:00"]


def test_nobody_works_more_than_12_hours_on_one_day():
    task = make_calendar_plan(expected_hours=20)
    assert show_slots(task, "2027-01-10 07:00") == ["10/01 10:00 to 22:00"]


@pytest.mark.parametrize("day", ["10", "12"])
def test_on_the_deadline_and_after_it_the_work_is_today(day):
    assert show_slots(make_calendar_plan(), f"2027-01-{day} 09:00") == [f"{day}/01 16:00 to 22:00"]


def test_if_the_first_day_is_too_late_for_the_deadline_the_work_starts_today():
    task = make_calendar_plan(expected_hours=3)
    assert show_slots(task, "2027-01-05 07:00", first_day=date(2027, 1, 12)) == [
        "05/01 17:00 to 18:30", "06/01 17:00 to 18:30"]


def test_late_in_the_evening_the_work_starts_tomorrow():
    # Only the time from 21:30 to 22:00 is left, and that is too short to start
    task = make_calendar_plan(expected_hours=1.5)
    assert show_slots(task, "2027-01-04 21:20") == ["05/01 17:00 to 18:30"]


BUSY_TUESDAY = [make_event("2027-01-05 08:00", "2027-01-05 20:30"),
                make_event("2027-01-06 08:00", "2027-01-06 16:30")]


@pytest.mark.parametrize("hours, slots", [
    (2, ["04/01 17:00 to 19:00"]),
    (5, ["04/01 17:00 to 21:00", "06/01 17:00 to 18:00"]),
    # With more work, every day takes more, and in the end Tuesday too
    (9, ["04/01 15:00 to 22:00", "06/01 17:00 to 19:00"]),
    (17.5, ["04/01 10:00 to 22:00", "05/01 21:00 to 22:00", "06/01 17:00 to 21:30"]),
])
def test_a_free_monday_gets_the_most_work_and_a_busy_tuesday_the_least(hours, slots):
    task = make_calendar_plan(expected_hours=hours, hours_per_day=2, deadline=date(2027, 1, 7))
    assert show_slots(task, "2027-01-04 07:00", events=BUSY_TUESDAY, knows_calendar=True) == slots


def test_a_time_slot_is_never_in_the_past():
    task = make_calendar_plan(expected_hours=1, deadline=JAN_5)
    assert show_slots(task, "2027-01-04 18:10") == ["04/01 18:30 to 19:30"]


@pytest.mark.parametrize("busy_from, fits", [("14:30", True), ("14:00", False)])
def test_we_notice_if_the_work_does_not_fit_into_the_free_time(busy_from, fits):
    task = make_calendar_plan()  # 5.6 hours, all on January 10, and they need a break after them
    busy = make_event(f"2027-01-10 {busy_from}", "2027-01-10 22:00")
    task["slots"] = controller.time_slots(task, JAN_10, [busy], knows_calendar=False,
                                          now=israel_time("2027-01-10 07:00"))
    assert controller.has_time_for_all(task) == fits


def test_a_time_slot_that_is_over_leaves_the_list():
    assert controller.slots_to_come([SLOT, NEXT_SLOT], israel_time("2027-01-06 18:00")) == [
        SLOT, NEXT_SLOT]
    assert controller.slots_to_come([SLOT, NEXT_SLOT], israel_time("2027-01-06 18:30")) == [
        NEXT_SLOT]


# ---------- The hour of the deadline ----------

@pytest.mark.parametrize("hour, due", [
    ({"due_time": "14:00"}, "2027-01-10 14:00"),
    ({"due_time": ""}, "2027-01-11 00:00"),
    ({}, "2027-01-11 00:00"),  # a new plan has no such field yet
])
def test_a_task_is_due_at_its_hour_or_at_the_end_of_the_day(hour, due):
    assert controller.due_moment(make_calendar_plan(**hour), JAN_4_MORNING) == israel_time(due)


def test_no_work_is_planned_after_the_hour_of_the_deadline():
    task = make_calendar_plan(expected_hours=3, due_time="14:00")
    events = controller.after_deadline(task, israel_time("2027-01-10 07:00"))
    assert show_slots(task, "2027-01-10 07:00", events=events) == ["10/01 10:30 to 13:30"]
    # When it is over, the work can only come after it
    assert controller.after_deadline(task, israel_time("2027-01-10 14:00")) == []


@pytest.mark.parametrize("now, deadline, due_time, is_too_late", [
    ("2027-01-04 07:00", "2027-01-07", "", False),
    ("2027-01-04 07:00", "2027-01-07", "20:30", False),  # NEXT_SLOT ends just in time
    ("2027-01-04 07:00", "2027-01-07", "20:00", True),
    ("2027-01-04 07:00", "2027-01-06", "", True),
    ("2027-01-07 07:00", "2027-01-06", "", False),  # after the deadline all the work is late
])
def test_we_notice_if_the_work_is_planned_for_after_the_deadline(now, deadline, due_time,
                                                                 is_too_late):
    task = make_calendar_plan(deadline=date.fromisoformat(deadline), due_time=due_time)
    slots = [SLOT, NEXT_SLOT]
    assert controller.ends_too_late(slots, task, israel_time(now)) == is_too_late


@pytest.mark.parametrize("deadline, due_time, is_fine", [
    (JAN_5, "", True), (JAN_4, "", True), (JAN_4, "14:01", True), (JAN_4, "14:00", False),
    (None, "", False), (None, "14:01", False),
])
def test_a_new_deadline_has_a_day_and_is_still_to_come(deadline, due_time, is_fine):
    task = make_calendar_plan(deadline=deadline, due_time=due_time)
    problem = controller.deadline_problem(task, israel_time("2027-01-04 14:00"))
    assert (problem is None) == is_fine


# ---------- Google Calendar and Apple Calendar ----------

SLOT = make_event("2027-01-06 17:00", "2027-01-06 18:30")
NEXT_SLOT = make_event("2027-01-07 19:00", "2027-01-07 20:30")


def calendar_events(now="2027-01-04 07:00"):
    """The events of a task with two time slots and its deadline on January 10."""
    task = make_calendar_plan(slots=[SLOT, NEXT_SLOT])
    return controller.calendar_events(task, "Math & more", "Deadline: Math", israel_time(now))


def test_the_events_are_the_times_to_come_and_the_deadline():
    work, next_work, deadline = calendar_events()
    assert work == {"title": "Math & more", "start": SLOT[0], "end": SLOT[1], "all_day": False}
    assert deadline == {"title": "Deadline: Math", "start": JAN_10, "end": date(2027, 1, 11),
                        "all_day": True}
    assert calendar_events(now="2027-01-06 19:00") == [next_work, deadline]
    assert calendar_events(now="2027-01-10 20:00") == [deadline]
    assert calendar_events(now="2027-01-11 07:00") == []  # it is over too


def test_the_google_calendar_link_has_the_event_filled_in():
    link = controller.google_calendar_link(calendar_events()[0], "Code: AAAAA")
    address, _, values = link.partition("?")
    assert address == "https://calendar.google.com/calendar/render"
    assert parse_qs(values) == {
        "action": ["TEMPLATE"],
        "text": ["Math & more"],
        "details": ["Code: AAAAA"],
        "dates": ["20270106T170000/20270106T183000"],
        "ctz": ["Asia/Jerusalem"],
        "crm": ["BUSY"],
    }


def test_the_link_for_a_deadline_is_for_the_whole_day():
    values = parse_qs(controller.google_calendar_link(calendar_events()[-1], ""))
    assert values["dates"] == ["20270110/20270111"]
    assert values["crm"] == ["AVAILABLE"]  # the user is still free on this day


def test_the_calendar_file_has_all_the_events():
    file = controller.calendar_file(make_calendar_plan(), calendar_events(), "One\nTwo, three")
    lines = file.split("\r\n")
    assert lines[0] == "BEGIN:VCALENDAR" and lines[-2:] == ["END:VCALENDAR", ""]
    assert "DTSTART;VALUE=DATE:20270110" in lines  # the whole day of the deadline
    assert "DTSTAMP:20270101T080000Z" in lines  # 10:00 in Israel is 8:00 in world time
    assert r"DESCRIPTION:One\nTwo\, three" in lines

    # The package that reads a user's calendar can read our file too
    work, next_work, deadline = icalendar.Calendar.from_ical(file).events
    assert (work.start, work.end, work["SUMMARY"]) == (*SLOT, "Math & more")
    assert (next_work.start, next_work["TRANSP"]) == (NEXT_SLOT[0], "OPAQUE")
    assert (deadline.start, deadline.end) == (JAN_10, date(2027, 1, 11))
    assert (deadline["SUMMARY"], deadline["TRANSP"]) == ("Deadline: Math", "TRANSPARENT")
    assert len({event["UID"] for event in [work, next_work, deadline]}) == 3


# ---------- Insights ----------

def test_summary_by_task_type_and_by_course():
    tasks = make_tasks([1.0, 2.0])  # estimates of 2 hours that took 2 and 4 hours
    averages = {"report_count": 2, "estimated_hours": 2.0, "actual_hours": 3.0}
    assert controller.summary_by("type_id", tasks).to_dict("records") == [
        {"type_id": "T1", **averages}]
    assert controller.summary_by("course_id", tasks).to_dict("records") == [
        {"course_id": "C1", **averages}]


# ---------- Checking what the user typed ----------

def plan_problems(today=date(2027, 1, 1), **changes):
    """The fields with a problem, after changing some fields of a good plan."""
    return list(controller.validate_plan(make_plan(**changes), {"T1", "T2"}, {"C1", "C2"}, today))


def report_problems(plan_codes=frozenset({"AB2CD"}), reported_codes=(), **changes):
    """The fields with a problem, after changing some fields of a good report."""
    report = {"plan_code": "AB2CD", "actual_hours": 3, "on_time": True, **changes}
    return list(controller.validate_report(report, plan_codes, reported_codes))


def test_good_plans_are_accepted():
    assert plan_problems() == []
    assert plan_problems(today=JAN_10) == []
    assert plan_problems(hours_per_day=0.5) == []
    assert plan_problems(hours_per_day=12) == []


@pytest.mark.parametrize("field, value", [
    ("type_id", "T9"),
    ("type_id", None),
    ("course_id", "C9"),
    ("course_id", None),
    ("hours_per_day", 0),
    ("hours_per_day", 12.5),
    ("deadline", date(2026, 12, 31)),
    ("deadline", None),
])
def test_a_bad_field_in_a_plan_gets_a_message(field, value):
    assert plan_problems(**{field: value}) == [field]


def test_a_plan_needs_an_assignment():
    assert plan_problems(has_assignment=False) == ["assignment"]


@pytest.mark.parametrize("own_hours, is_fine", [
    (0.4, False), (0.5, True), (100, True), (101, False), (None, False),
])
def test_a_past_task_needs_what_the_student_expected_but_no_deadline(own_hours, is_fine):
    past_task = {"course_id": "C1", "type_id": "T1", "has_assignment": True, "is_retro": True,
                 "own_hours": own_hours}
    problems = controller.validate_plan(past_task, {"T1"}, {"C1"})
    assert list(problems) == ([] if is_fine else ["own_hours"])


@pytest.mark.parametrize("actual_hours, is_fine", [
    (0.4, False), (0.5, True), (200, True), (201, False), (None, False),
])
def test_actual_hours_limits(actual_hours, is_fine):
    assert (report_problems(actual_hours=actual_hours) == []) == is_fine


def test_unknown_plan_code_is_rejected():
    assert report_problems(plan_code="ZZZZZ") == ["plan_code"]


def test_on_time_must_be_answered():
    assert report_problems(on_time=None) == ["on_time"]
    assert report_problems(on_time=False) == []


def test_the_report_of_a_past_task_needs_no_plan_code():
    assert controller.validate_report({"actual_hours": 3, "on_time": True}) == {}


def test_a_plan_code_can_be_typed_with_small_letters_and_spaces():
    assert controller.clean_plan_code(" ab2 cd ") == "AB2CD"
