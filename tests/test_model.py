"""Tests for the model. They use a pretend sheet, so they never touch the real one.

All the numbers here are invented for testing.
"""

from datetime import date

import pandas as pd
import pytest

import config
import controller
import model


class PretendTab:
    """Works like one tab of a Google Sheet, but only in memory."""

    def __init__(self, columns, rows=()):
        self.columns = columns
        self.rows = [list(row) for row in rows]

    def get_all_records(self, **options):
        return [dict(zip(self.columns, row)) for row in self.rows]

    def append_row(self, cells, **options):
        self.rows.append(cells)


class BrokenTab:
    """A tab that can't be reached."""

    def get_all_records(self, **options):
        raise ConnectionError("no internet")

    def append_row(self, cells, **options):
        raise ConnectionError("no internet")


def use_tabs(monkeypatch, tabs):
    """Make the model use these tabs instead of the real sheet."""
    def open_tabs():
        return tabs
    open_tabs.clear = lambda: None
    monkeypatch.setattr(model, "open_tabs", open_tabs)
    model.load_task_types.clear()
    model.load_plans.clear()
    model.load_reports.clear()


@pytest.fixture
def tabs(monkeypatch):
    """Three pretend tabs: the task types are filled in, the other two are empty."""
    tabs = {name: PretendTab(columns) for name, columns in model.TABLES.items()}
    tabs["task_types"].rows = config.TASK_TYPES
    use_tabs(monkeypatch, tabs)
    return tabs


def save_example_plan(**changes):
    plan = {"type_id": "T1", "estimated_hours": 4, "factor_used": 1.4, "expected_hours": 5.6,
            "deadline": date(2027, 1, 10), "hours_per_day": 1.5, "start_by": date(2027, 1, 6)}
    plan.update(changes)
    return model.save_plan(**plan)


def test_there_are_five_task_types(tabs):
    task_types = model.load_task_types()
    assert list(task_types["type_id"]) == ["T1", "T2", "T3", "T4", "T5"]
    assert list(task_types["start_factor"]) == [1.0] * 5


def test_an_empty_sheet_works(tabs):
    tasks = controller.finished_tasks(model.load_plans(), model.load_reports(), test_mode=False)
    assert controller.correction_factor("T1", tasks, start_factor=1.0) == (1.0, 0)


def test_a_saved_plan_can_be_read_back(tabs):
    code = save_example_plan()
    plan = model.load_plans().iloc[0]
    assert plan["plan_code"] == code
    assert plan["estimated_hours"] == 4
    assert plan["deadline"] == "2027-01-10"
    assert plan["start_by"] == "2027-01-06"
    assert plan["source"] == "web"
    assert not plan["is_retro"]


def test_a_past_task_has_empty_dates(tabs):
    save_example_plan(deadline=None, hours_per_day=None, start_by=None, is_retro=True)
    row = dict(zip(model.TABLES["plans"], tabs["plans"].rows[0]))
    assert row["deadline"] == row["hours_per_day"] == row["start_by"] == ""
    assert row["is_retro"]
    assert len(model.load_plans()) == 1


def test_a_report_changes_the_next_factor(tabs):
    code = save_example_plan(estimated_hours=2)
    model.save_report(code, actual_hours=8, on_time=True)
    tasks = controller.finished_tasks(model.load_plans(), model.load_reports(), test_mode=False)
    factor, report_count = controller.correction_factor("T1", tasks, start_factor=1.0)
    assert factor == pytest.approx((4 + 5) / 6)
    assert report_count == 1


def test_new_rows_are_added_after_the_old_ones(tabs):
    first = save_example_plan()
    second = save_example_plan()
    assert [row[0] for row in tabs["plans"].rows] == [first, second]


def test_times_are_israel_time(tabs):
    save_example_plan()
    saved = tabs["plans"].rows[0][1]
    assert saved.endswith("+02:00") or saved.endswith("+03:00")
    assert str(model.load_plans()["created_at"].dt.tz) == "Asia/Jerusalem"


def test_plan_codes_are_easy_to_read():
    codes = [model.new_code([]) for _ in range(500)]
    assert all(len(code) == 5 for code in codes)
    assert not set("".join(codes)) & set("0O1I")


def test_a_code_is_never_used_twice(monkeypatch):
    picks = iter(["AAAAA", "BBBBB"])
    monkeypatch.setattr(model.random, "choices", lambda *args, **options: next(picks))
    assert model.new_code(["AAAAA"]) == "BBBBB"


def test_rows_broken_by_hand_are_skipped(tabs):
    save_example_plan()
    for bad_hours in ["", "four", 0, -2, 1000]:
        tabs["plans"].rows.append(["BADDD", "", "T1", bad_hours, 1, 1, "", "", "", False, "web"])
    model.load_plans.clear()
    assert len(model.load_plans()) == 1


def test_a_friendly_error_when_the_sheet_is_unreachable(monkeypatch):
    use_tabs(monkeypatch, {name: BrokenTab() for name in model.TABLES})
    with pytest.raises(model.SheetError, match="try again"):
        model.load_plans()


def test_a_failed_save_is_an_error_too(tabs):
    tabs["plans"] = BrokenTab()
    model.load_plans.clear()
    with pytest.raises(model.SheetError):
        save_example_plan()


def test_no_notebook_file_is_fine(monkeypatch):
    monkeypatch.setattr(config, "FACTORS_FILE", "data/there_is_no_such_file.csv")
    assert model.load_notebook_factors() is None


def test_the_notebook_file_is_read(monkeypatch, tmp_path):
    path = tmp_path / "factors.csv"
    path.write_text("type_id,mean_ratio,n,cutoff\nT1,1.5,10,2027-01-06T12:00:00+02:00\n")
    monkeypatch.setattr(config, "FACTORS_FILE", str(path))
    factors = model.load_notebook_factors()
    assert factors.loc[0, "mean_ratio"] == 1.5
    assert factors.loc[0, "cutoff"] == pd.Timestamp("2027-01-06 12:00", tz="Asia/Jerusalem")
