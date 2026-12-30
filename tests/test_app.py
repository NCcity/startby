"""Tests that use the screens the way a person does. All the numbers are invented.

They use a pretend sheet and a pretend AI, so they never touch the real ones.
"""

import re
import sys
from datetime import timedelta
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import config
import model
from pretend_sheet import BrokenTab

SAMPLE_PDF = Path(__file__).parent.parent / "docs" / "sample_assignment_en.pdf"


# ---------- Helpers that open screens and fill in forms ----------

def open_app(screen="plan", **link):
    """Open a screen. The link holds what comes after the ? in the address, such as test="1"."""
    app = AppTest.from_file("../app.py", default_timeout=10)
    for name, value in link.items():
        app.query_params[name] = value
    return app.run().switch_page(f"views/{screen}.py").run()


def fill_in_plan(app, days_until_deadline=30, hours_per_day=1.5):
    """Answer the questions that are the same for an own estimate and for a PDF."""
    today = model.current_time().date()
    app.pills(key="plan_type").select("T2")
    app.pills(key="plan_subject").select("S3")
    app.date_input(key="plan_deadline").set_value(today + timedelta(days=days_until_deadline))
    app.number_input(key="plan_hours_per_day").set_value(hours_per_day)


def plan_with_own_estimate(app, estimate=4, **answers):
    fill_in_plan(app, **answers)
    app.number_input(key="plan_estimate").set_value(estimate)
    return press_main_button(app)


def upload(app, content):
    """Choose "From a PDF" and upload a file."""
    app.segmented_control(key="plan_choice").select("From a PDF").run()
    return app.file_uploader(key="plan_file").upload("assignment.pdf", content).run()


def press_main_button(app):
    return app.button[-1].click().run()  # the first button changes the language


def all_text(app):
    return " ".join(part.value for part in [*app.title, *app.markdown, *app.error])


# ---------- Planning with your own estimate ----------

def test_planning_a_task_shows_a_start_date_and_a_code(tabs):
    app = plan_with_own_estimate(open_app())
    plan = tabs["plans"].records[0]
    assert app.title[0].value.startswith("Start by")
    assert app.code[0].value == plan["plan_code"]
    assert (plan["type_id"], plan["subject_id"], plan["estimated_hours"]) == ("T2", "S3", 4)
    assert "There are no reports about tasks like this yet" in all_text(app)


def test_a_late_start_shows_the_hours_per_day(tabs):
    app = plan_with_own_estimate(open_app(), days_until_deadline=2, estimate=6)
    assert app.title[0].value == "Start :primary[today]"
    assert "3 hours a day" in all_text(app)


def test_a_task_that_does_not_fit(tabs):
    app = plan_with_own_estimate(open_app(), days_until_deadline=2, estimate=30)
    assert app.title[0].value == "This does not fit"
    assert "15 hours a day" in all_text(app)


def test_a_past_deadline_gets_a_message_and_is_not_saved(tabs):
    app = plan_with_own_estimate(open_app(), days_until_deadline=-1)
    assert "already passed" in all_text(app)
    assert app.number_input(key="plan_estimate").value == 4
    assert tabs["plans"].rows == []


def test_if_saving_fails_the_answers_stay_on_the_screen(tabs):
    app = open_app()
    tabs["plans"] = BrokenTab()
    app = plan_with_own_estimate(app)
    assert "try again" in all_text(app)
    assert app.number_input(key="plan_estimate").value == 4


# ---------- Planning from a PDF ----------

def test_a_plan_from_a_pdf_without_the_ai(tabs):
    app = upload(open_app(), SAMPLE_PDF.read_bytes())
    assert app.number_input(key="plan_questions").value == 7
    fill_in_plan(app)
    app = press_main_button(app)
    assert "We counted 7 questions on 1 page" in all_text(app)
    plan = tabs["plans"].records[0]
    assert plan["estimate_from"] == "pdf"
    assert plan["question_count"] == 7
    assert plan["estimated_hours"] == plan["counted_hours"]
    assert plan["ai_hours"] == ""


def plan_with_the_ai(monkeypatch, answer, **link):
    """Make a plan from the sample PDF. The pretend AI gives this answer."""
    monkeypatch.setattr(model, "ai_is_ready", lambda: True)
    monkeypatch.setattr(model, "ai_estimate", lambda *question: answer)
    app = upload(open_app(**link), SAMPLE_PDF.read_bytes())
    fill_in_plan(app)
    return press_main_button(app)


def test_a_plan_from_a_pdf_with_the_ai(tabs, monkeypatch):
    app = plan_with_the_ai(monkeypatch, (9, None))
    assert "The AI expects about 9 hours" in all_text(app)
    assert tabs["plans"].records[0]["ai_hours"] == 9


@pytest.mark.parametrize("link, shows_reason", [({}, False), ({"test": "1"}, True)])
def test_only_test_mode_shows_why_the_ai_did_not_answer(tabs, monkeypatch, link, shows_reason):
    app = plan_with_the_ai(monkeypatch, (None, "No quota left"), **link)
    assert "The AI did not answer" in all_text(app)
    assert ("No quota left" in [code.value for code in app.code]) == shows_reason
    assert tabs["plans"].records[0]["ai_hours"] == ""


def test_a_file_that_is_not_a_pdf_gets_a_message(tabs):
    app = upload(open_app(), b"this is not a PDF")
    assert "We can't open this file" in all_text(app)


