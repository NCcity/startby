"""Tests for the controller. All the numbers here are invented for testing.

Run them from the main folder with:  python -m pytest
"""

from datetime import date

import pandas as pd
import pytest

import config
import controller

JAN_10 = date(2027, 1, 10)


# ---------- Helpers that build plans and small tables ----------

def make_plan(**changes):
    """A good plan. The changes replace some of its fields."""
    plan = {"type_id": "T1", "subject_id": "S1", "estimate_from": "own", "estimated_hours": 4,
            "deadline": JAN_10, "hours_per_day": 1.5, "is_retro": False}
    return {**plan, **changes}


def make_plans(estimates, source="web", subject_id="S1", estimate_from="own"):
    """A table with one plan for each estimate, with the codes P0, P1, P2 and so on."""
    return pd.DataFrame({
        "plan_code": [f"P{i}" for i in range(len(estimates))],
        "type_id": "T1",
        "subject_id": subject_id,
        "estimate_from": estimate_from,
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


def test_the_same_subject_counts_more_than_other_subjects():
    same = make_tasks([3.0] * 5, subject_id="S1")
    other = make_tasks([2.0] * 5, subject_id="S2")
    tasks = pd.concat([same, other])
    # The other subject moves the prior from 1 to 1.5. The same subject moves it to 2.25.
    factor, report_count = controller.correction_factor(make_plan(subject_id="S1"), tasks, 1.0)
    assert factor == pytest.approx(2.25)
    assert report_count == 10


def test_a_subject_without_reports_learns_from_the_others():
    tasks = make_tasks([2.0] * 5, subject_id="S2")
    assert controller.correction_factor(make_plan(subject_id="S1"), tasks, 1.0) == (1.5, 5)


def test_own_estimates_and_pdf_estimates_are_corrected_separately():
    own = make_tasks([2.0] * 5, estimate_from="own")
    pdf = make_tasks([3.0] * 5, estimate_from="pdf")
    tasks = pd.concat([own, pdf])
    assert controller.correction_factor(make_plan(estimate_from="own"), tasks, 1.0) == (1.5, 5)
    assert controller.correction_factor(make_plan(estimate_from="pdf"), tasks, 1.0) == (2.0, 5)


def test_notebook_factor_with_too_few_reports_is_ignored():
    tasks = make_tasks([2.0])
    factors = make_notebook_factors(mean_ratio=9.0, n=2)
    factor, report_count = controller.correction_factor(make_plan(), tasks, 1.0, factors)
    assert factor == pytest.approx((2 + 5) / 6)
    assert report_count == 1


def test_the_notebook_is_not_used_for_a_pdf_estimate():
    plan = make_plan(estimate_from="pdf")
    factors = make_notebook_factors(mean_ratio=1.5, n=10)
    assert controller.correction_factor(plan, make_tasks([]), 1.0, factors) == (1.0, 0)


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


# ---------- Estimating from a PDF ----------

@pytest.mark.parametrize("text, question_count", [
    ("1. Add the numbers.\n2. Explain the result.", 2),
    ("Question 1\na. Find the price.\nb. Draw the graph.\nQuestion 2\nExplain.", 3),
    ("Exercise 1\n1) First\n2) Second\n   i. One part\n   ii. Another part", 3),
    ("שאלה 1\nא. מצאו את המחיר.\nב. ציירו את הגרף.\nשאלה 2\nהסבירו.", 3),
    ("Write an essay about inflation.\nIn 2022 the prices went up.", 1),
    ("", 1),
    ("1. Another question\n" * 500, 100),
])
def test_counting_questions(text, question_count):
    assert controller.count_questions(text) == question_count


def test_hours_from_counting(monkeypatch):
    monkeypatch.setattr(config, "PDF_HOURS", {"T1": (2, 0.5, 0.25)})
    assert controller.hours_from_counting("T1", question_count=4, page_count=2) == 4.5


def test_a_new_task_type_gets_the_general_hours(monkeypatch):
    monkeypatch.setattr(config, "PDF_HOURS_OTHER", (1, 0.5, 0))
    assert controller.hours_from_counting("T99", question_count=4, page_count=2) == 3


def test_counting_and_the_ai_are_combined(monkeypatch):
    monkeypatch.setattr(config, "AI_WEIGHT", 0.25)
    assert controller.pdf_estimate(counted_hours=4, ai_hours=8) == 5


def test_without_the_ai_we_use_our_counting():
    assert controller.pdf_estimate(counted_hours=3.6, ai_hours=None) == 3.6


def test_a_pdf_estimate_stays_between_the_limits():
    assert controller.pdf_estimate(0.1, None) == 0.5
    assert controller.pdf_estimate(150, None) == 100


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


def test_days_left_counts_today():
    assert controller.days_left(JAN_10, today=date(2027, 1, 8)) == 2
    assert controller.days_left(JAN_10, today=date(2027, 1, 9)) == 1
    assert controller.days_left(JAN_10, today=JAN_10) == 1


# ---------- The calendar ----------

def make_calendar_plan(plan_code="AAAAA", created="2027-01-01 10:00", **changes):
    """A task of 5.6 hours, for January 6 to 9. It is in the calendar AAAAA."""
    plan = {"plan_code": plan_code, "calendar_code": "AAAAA", "expected_hours": 5.6,
            "created_at": pd.Timestamp(created, tz="Asia/Jerusalem"),
            "start_by": date(2027, 1, 6), "deadline": JAN_10}
    return {**plan, **changes}


def make_calendar(*plans, reported_codes=()):
    """The open tasks of the calendar AAAAA."""
    reports = pd.DataFrame({"plan_code": list(reported_codes)})
    return controller.open_tasks("AAAAA", pd.DataFrame(plans), reports)


def test_the_work_is_spread_evenly_until_the_last_work_day():
    task = make_calendar(make_calendar_plan())[0]
    assert task["first_day"] == date(2027, 1, 6)
    assert task["last_day"] == date(2027, 1, 9)
    assert task["hours_each_day"] == pytest.approx(1.4)


def test_after_a_late_start_the_work_begins_on_the_day_of_planning():
    task = make_calendar(make_calendar_plan(created="2027-01-08 22:00"))[0]
    assert task["first_day"] == date(2027, 1, 8)
    assert task["hours_each_day"] == pytest.approx(2.8)


def test_a_task_planned_on_its_deadline_gets_that_day():
    task = make_calendar(make_calendar_plan(created="2027-01-10 09:00"))[0]
    assert task["first_day"] == task["last_day"] == JAN_10
    assert task["hours_each_day"] == pytest.approx(5.6)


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


def test_every_plan_code_opens_its_calendar():
    plans = pd.DataFrame([make_calendar_plan("AAAAA"), make_calendar_plan("BBBBB")])
    assert controller.find_calendar("BBBBB", plans) == "AAAAA"
    assert controller.find_calendar("ZZZZZ", plans) is None


def test_a_day_shows_its_work_total_and_deadlines():
    tasks = make_calendar(make_calendar_plan("AAAAA"),
                          make_calendar_plan("BBBBB", deadline=date(2027, 1, 8)))
    # BBBBB has its 5.6 hours on January 6 and 7, so 2.8 a day. AAAAA has 1.4 a day.
    day = controller.calendar_day(tasks, date(2027, 1, 7))
    assert day["total"] == pytest.approx(4.2)
    assert day["due"] == []
    day = controller.calendar_day(tasks, date(2027, 1, 8))
    assert [task["plan_code"] for task in day["due"]] == ["BBBBB"]


def test_the_weeks_go_from_this_sunday_to_the_last_deadline():
    tasks = make_calendar(make_calendar_plan())
    weeks = controller.calendar_weeks(tasks, today=date(2026, 12, 30))
    assert [week[0]["date"] for week in weeks] == [
        date(2026, 12, 27), date(2027, 1, 3), date(2027, 1, 10)]
    assert all(len(week) == 7 for week in weeks)


def test_a_far_deadline_does_not_make_the_calendar_too_long():
    tasks = make_calendar(make_calendar_plan(deadline=date(2027, 12, 31)))
    weeks = controller.calendar_weeks(tasks, today=date(2027, 1, 1))
    assert len(weeks) == config.CALENDAR_WEEKS


# ---------- Insights ----------

def test_summary_by_task_type_and_by_subject():
    tasks = make_tasks([1.0, 2.0])  # estimates of 2 hours that took 2 and 4 hours
    averages = {"report_count": 2, "estimated_hours": 2.0, "actual_hours": 3.0}
    assert controller.summary_by("type_id", tasks).to_dict("records") == [
        {"type_id": "T1", **averages}]
    assert controller.summary_by("subject_id", tasks).to_dict("records") == [
        {"subject_id": "S1", **averages}]


# ---------- Checking what the user typed ----------

def plan_problems(today=date(2027, 1, 1), **changes):
    """The fields with a problem, after changing some fields of a good plan."""
    return list(controller.validate_plan(make_plan(**changes), {"T1", "T2"}, {"S1", "S2"}, today))


def report_problems(plan_codes=frozenset({"AB2CD"}), reported_codes=(), **changes):
    """The fields with a problem, after changing some fields of a good report."""
    report = {"plan_code": "AB2CD", "actual_hours": 3, "on_time": True, **changes}
    return list(controller.validate_report(report, plan_codes, reported_codes))


def test_good_plans_are_accepted():
    assert plan_problems() == []
    assert plan_problems(today=JAN_10) == []
    assert plan_problems(estimated_hours=0.5, hours_per_day=0.5) == []
    assert plan_problems(estimated_hours=100, hours_per_day=12) == []


@pytest.mark.parametrize("field, value", [
    ("type_id", "T9"),
    ("type_id", None),
    ("subject_id", "S9"),
    ("subject_id", None),
    ("estimated_hours", 0.4),
    ("estimated_hours", 101),
    ("estimated_hours", None),
    ("hours_per_day", 0),
    ("hours_per_day", 12.5),
    ("deadline", date(2026, 12, 31)),
    ("deadline", None),
])
def test_a_bad_field_in_a_plan_gets_a_message(field, value):
    assert plan_problems(**{field: value}) == [field]


@pytest.mark.parametrize("question_count, is_fine", [
    (0, False), (1, True), (100, True), (101, False), (None, False),
])
def test_a_pdf_plan_needs_a_number_of_questions(question_count, is_fine):
    problems = plan_problems(estimate_from="pdf", question_count=question_count)
    assert (problems == []) == is_fine


def test_a_past_task_needs_no_deadline_or_hours_per_day():
    past_task = {"type_id": "T1", "subject_id": "S1", "estimate_from": "own",
                 "estimated_hours": 4, "is_retro": True}
    assert controller.validate_plan(past_task, {"T1"}, {"S1"}) == {}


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
