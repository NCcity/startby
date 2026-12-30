"""Tests for the model. They use a pretend sheet and a pretend AI, never the real ones.

All the numbers here are invented for testing.
"""

import io
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
import requests

import config
import controller
import model
from pretend_sheet import BrokenTab, PretendTab, use_tabs

DOCS = Path(__file__).parent.parent / "docs"


def save_example_plan(**changes):
    plan = {"type_id": "T1", "subject_id": "S1", "estimate_from": "own", "estimated_hours": 4,
            "factor_used": 1.4, "expected_hours": 5.6, "deadline": date(2027, 1, 10),
            "hours_per_day": 1.5, "start_by": date(2027, 1, 6), "is_retro": False, "source": "web"}
    return model.save_plan({**plan, **changes})


# ---------- Reading and saving ----------

def test_the_lists_that_a_user_can_choose_from(tabs):
    task_types = model.load_task_types()
    assert list(task_types["type_id"]) == ["T1", "T2", "T3", "T4", "T5"]
    assert list(task_types["start_factor"]) == [1.0] * 5
    assert list(model.load_subjects()["subject_id"]) == [f"S{i}" for i in range(1, 8)]


def test_an_empty_sheet_works(tabs):
    tasks = controller.finished_tasks(model.load_plans(), model.load_reports(), test_mode=False)
    plan = {"type_id": "T1", "subject_id": "S1", "estimate_from": "own"}
    assert controller.correction_factor(plan, tasks, start_factor=1.0) == (1.0, 0)


def test_a_saved_plan_can_be_read_back(tabs):
    code = save_example_plan()
    plan = model.load_plans().iloc[0]
    assert plan["plan_code"] == code
    assert plan["subject_id"] == "S1"
    assert plan["estimated_hours"] == 4
    assert plan["deadline"] == date(2027, 1, 10)
    assert plan["start_by"] == date(2027, 1, 6)
    assert plan["source"] == "web"
    assert not plan["is_retro"]


def test_the_first_task_starts_a_calendar_and_the_next_ones_join_it(tabs):
    first = save_example_plan(calendar_code=None)
    second = save_example_plan(calendar_code=first)
    plans = model.load_plans()
    assert list(plans["plan_code"]) == [first, second]
    assert list(plans["calendar_code"]) == [first, first]


def test_a_past_task_saves_a_plan_without_dates_and_a_report(tabs):
    plan = {"type_id": "T1", "estimated_hours": 2, "is_retro": True, "source": "web"}
    model.save_past_task(plan, {"actual_hours": 4, "on_time": True, "source": "web"})
    saved_plan, saved_report = tabs["plans"].records[0], tabs["reports"].records[0]
    assert saved_plan["deadline"] == saved_plan["hours_per_day"] == saved_plan["start_by"] == ""
    assert saved_plan["is_retro"]
    assert saved_report["plan_code"] == saved_plan["plan_code"]
    assert len(model.load_plans()) == 1


def test_a_report_changes_the_next_factor(tabs):
    code = save_example_plan(estimated_hours=2)
    model.save_report({"plan_code": code, "actual_hours": 8, "on_time": True, "source": "web"})
    tasks = controller.finished_tasks(model.load_plans(), model.load_reports(), test_mode=False)
    plan = {"type_id": "T1", "subject_id": "S1", "estimate_from": "own"}
    factor, report_count = controller.correction_factor(plan, tasks, start_factor=1.0)
    assert factor == pytest.approx((4 + 5) / 6)
    assert report_count == 1


def test_times_are_israel_time(tabs):
    save_example_plan()
    saved = tabs["plans"].records[0]["created_at"]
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
        tabs["plans"].append_row(["BADDD", "", "T1", bad_hours] + [""] * 14)
    model.load_plans.clear()
    assert len(model.load_plans()) == 1


def test_an_older_sheet_gets_the_new_headings():
    columns = model.TABLES["plans"]
    tab = PretendTab([columns[:11], ["AB2CD"] + [""] * 10])
    model.add_new_headings(tab, columns)
    assert tab.row_values(1) == columns
    assert tab.updated_cell == "L1"  # after the 11 old headings
    assert tab.col_count == len(columns)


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


# ---------- Reading a PDF ----------

@pytest.mark.parametrize("name", ["sample_assignment_en.pdf", "sample_assignment_he.pdf"])
def test_our_sample_assignments_have_seven_questions(name):
    file = io.BytesIO((DOCS / name).read_bytes())
    text, page_count = model.read_pdf(file)
    assert page_count == 1
    assert controller.count_questions(text) == 7


def test_a_file_that_is_not_a_pdf_has_no_pages():
    assert model.read_pdf(io.BytesIO(b"this is not a PDF")) == ("", 0)


# ---------- Asking the AI ----------

class PretendAnswer:
    """What Google sends back. It has only the part that the model reads."""

    def __init__(self, content):
        self.content = content

    def json(self):
        return self.content


def estimate_in(text):
    """What Google sends back if the AI writes this text."""
    return PretendAnswer({"candidates": [{"content": {"parts": [{"text": text}]}}]})


def ask_for_estimate(monkeypatch, post):
    """Ask for an estimate, but call the function post instead of Google."""
    monkeypatch.setattr(model.st, "secrets", {"gemini_key": "made-up"})
    monkeypatch.setattr(requests, "post", post)
    model.ask_gemini.clear()
    return model.ai_estimate("1. Add the numbers.", "Problem set", "Math", question_count=1)


def test_the_answer_of_the_ai_is_a_number_of_hours(monkeypatch):
    def post(*args, **options):
        return estimate_in('{"hours": 6.5}')
    assert ask_for_estimate(monkeypatch, post) == (6.5, None)


@pytest.mark.parametrize("answer", ['{"hours": 0}', '{"hours": 5000}', '{"hours": "soon"}', "Hi"])
def test_a_strange_answer_of_the_ai_is_ignored(monkeypatch, answer):
    def post(*args, **options):
        return estimate_in(answer)
    hours, problem = ask_for_estimate(monkeypatch, post)
    assert hours is None
    assert problem


def test_if_google_refuses_we_get_its_reason(monkeypatch):
    def post(*args, **options):
        return PretendAnswer({"error": {"code": 429, "message": "You used all of today's quota."}})
    assert ask_for_estimate(monkeypatch, post) == (None, "You used all of today's quota.")


def test_no_answer_from_the_ai_is_fine_and_never_shows_our_key(monkeypatch):
    def post(*args, headers, **options):
        raise requests.ConnectionError(f"no internet, headers {headers}")
    assert ask_for_estimate(monkeypatch, post) == (None, "ConnectionError")
