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
from pretend_ai import make_question
from pretend_sheet import BrokenTab

SAMPLE_PDF = Path(__file__).parent.parent / "docs" / "sample_assignment_en.pdf"


# ---------- Helpers that open screens and fill in forms ----------

def open_app(screen="plan", **link):
    """Open a screen. The link holds what comes after the ? in the address, such as test="1"."""
    app = AppTest.from_file("../app.py", default_timeout=10)
    for name, value in link.items():
        app.query_params[name] = value
    return app.run().switch_page(f"views/{screen}.py").run()


def plan_a_task(app, days_until_deadline=30, hours_per_day=1.5, text="1. Find the price."):
    """Fill in the Plan screen and press the button. The pretend AI expects 4 hours."""
    today = model.current_time().date()
    app.selectbox(key="plan_course").select("E52")
    app.pills(key="plan_type").select("T2")
    app.text_area(key="plan_text").input(text)
    app.date_input(key="plan_deadline").set_value(today + timedelta(days=days_until_deadline))
    app.number_input(key="plan_hours_per_day").set_value(hours_per_day)
    return press_main_button(app)


def press_main_button(app):
    return app.button[-1].click().run()  # the first button changes the language


def all_text(app):
    return " ".join(part.value for part in [*app.title, *app.markdown, *app.error])


def let_the_ai_fail(monkeypatch):
    def read_assignment(**assignment):
        raise model.AIError(model.NO_ANSWER, "This model is busy.")
    monkeypatch.setattr(model, "read_assignment", read_assignment)


# ---------- Planning a task ----------

def test_planning_a_task_shows_a_start_date_and_a_code(tabs):
    app = plan_a_task(open_app())
    plan = tabs["plans"].records[0]
    assert app.title[0].value.startswith("Start by")
    assert app.code[0].value == plan["plan_code"]
    assert [metric.value for metric in app.metric] == ["4 h", "4 h"]
    assert (plan["type_id"], plan["course_id"], plan["estimated_hours"]) == ("T2", "E52", 4)
    assert "There are no reports about tasks like this yet" in all_text(app)


def test_the_answer_shows_the_time_of_every_question(tabs, monkeypatch):
    question = make_question(name="<2>", work="Show that a < b", level="medium",
                             steps=[{"step": "Show that c > a", "minutes": 10}], trial_and_error=20,
                             words_to_read=900, words_to_write=110)
    monkeypatch.setattr(model, "read_assignment", lambda **assignment: [question])
    app = plan_a_task(open_app())
    html = " ".join(part.proto.body for part in app.get("html"))
    assert "<i>55 min</i>" in html  # 10 + 20, and 5 to read and 20 to write
    assert "<span>Reading</span><i>5 min</i>" in html
    assert "<span>Trial and error</span><i>20 min</i>" in html
    assert "<i>medium</i>" in html
    # The text of the AI can't change our page, because < becomes &lt;
    assert "&lt;2&gt;" in html and "that a &lt; b" in html and "that c &gt; a" in html


def test_a_pdf_works_too(tabs, monkeypatch):
    received = {}

    def read_assignment(**assignment):
        received.update(assignment)
        return [make_question(60)]

    monkeypatch.setattr(model, "read_assignment", read_assignment)
    app = open_app()
    app.file_uploader(key="plan_file").upload("assignment.pdf", SAMPLE_PDF.read_bytes())
    plan_a_task(app, text="")
    assert received["pdf"] == SAMPLE_PDF.read_bytes()
    assert "Calculus I" in received["about"]
    assert tabs["plans"].records[0]["estimated_hours"] == 1


def test_a_degree_makes_the_list_of_courses_shorter(tabs):
    app = open_app()
    all_courses = len(app.selectbox(key="plan_course").options)
    app.selectbox(key="degree").select_index(0).run()
    assert 5 < len(app.selectbox(key="plan_course").options) < all_courses / 5


def test_a_late_start_shows_the_hours_per_day(tabs):
    app = plan_a_task(open_app(), days_until_deadline=2)
    assert app.title[0].value == "Start today"
    assert "2 hours a day" in all_text(app)


def test_a_task_that_does_not_fit(tabs, monkeypatch):
    questions = [make_question(30 * 60)]
    monkeypatch.setattr(model, "read_assignment", lambda **assignment: questions)
    app = plan_a_task(open_app(), days_until_deadline=2)
    assert app.title[0].value == "This does not fit"
    assert "15 hours a day" in all_text(app)


@pytest.mark.parametrize("answers, message", [
    ({"days_until_deadline": -1}, "already passed"),
    ({"text": "  "}, "Upload the assignment, or paste its text"),
])
def test_a_wrong_answer_gets_a_message_and_is_not_saved(tabs, answers, message):
    app = plan_a_task(open_app(), **answers)
    assert message in all_text(app)
    assert app.number_input(key="plan_hours_per_day").value == 1.5
    assert tabs["plans"].rows == []