# ---------- Test mode and the two languages ----------

@pytest.mark.parametrize("link, source", [({}, "web"), ({"test": "1"}, "test")])
def test_rows_are_marked_with_their_source(tabs, link, source):
    plan_with_own_estimate(open_app(**link))
    assert tabs["plans"].records[0]["source"] == source


@pytest.mark.parametrize("link, ending", [
    ({}, ""), ({"test": "1"}, "test=1"), ({"test": "1", "lang": "he"}, "test=1&lang=he"),
])
def test_the_links_between_the_screens_keep_test_mode_and_the_language(tabs, link, ending):
    links = open_app(**link).get("page_link")
    assert [link.proto.query_string for link in links] == [ending] * 4


def test_the_button_changes_the_language(tabs):
    app = open_app()
    app.button[0].click().run()
    assert app.title[0].value == "מתי חייבים להתחיל?"
    app.button[0].click().run()
    assert app.title[0].value == "When do you have to start?"


@pytest.mark.parametrize("screen", ["plan", "report", "my_calendar", "insights"])
def test_the_hebrew_screens_have_no_english_left(tabs, screen):
    app = open_app(screen, lang="he")
    texts = all_text(app) + " ".join(
        part.label for part in [*app.button, *app.pills, *app.number_input, *app.date_input,
                                *app.text_input, *app.segmented_control, *app.page_link])
    english_words = set(re.findall("[A-Za-z]{2,}", texts))
    assert english_words <= {"StartBy", "English", "primary"}  # primary is only a colour


# ---------- Reporting ----------

def test_reporting_with_a_plan_code(tabs):
    plan_with_own_estimate(open_app())
    code = tabs["plans"].records[0]["plan_code"]
    app = open_app("report")
    app.text_input(key="report_code").input(code.lower())
    app.number_input(key="report_actual").set_value(6)
    app.pills(key="report_on_time").select(True)
    app = press_main_button(app)
    assert app.title[0].value == "Saved, thank you"
    assert [metric.value for metric in app.metric] == ["4 h", "6 h"]
    assert tabs["reports"].records[0]["plan_code"] == code


def test_reporting_a_past_task_saves_a_plan_and_a_report(tabs):
    app = open_app("report")
    app.segmented_control(key="report_choice").select("I already finished a task").run()
    app.pills(key="report_type").select("T4")
    app.pills(key="report_subject").select("S2")
    app.number_input(key="report_estimate").set_value(2)
    app.number_input(key="report_actual").set_value(3)
    app.pills(key="report_on_time").select(False)
    app = press_main_button(app)
    assert app.title[0].value == "Saved, thank you"
    plan = tabs["plans"].records[0]
    assert plan["is_retro"]
    assert (plan["type_id"], plan["subject_id"]) == ("T4", "S2")
    assert tabs["reports"].records[0]["plan_code"] == plan["plan_code"]


# ---------- The calendar ----------

def test_a_planned_task_is_in_the_calendar(tabs):
    app = plan_with_own_estimate(open_app())
    app.switch_page("views/my_calendar.py").run()
    assert tabs["plans"].records[0]["plan_code"] in all_text(app)


def test_two_tasks_share_one_calendar_and_its_link_opens_it(tabs):
    app = plan_with_own_estimate(open_app())
    app = press_main_button(app)  # plan another task
    plan_with_own_estimate(app)
    first, second = [plan["plan_code"] for plan in tabs["plans"].records]
    text = all_text(open_app("my_calendar", code=first))
    assert first in text and second in text


def test_an_unknown_code_gets_a_message(tabs):
    app = open_app("my_calendar")
    app.text_input(key="calendar_plan_code").input("ZZZZZ")
    assert "We can't find this plan code" in all_text(press_main_button(app))


# ---------- Insights ----------

def save_reports(count):
    """Save finished tasks of 2 hours that really took 4 hours."""
    plan = {"type_id": "T1", "subject_id": "S1", "estimate_from": "own", "estimated_hours": 2,
            "is_retro": True, "source": "web"}
    for _ in range(count):
        model.save_past_task(plan, {"actual_hours": 4, "on_time": True, "source": "web"})


def test_four_reports_are_not_enough_for_a_chart(tabs):
    save_reports(4)
    assert "We have 4 reports so far" in all_text(open_app("insights"))


def test_five_reports_show_the_averages(tabs):
    save_reports(5)
    app = open_app("insights")
    assert app.metric[0].value == "5"
    assert app.table[0].value.to_dict("records") == [
        {"By task type": "Programming assignment", "Estimated": 2.0, "Actual": 4.0}]
    app.segmented_control[0].select("By subject").run()
    assert app.table[0].value.to_dict("records") == [
        {"By subject": "Math", "Estimated": 2.0, "Actual": 4.0}]


# ---------- Updating the app ----------

@pytest.mark.parametrize("loaded_at, loads_again", [(config.LOADED_AT, False), (0, True)])
def test_the_app_loads_our_files_again_after_an_update(monkeypatch, loaded_at, loads_again):
    for name in ["config", "controller", "model", "views", "views.common", "views.hebrew"]:
        if name in sys.modules:
            monkeypatch.setitem(sys.modules, name, sys.modules[name])  # put it back afterwards
    monkeypatch.setattr(config, "LOADED_AT", loaded_at)
    AppTest.from_file("../app.py", default_timeout=10).run()
    assert (sys.modules["model"] is not model) == loads_again
