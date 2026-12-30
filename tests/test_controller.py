"""Tests for the controller. All the numbers here are invented for testing.

Run them from the main folder with:  python -m pytest
"""

from datetime import date

import pandas as pd
import pytest

import controller

JAN_10 = date(2027, 1, 10)


# ---------- Helpers that build small tables ----------

def make_plans(estimates, type_id="T1", source="web"):
    """One plan for each estimate, with the codes P0, P1, P2 and so on."""
    return pd.DataFrame({
        "plan_code": [f"P{i}" for i in range(len(estimates))],
        "type_id": type_id,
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


def make_tasks(ratios, day="2027-01-05"):
    """Finished tasks with these ratios. Every estimate is 2 hours."""
    plans = make_plans([2] * len(ratios))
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
    factor, report_count = controller.correction_factor("T1", tasks, start_factor=1.0)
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
    factor, report_count = controller.correction_factor("T1", tasks, start_factor=1.0)
    assert factor == 1.0
    assert report_count == 0
    assert controller.evidence_level(report_count) == "Low"


def test_6_notebook_factor_and_two_later_reports():
    older = make_tasks([3.0, 3.0, 3.0], day="2027-01-05")
    later = make_tasks([2.0, 1.8], day="2027-01-07")
    tasks = pd.concat([older, later])
    factors = make_notebook_factors(mean_ratio=1.5, n=10)
    factor, report_count = controller.correction_factor("T1", tasks, 1.0, factors)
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
    factor, report_count = controller.correction_factor("T1", normal, 1.0)
    assert factor == 1.0
    assert report_count == 1

    testing = controller.finished_tasks(plans, reports, test_mode=True)
    factor, report_count = controller.correction_factor("T1", testing, 1.0)
    assert factor == pytest.approx((1 + 4 + 5) / 7)
    assert report_count == 2


def test_9_second_report_for_the_same_plan_is_rejected():
    assert check_report(reported_codes=set()) == []
    assert check_report(reported_codes={"AB2CD"}) == ["plan_code"]


# ---------- More cases ----------

def test_other_task_types_do_not_change_the_factor():
    tasks = make_tasks([3.0, 3.0])
    factor, report_count = controller.correction_factor("T2", tasks, start_factor=1.0)
    assert factor == 1.0
    assert report_count == 0


def test_notebook_factor_with_too_few_reports_is_ignored():
    tasks = make_tasks([2.0])
    factors = make_notebook_factors(mean_ratio=9.0, n=2)
    factor, report_count = controller.correction_factor("T1", tasks, 1.0, factors)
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


def check_report(**changes):
    """Validate a good report, after changing some of its fields."""
    report = {"plan_code": "AB2CD", "actual_hours": 3, "on_time": True,
              "plan_codes": {"AB2CD"}, "reported_codes": set()}
    report.update(changes)
    return list(controller.validate_report(**report))


def check_plan(**changes):
    """Validate a good plan, after changing some of its fields."""
    plan = {"type_id": "T1", "estimated_hours": 4, "known_types": {"T1", "T2"},
            "deadline": JAN_10, "hours_per_day": 1.5, "today": date(2027, 1, 1)}
    plan.update(changes)
    return list(controller.validate_plan(**plan))


def test_good_plans_are_accepted():
    assert check_plan() == []
    assert check_plan(today=JAN_10) == []
    assert check_plan(estimated_hours=0.5, hours_per_day=0.5) == []
    assert check_plan(estimated_hours=100, hours_per_day=12) == []


@pytest.mark.parametrize("field, value", [
    ("type_id", "T9"),
    ("type_id", None),
    ("estimated_hours", 0.4),
    ("estimated_hours", 101),
    ("estimated_hours", None),
    ("hours_per_day", 0),
    ("hours_per_day", 12.5),
    ("deadline", date(2026, 12, 31)),
    ("deadline", None),
])
def test_a_bad_field_in_a_plan_gets_a_message(field, value):
    assert check_plan(**{field: value}) == [field]


def test_a_past_task_needs_no_deadline_or_hours_per_day():
    assert check_plan(is_retro=True, deadline=None, hours_per_day=None) == []


@pytest.mark.parametrize("actual_hours, is_fine", [
    (0.4, False), (0.5, True), (200, True), (201, False), (None, False),
])
def test_actual_hours_limits(actual_hours, is_fine):
    assert (check_report(actual_hours=actual_hours) == []) == is_fine


def test_unknown_plan_code_is_rejected():
    assert check_report(plan_code="ZZZZZ") == ["plan_code"]


def test_on_time_must_be_answered():
    assert check_report(on_time=None) == ["on_time"]
    assert check_report(on_time=False) == []


def test_a_past_task_needs_no_plan_code():
    assert check_report(is_retro=True, plan_code=None) == []


def test_a_plan_code_can_be_typed_with_small_letters_and_spaces():
    assert controller.clean_plan_code(" ab2 cd ") == "AB2CD"


def test_days_left_counts_today():
    assert controller.days_left(JAN_10, today=date(2027, 1, 8)) == 2
    assert controller.days_left(JAN_10, today=date(2027, 1, 9)) == 1
    assert controller.days_left(JAN_10, today=JAN_10) == 1


def test_summary_by_type():
    tasks = make_tasks([1.0, 2.0])  # estimates of 2 hours that took 2 and 4 hours
    task_types = pd.DataFrame({"type_id": ["T1", "T2"], "name": ["Essay", "Problem set"]})
    summary = controller.summary_by_type(tasks, task_types)
    assert summary.to_dict("records") == [
        {"type_id": "T1", "report_count": 2, "estimated_hours": 2.0, "actual_hours": 3.0,
         "name": "Essay"}]