def test_if_saving_fails_the_answers_stay_on_the_screen(tabs, monkeypatch):
    monkeypatch.setattr(tabs["plans"], "append_row", BrokenTab().append_row)
    app = plan_a_task(open_app())
    assert "try again" in all_text(app)
    assert app.text_area(key="plan_text").value == "1. Find the price."


@pytest.mark.parametrize("link, reasons", [({}, []), ({"test": "1"}, ["This model is busy."])])
def test_if_the_ai_fails_the_answers_stay_on_the_screen(tabs, monkeypatch, link, reasons):
    let_the_ai_fail(monkeypatch)
    app = plan_a_task(open_app(**link))
    assert "The AI can't read the assignment right now" in all_text(app)
    assert app.text_area(key="plan_text").value == "1. Find the price."
    assert [code.value for code in app.code] == reasons  # only test mode shows the reason
    assert tabs["plans"].rows == []


# ---------- Test mode and the two languages ----------

@pytest.mark.parametrize("link, source", [({}, "web"), ({"test": "1"}, "test")])
def test_rows_are_marked_with_their_source(tabs, link, source):
    plan_a_task(open_app(**link))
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


def english_words(app):
    """The English words on a Hebrew screen that should have a Hebrew version."""
    fields = [*app.button, *app.pills, *app.number_input, *app.date_input, *app.text_input,
              *app.text_area, *app.selectbox, *app.file_uploader, *app.page_link, *app.metric]
    texts = [all_text(app), *[part.value for part in app.subheader], *[f.label for f in fields]]
    return set(re.findall("[A-Za-z]{2,}", " ".join(texts))) - {"StartBy", "English", "PDF"}


@pytest.mark.parametrize("screen", ["plan", "report", "my_calendar", "insights"])
def test_the_hebrew_screens_have_no_english_left(tabs, screen):
    assert not english_words(open_app(screen, lang="he"))


def test_the_hebrew_answer_has_no_english_left(tabs):
    assert not english_words(plan_a_task(open_app(lang="he")))


# ---------- Reporting ----------

def test_reporting_with_a_plan_code(tabs):
    plan_a_task(open_app())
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
    app.pills(key="report_choice").select("I already finished a task").run()
    app.selectbox(key="report_course").select(config.OTHER_COURSE)
    app.pills(key="report_type").select("T4")
    app.text_area(key="report_text").input("Present a company to the class.")
    app.number_input(key="report_own_hours").set_value(2)
    app.number_input(key="report_actual").set_value(6)
    app.pills(key="report_on_time").select(False)
    app = press_main_button(app)
    assert app.title[0].value == "Saved, thank you"
    assert [metric.value for metric in app.metric] == ["2 h", "4 h", "6 h"]
    assert "about 1.5 times the estimate" in all_text(app)
    plan = tabs["plans"].records[0]
    assert plan["is_retro"]
    assert (plan["type_id"], plan["course_id"]) == ("T4", "OTHER")
    assert (plan["own_hours"], plan["estimated_hours"], plan["expected_hours"]) == (2, 4, 4)
    assert tabs["reports"].records[0]["plan_code"] == plan["plan_code"]


# ---------- The calendar ----------

def test_a_planned_task_is_in_the_calendar(tabs):
    app = plan_a_task(open_app())
    app.switch_page("views/my_calendar.py").run()
    assert tabs["plans"].records[0]["plan_code"] in all_text(app)


@pytest.mark.parametrize("screen", ["plan", "my_calendar"])
def test_a_task_can_go_to_google_calendar(tabs, screen):
    app = plan_a_task(open_app())
    app.switch_page(f"views/{screen}.py").run()
    link = app.get("link_button")[0].proto.url
    assert link.startswith("https://calendar.google.com/calendar/render?action=TEMPLATE")
    assert "Calculus+I" in link
    assert tabs["plans"].records[0]["plan_code"] in link


def test_two_tasks_share_one_calendar_and_its_link_opens_it(tabs):
    app = plan_a_task(open_app())
    app = press_main_button(app)  # plan another task
    plan_a_task(app)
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
    plan = {"type_id": "T1", "course_id": "E52", "estimated_hours": 2, "is_retro": True,
            "source": "web"}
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
        {"By task type": "💻 Programming assignment", "Estimated": 2.0, "Actual": 4.0}]
    app.segmented_control[0].select("By course").run()
    assert app.table[0].value.to_dict("records") == [
        {"By course": "Calculus I", "Estimated": 2.0, "Actual": 4.0}]


# ---------- Updating the app ----------

@pytest.mark.parametrize("loaded_at, loads_again", [(config.LOADED_AT, False), (0, True)])
def test_the_app_loads_our_files_again_after_an_update(monkeypatch, loaded_at, loads_again):
    for name in ["config", "controller", "model", "views", "views.common", "views.hebrew"]:
        if name in sys.modules:
            monkeypatch.setitem(sys.modules, name, sys.modules[name])  # put it back afterwards
    monkeypatch.setattr(config, "LOADED_AT", loaded_at)
    AppTest.from_file("../app.py", default_timeout=10).run()
    assert (sys.modules["model"] is not model) == loads_again
