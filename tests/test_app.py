"""Tests that use the screens the way a person does. All the numbers are invented.

They use a pretend sheet and a pretend AI, so they never touch the real ones.
"""

import json
import re
import sys
from datetime import date, datetime, time, timedelta
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
import streamlit as st
from PIL import Image
from streamlit.runtime.uploaded_file_manager import DeletedFile
from streamlit.testing.v1 import AppTest

import config
import google_account
import model
from pretend_ai import QUESTIONS, make_details, make_question
from pretend_google import PretendGoogle, make_event
from pretend_sheet import BrokenTab
from views import change, common, memory, sign_in, times

SAMPLE_PDF = Path(__file__).parent.parent / "docs" / "sample_assignment_en.pdf"


# ---------- Helpers that open screens and fill in forms ----------

def set_clock(monkeypatch, day, hour=7):
    """From now on, it is this hour of a day in January 2027."""
    now = datetime(2027, 1, day, hour, tzinfo=ZoneInfo("Asia/Jerusalem"))
    monkeypatch.setattr(model, "current_time", lambda: now)


@pytest.fixture(autouse=True)
def january_4(monkeypatch):
    """Every test starts in the morning of Monday, January 4."""
    set_clock(monkeypatch, day=4)


@pytest.fixture(autouse=True)
def browser(monkeypatch):
    """A pretend browser: a dictionary with what it keeps. Like a real one, it tells us about it at
    the start of a visit and when another tab changed something, and we hear it in the next run."""
    kept = {}

    def part_of_the_page(key, data, **options):
        tab = st.session_state
        if "news" in data:
            kept.update(data["news"])
            tab.known = json.dumps(kept)
            return None
        answer = tab.get("answer")
        if tab.get("known") != json.dumps(kept):
            tab.known = json.dumps(kept)
            tab.answer = {"visit": data["visit"], "memory": json.loads(tab.known)}
        return SimpleNamespace(answer=answer)

    monkeypatch.setattr(memory, "browser", part_of_the_page)
    return kept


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


def picture():
    """The content of a small picture."""
    file = BytesIO()
    Image.new("RGB", (30, 40)).save(file, "JPEG")
    return file.getvalue()


def captions(app):
    """All the small grey texts on the screen."""
    return " ".join(caption.value for caption in app.caption)


def press(app, label):
    """Press the button with this text on it."""
    return next(button for button in app.button if button.label == label).click().run()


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
                             steps=[{"step": "Show that c > a", "minutes": 35}], trial_and_error=20)
    monkeypatch.setattr(model, "read_assignment", lambda **assignment: [question])
    app = plan_a_task(open_app())
    html = " ".join(part.proto.body for part in app.get("html"))
    assert "<i>55 min</i>" in html
    assert "<span>Show that c &gt; a</span><i>35 min</i>" in html
    assert "<span>Trial and error</span><i>20 min</i>" in html
    assert "<i>medium</i>" in html
    # The text of the AI can't change our page, because < becomes &lt;
    assert "&lt;2&gt;" in html and "Show that a &lt; b" in html


def test_a_pdf_and_pictures_work_too(tabs, monkeypatch):
    received = {}

    def read_assignment(**assignment):
        received.update(assignment)
        return [make_question(60)]

    monkeypatch.setattr(model, "read_assignment", read_assignment)
    app = open_app()
    app.file_uploader(key="plan_files").set_value([
        ("page 1.jpg", picture(), "image/jpeg"),
        ("page 2.pdf", SAMPLE_PDF.read_bytes(), "application/pdf")])
    plan_a_task(app, text="")
    assert [file.name for file in received["files"]] == ["page 1.jpg", "page 2.pdf"]
    assert "Calculus I" in received["about"]
    assert tabs["plans"].records[0]["estimated_hours"] == 1


def test_the_deadline_in_the_assignment_is_filled_in(tabs, monkeypatch):
    deadline = model.current_time().date() + timedelta(days=9)
    asked = []

    def find_details(**assignment):
        asked.append(assignment)
        return make_details(deadline)

    monkeypatch.setattr(model, "find_details", find_details)
    app = open_app()
    app.file_uploader(key="plan_files").upload("page 1.jpg", picture()).run()
    assert app.date_input(key="plan_deadline").value == deadline
    assert "We found this date in the assignment" in captions(app)

    # The user corrects it. We don't ask again, and we don't change it back.
    app.date_input(key="plan_deadline").set_value(deadline + timedelta(days=1)).run()
    assert app.date_input(key="plan_deadline").value == deadline + timedelta(days=1)
    assert "We found this date in the assignment" not in captions(app)
    assert len(asked) == 1


def give_pages(app, count):
    """Upload the first pages of an assignment as pictures. The ones from before stay."""
    return app.file_uploader(key="plan_files").set_value([
        (f"page {number}.jpg", picture(), "image/jpeg") for number in range(count)]).run()


def test_the_next_page_does_not_change_the_day_of_the_user(tabs, monkeypatch):
    monkeypatch.setattr(model, "find_details", lambda **assignment: make_details(date(2027, 1, 13)))
    app = give_pages(open_app(), 1)
    app.date_input(key="plan_deadline").set_value(date(2027, 1, 20)).run()
    give_pages(app, 2)
    assert app.date_input(key="plan_deadline").value == date(2027, 1, 20)


def test_a_deadline_from_the_first_page_stays_if_the_ai_fails_at_the_second(tabs, monkeypatch):
    def find_details(files, **assignment):
        if len(files) == 2:
            raise model.AIError(model.NO_ANSWER, "This model is busy.")
        return make_details(date(2027, 1, 13))

    monkeypatch.setattr(model, "find_details", find_details)
    app = give_pages(give_pages(open_app(), 1), 2)
    assert app.date_input(key="plan_deadline").value == date(2027, 1, 13)


def test_a_strange_deadline_far_away_is_not_filled_in(tabs, monkeypatch):
    monkeypatch.setattr(model, "find_details", lambda **assignment: make_details(date(2029, 1, 13)))
    app = open_app()
    app.text_area(key="plan_text").input("1. Find the price.").run()
    assert app.date_input(key="plan_deadline").value is None
    assert not app.exception and "that day is over" not in captions(app)


def test_without_a_deadline_in_the_assignment_the_user_chooses_it(tabs, monkeypatch):
    def find_details(**assignment):
        raise model.AIError(model.NO_ANSWER, "This model is busy.")

    monkeypatch.setattr(model, "find_details", find_details)
    app = open_app()
    app.text_area(key="plan_text").input("1. Find the price.").run()
    assert app.date_input(key="plan_deadline").value is None
    assert not app.error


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


def test_a_deadline_in_the_past_can_not_be_chosen(tabs, monkeypatch):
    monkeypatch.setattr(model, "find_details", lambda **assignment: make_details(date(2026, 12, 9)))
    app = open_app()
    app.text_area(key="plan_text").input("1. Find the price.").run()
    deadline = app.date_input(key="plan_deadline")
    assert (deadline.min, deadline.value) == (date(2027, 1, 4), None)
    assert "The assignment says 09/12/2026, but that day is over" in captions(app)
    deadline.set_value(date(2027, 1, 4)).run()
    assert "that day is over" not in captions(app)

    app = press(plan_a_task(app), "Plan another task")  # the next form is empty
    assert "that day is over" not in captions(app)


# ---------- Homework from Moodle ----------

HOMEWORK = {"homework": "https://moodle.example/mod/assign/view.php?id=3", "title": "Problem set 1",
            "course": "Calculus 1 (Group 2)", "deadline": "2027-01-20T14:00"}  # as in our extension


def see(monkeypatch, *details):
    """From now on, the AI sees this in an assignment: its deadline, its course and its kind."""
    asked = []

    def find_details(**assignment):
        asked.append(assignment)
        return make_details(*details)

    monkeypatch.setattr(model, "find_details", find_details)
    return asked


def test_our_chrome_extension_fills_in_the_deadline_from_moodle(tabs, monkeypatch):
    see(monkeypatch, date(2027, 1, 13))
    app = open_app(**HOMEWORK)
    assert app.date_input(key="plan_deadline").value == date(2027, 1, 20)
    assert "This date comes from Moodle" in captions(app)
    assert not app.query_params  # so the next task does not get it too

    # The file can name another day, such as the one of last year. We trust Moodle
    give_pages(app, 1)
    assert app.date_input(key="plan_deadline").value == date(2027, 1, 20)

    # The user can change it, and the next form is empty
    app.date_input(key="plan_deadline").set_value(date(2027, 1, 18)).run()
    assert app.date_input(key="plan_deadline").value == date(2027, 1, 18)
    assert "Moodle" not in captions(app)
    app = press(plan_a_task(app, days_until_deadline=14), "Plan another task")
    assert tabs["plans"].records[0]["due_time"] == ""  # the hour in Moodle was for another day
    assert app.date_input(key="plan_deadline").value is None
    app.date_input(key="plan_deadline").set_value(date(2027, 1, 20)).run()
    assert "Moodle" not in captions(app)


def test_the_words_of_the_teacher_count_too(tabs, monkeypatch):
    asked = see(monkeypatch, None, "E52", "T2")
    app = open_app(**HOMEWORK, text="Solve only questions 1 to 3.")
    assert app.text_area(key="plan_text").value == "Solve only questions 1 to 3."
    assert not asked  # we wait for the files, so we ask the AI only once
    give_pages(app, 2)
    assert [(len(one["files"]), one["text"]) for one in asked] == [(2, "Solve only questions 1 to 3.")]


def test_we_say_what_we_chose_only_if_we_chose_it(tabs, monkeypatch):
    see(monkeypatch, None, "E52", "T2")
    assert "We chose the course and the kind" in captions(give_pages(open_app(), 1))
    see(monkeypatch, None, "", "T2")  # the AI does not find the course in our list
    assert "We chose" not in captions(give_pages(open_app(), 1))


def test_the_homework_from_moodle_waits_for_the_memory_of_the_browser(tabs, monkeypatch):
    monkeypatch.setattr(memory, "browser", lambda **options: SimpleNamespace(answer=None))
    app = open_app(**HOMEWORK)
    assert app.date_input(key="plan_deadline").value is None
    assert "deadline" in app.query_params  # so it is still there later


def test_a_deadline_from_moodle_that_is_over(tabs):
    app = open_app(**{**HOMEWORK, "deadline": "2026-12-20T23:59"})
    assert app.date_input(key="plan_deadline").value is None
    assert "Moodle says 20/12/2026, but that day is over" in captions(app)


@pytest.mark.parametrize("now, due_time", [(7, "14:00"), (15, "")])
def test_the_hour_of_the_deadline_counts_if_it_is_still_to_come(tabs, monkeypatch, browser, now,
                                                                due_time):
    set_clock(monkeypatch, day=4, hour=now)
    browser["hours_per_day"] = 2
    see(monkeypatch, None, "E52", "T2")
    app = give_pages(open_app(**{**HOMEWORK, "deadline": "2027-01-04T14:00"}), 1)
    assert tabs["plans"].records[0]["due_time"] == due_time
    assert all_times(app)[-1] == "Deadline: Monday, January 4" + (", 14:00" if due_time else "")
    assert open_app("my_calendar") and not app.exception


@pytest.mark.parametrize("deadline", ["soon", "", "2027-02-30T14:00", "2027-01-20T14:00Z"])
def test_without_a_deadline_in_moodle_we_look_for_it_in_the_assignment(tabs, monkeypatch, deadline):
    see(monkeypatch, date(2027, 1, 13))
    app = open_app(**{**HOMEWORK, "deadline": deadline})
    assert app.date_input(key="plan_deadline").value is None
    assert not app.exception and "Moodle" not in captions(app)
    give_pages(app, 1)
    assert app.date_input(key="plan_deadline").value == date(2027, 1, 13)


def test_the_course_and_the_kind_are_filled_in(tabs, monkeypatch, browser):
    browser["hours_per_day"] = 2
    asked = see(monkeypatch, date(2027, 1, 20), "E52", "T2")
    app = give_pages(open_app(), 1)
    assert (app.selectbox(key="plan_course").value, app.pills(key="plan_type").value) == ("E52", "T2")
    assert "We chose the course and the kind of task for you" in captions(app)
    assert "Calculus I" in asked[0]["courses"].values() and "T5" in asked[0]["types"]
    assert asked[0]["in_moodle"] == ""

    # The user corrects one of them, and the next page does not change it back
    app.pills(key="plan_type").select("T3").run()
    assert "We chose the course" not in captions(app)
    give_pages(app, 2)
    assert (app.selectbox(key="plan_course").value, app.pills(key="plan_type").value) == ("E52", "T3")
    assert not tabs["plans"].records  # only a homework from Moodle starts by itself


def test_a_course_from_another_degree_is_filled_in_too(tabs, monkeypatch):
    see(monkeypatch, None, "E52", "T2")
    app = open_app()
    app.selectbox(key="degree").select("Business Administration (BA)").run()
    assert give_pages(app, 1).selectbox(key="plan_course").value == "E52"


def test_a_course_that_the_user_takes_now_is_chosen_with_its_button(tabs, monkeypatch, browser):
    browser["courses"] = ["E2221", "E52"]
    see(monkeypatch, None, "E52", "T2")
    app = give_pages(open_app(), 1)
    assert app.pills(key="plan_my_course").value == "E52"
    see(monkeypatch, None, "E5706", "T2")  # the next page says that it is another course
    give_pages(app, 2)
    assert app.pills(key="plan_my_course").value == common.SEARCH
    assert app.selectbox(key="plan_course").value == "E5706"


def test_an_answer_that_is_not_in_our_lists_does_not_count(tabs, monkeypatch):
    see(monkeypatch, None, "E0", "T9")
    app = give_pages(open_app(), 1)
    assert app.selectbox(key="plan_course").value is app.pills(key="plan_type").value is None
    assert not app.exception and "We chose" not in captions(app)


def test_a_homework_from_moodle_needs_only_the_free_hours(tabs, monkeypatch, browser):
    asked = see(monkeypatch, None, "E52", "T2")
    app = give_pages(open_app(**HOMEWORK), 1)
    assert "its course is Calculus 1 (Group 2), and its title is Problem set 1" in asked[0]["in_moodle"]
    assert "Enter a number of hours" in all_text(app)  # the only thing that is missing
    app.number_input(key="plan_hours_per_day").set_value(1.5)
    press_main_button(app)
    assert app.title[0].value == "Start by Sunday, January 17"

    # The next one starts by itself, because now we know the hours and the course
    see(monkeypatch, None, "", "T3")
    app = give_pages(open_app(**{**HOMEWORK, "homework": "https://moodle.example/4"}), 1)
    assert app.title[0].value == "Start by Sunday, January 17"
    plans = tabs["plans"].records
    assert [(plan["course_id"], plan["type_id"], plan["hours_per_day"]) for plan in plans] == [
        ("E52", "T2", 1.5), ("E52", "T3", 1.5)]


def test_a_course_that_we_know_only_in_the_other_language_does_not_count(tabs, monkeypatch, browser):
    browser.update(hours_per_day=2, moodle_courses={HOMEWORK["course"]: "H1"})
    see(monkeypatch, None, "E52", "T2")
    give_pages(open_app(**HOMEWORK), 1)
    assert tabs["plans"].records[0]["course_id"] == "E52"


def test_the_next_task_gets_the_same_free_hours(tabs):
    app = press(plan_a_task(open_app(), hours_per_day=2.5), "Plan another task")
    assert app.number_input(key="plan_hours_per_day").value == 2.5


def test_the_free_hours_from_a_calendar_are_only_for_this_task(tabs, browser, own_calendar):
    plan_a_task(connect_calendar(open_app()))
    assert "hours_per_day" not in browser


def test_a_course_in_moodle_that_is_not_in_our_list_is_another_course(tabs, monkeypatch, browser):
    browser["hours_per_day"] = 2
    see(monkeypatch, None, "", "T2")
    give_pages(open_app(**HOMEWORK), 1)
    assert tabs["plans"].records[0]["course_id"] == config.OTHER_COURSE


def test_a_corrected_course_counts_for_the_next_homework_there_too(tabs, monkeypatch, browser):
    browser["hours_per_day"] = 2
    see(monkeypatch, None, "E5706", "T2")
    app = give_pages(open_app(**HOMEWORK), 1)
    save_course(app, tabs, "T2", "E52")
    give_pages(open_app(**HOMEWORK), 1)
    assert [plan["course_id"] for plan in tabs["plans"].records] == ["E5706", "E52"]


def test_a_homework_without_its_course_teaches_us_nothing(tabs, monkeypatch, browser):
    """If Moodle does not name the course, the next homework like this can be in another one."""
    browser["hours_per_day"] = 2
    see(monkeypatch, None, "E5706", "T2")
    give_pages(open_app(**{**HOMEWORK, "course": ""}), 1)
    assert len(tabs["plans"].records) == 1
    see(monkeypatch, None, "E52", "T2")
    give_pages(open_app(**{**HOMEWORK, "course": ""}), 1)
    assert tabs["plans"].records[1]["course_id"] == "E52"


def test_the_browser_keeps_what_our_chrome_extension_needs(tabs, monkeypatch, browser):
    browser["hours_per_day"] = 2
    see(monkeypatch, None, "E52", "T2")
    app = give_pages(open_app(**HOMEWORK), 1)
    task = browser["tasks"][plan_code_of(tabs)]
    assert task == {
        "homework": HOMEWORK["homework"], "title": "Problem set 1", "course": "Calculus 1 (Group 2)",
        "name": "🧮 Problem set, Calculus I", "deadline": "Wednesday, January 20, 14:00",
        "due": "2027-01-20T14:00:00+02:00"}
    save_deadline(app, tabs, date(2027, 1, 18))
    assert browser["tasks"][plan_code_of(tabs)] == {
        **task, "deadline": "Monday, January 18", "due": "2027-01-19T00:00:00+02:00"}
    save_deadline(open_app("my_calendar"), tabs, date(2027, 1, 20), time(14))  # the next visit
    assert browser["tasks"][plan_code_of(tabs)] == task

    # A task that is not from Moodle has no homework there
    plan_a_task(press(app, "Plan another task"))
    assert set(browser["tasks"][tabs["plans"].records[1]["plan_code"]]) == {"name", "deadline", "due"}


@pytest.mark.parametrize("screen", ["my_calendar", "report"])
def test_there_are_no_reminders_of_a_task_that_is_finished_on_another_phone(tabs, browser, screen):
    plan_a_task(open_app())
    assert list(browser["tasks"]) == [plan_code_of(tabs)]
    model.save_report({"plan_code": plan_code_of(tabs), "actual_hours": 3, "on_time": True,
                       "source": "web"})
    open_app(screen)
    assert browser["tasks"] == {}


def test_if_the_ai_does_not_know_what_it_is_nothing_starts(tabs, monkeypatch, browser):
    def find_details(**assignment):
        raise model.AIError(model.NO_ANSWER, "This model is busy.")

    browser["hours_per_day"] = 2
    monkeypatch.setattr(model, "find_details", find_details)
    app = give_pages(open_app(**HOMEWORK), 1)
    assert "Choose a course" in all_text(app) and "Choose a task type" in all_text(app)
    assert not tabs["plans"].records


@pytest.mark.parametrize("answers, message", [
    ({"days_until_deadline": -1}, "Choose a deadline"),
    ({"text": "  "}, "Take a picture of the assignment, upload it, or paste its text"),
])
def test_a_wrong_answer_gets_a_message_and_is_not_saved(tabs, answers, message):
    app = plan_a_task(open_app(), **answers)
    assert message in all_text(app)
    assert app.number_input(key="plan_hours_per_day").value == 1.5
    assert tabs["plans"].rows == []


def test_after_a_press_the_first_problem_comes_into_sight(tabs):
    def scripts(app):
        return [part.proto.body for part in app.get("html") if "scrollIntoView" in part.proto.body]

    app = open_app()
    assert not scripts(app)
    press_main_button(app)
    assert len(scripts(app)) == 1 and "st-key-problem" in scripts(app)[0]
    app.run()
    assert not scripts(app)  # so the page does not move while the user fills in the rest


def red_texts(app):
    """The messages about what is missing or wrong."""
    return [text.value for text in app.markdown if text.value.startswith(":red")]


def test_a_message_goes_when_its_field_is_filled_in(tabs, monkeypatch):
    app = press_main_button(open_app())
    assert len(red_texts(app)) == 5
    app.pills(key="plan_type").select("T2")
    app.number_input(key="plan_hours_per_day").set_value(99).run()  # a day is not that long
    assert len(red_texts(app)) == 4
    assert ":green[✓]" in all_text(app)  # it takes the place, so the button does not move
    app.number_input(key="plan_hours_per_day").set_value(2).run()
    assert len(red_texts(app)) == 3

    see(monkeypatch, date(2027, 1, 20), "E52", "T2")  # what we fill in counts too
    assert red_texts(give_pages(app, 1)) == []


@pytest.mark.parametrize("link, count", [({}, 2), ({"finished": "1"}, 6)])
def test_the_messages_about_a_report_go_too(tabs, link, count):
    plan_a_task(open_app())
    app = open_app("report", **link)
    press(app, "Save")
    assert len(red_texts(app)) == count
    app.number_input(key="report_actual").set_value(6).run()
    app.pills(key="report_on_time").select(True).run()
    assert len(red_texts(app)) == count - 2


def test_nothing_is_left_of_the_last_press_when_the_user_comes_back(tabs, monkeypatch):
    def leave_and_come_back(app):
        return app.switch_page("views/insights.py").run().switch_page("views/plan.py").run()

    app = press_main_button(open_app())
    assert red_texts(app)
    app = leave_and_come_back(app)
    assert not red_texts(app)
    let_the_ai_fail(monkeypatch)
    plan_a_task(app)
    assert "Your answers are still here" in all_text(app)
    assert not leave_and_come_back(app).error  # the answers are not there any more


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


@pytest.fixture
def lost_connection(monkeypatch):
    """A phone loses the connection while the AI reads. Then Streamlit stops in the middle."""
    tries = []

    def read_assignment(**assignment):
        tries.append(assignment)
        if len(tries) == 1:
            st.stop()
        return QUESTIONS

    monkeypatch.setattr(model, "read_assignment", read_assignment)


def test_when_the_connection_is_back_we_go_on_saving(tabs, lost_connection):
    app = plan_a_task(open_app())
    assert tabs["plans"].rows == []
    app.run()
    assert app.title[0].value.startswith("Start by") and len(tabs["plans"].rows) == 1


def test_if_the_user_left_the_form_we_do_not_go_on_saving(tabs, lost_connection):
    app = plan_a_task(open_app()).switch_page("views/insights.py").run()
    app.switch_page("views/plan.py").run()
    assert ":red[" not in all_text(app) and tabs["plans"].rows == []


def test_a_second_tap_while_we_save_finds_the_whole_answer(tabs, monkeypatch):
    found = []

    def save_plan(plan):
        state = st.session_state
        found.append((state.plan_result["plan_code"], state.memory["calendars"]))

    monkeypatch.setattr(model, "save_plan", save_plan)
    plan_a_task(open_app())
    plan_code, calendars = found[0]
    assert len(plan_code) == 5 and calendars == [plan_code]


def test_a_file_that_streamlit_has_deleted_is_left_out(monkeypatch):
    """It does this if the user was away for a long time, but the page still shows the file."""
    page = SimpleNamespace(name="page 1.jpg")
    monkeypatch.setattr(common, "state", {"plan_files": [DeletedFile("1"), page], "plan_text": " "})
    assert common.assignment_from_form("plan") == {"files": [page], "text": ""}


# ---------- The page about our Chrome extension ----------

@pytest.mark.parametrize("link, address", [
    ({}, "https://startby-app.streamlit.app/extension"),
    ({"lang": "he"}, "https://startby-app.streamlit.app/extension?lang=he"),
])
def test_the_page_about_our_extension_has_the_file_and_the_addresses(tabs, link, address):
    app = open_app("extension", **link)
    assert not app.exception
    [button] = app.get("download_button")
    assert button.proto.url.endswith(".zip")
    assert [code.value for code in app.code] == [address, "chrome://extensions"]


def test_the_pictures_of_chrome_are_in_the_language_of_the_user(tabs):
    english, hebrew = [
        [picture.proto.imgs[0].url for picture in open_app("extension", lang=lang).get("image")]
        for lang in ["en", "he"]]
    assert english[:2] == hebrew[:2]  # the logo and the clock in the banner
    assert len(set(english[2:] + hebrew[2:])) == 6


def test_the_panel_of_our_extension_does_not_offer_the_extension(tabs, monkeypatch):
    def links_to_the_page(app):
        return [link.label for link in app.main.get("page_link") if "Chrome" in link.label]

    assert len(links_to_the_page(open_app())) == 1
    monkeypatch.setattr(type(st.context), "is_embedded", True)
    assert not links_to_the_page(open_app())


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
    # 4 screens, our extension in the form and below it, and the privacy page
    assert [link.proto.query_string for link in links] == [ending] * 7


def test_the_button_changes_the_language(tabs):
    app = open_app()
    app.button[0].click().run()
    assert app.title[0].value == "מתי חייבים להתחיל?"
    app.button[0].click().run()
    assert app.title[0].value == "When do you have to start?"


def english_words(app):
    """The English words on a Hebrew screen that should have a Hebrew version."""
    fields = [*app.button, *app.pills, *app.number_input, *app.date_input, *app.time_input,
              *app.text_input, *app.text_area, *app.selectbox, *app.file_uploader, *app.page_link,
              *app.metric]
    texts = [all_text(app), captions(app), *[part.value for part in app.subheader],
             *[field.label for field in fields], *[part.label for part in app.expander],
             *[part.value for part in app.toast]]
    text = re.sub(r"\(https:.*?\)|קוד תכנון: \w+", "", " ".join(texts))  # without links and codes
    names = {"StartBy", "English", "PDF", "Google", "Apple", "iCal", "iCloud", "private", "GitHub",
             "Chrome", "Moodle"}
    return set(re.findall("[A-Za-z]{2,}", text)) - names


@pytest.mark.parametrize("screen", ["plan", "report", "my_calendar", "insights", "privacy"])
def test_the_hebrew_screens_have_no_english_left(tabs, screen):
    assert not english_words(open_app(screen, lang="he"))


def test_the_hebrew_line_about_the_files_has_the_right_size():
    css = Path(common.__file__).with_name("hebrew.css").read_text(encoding="utf-8")
    assert f"עד {config.MAX_FILE_SIZE} מגה-בייט לקובץ" in css


def test_the_hebrew_page_about_our_extension_has_only_the_names_of_buttons_in_english(tabs):
    words = {"Developer", "mode", "Drop", "to", "install", "Load", "unpacked", "Unpacked", "for"}
    assert english_words(open_app("extension", lang="he")) == words


def test_the_hebrew_answer_has_no_english_left(tabs):
    app = open_app(lang="he")
    app.selectbox(key="plan_course").select("H9009")
    app.pills(key="plan_type").select("T2")
    app.text_area(key="plan_text").input("1. מצאו את המחיר.")
    app.date_input(key="plan_deadline").set_value(date(2027, 1, 20))
    app.number_input(key="plan_hours_per_day").set_value(2)
    app = press_main_button(app)
    assert app.metric and app.date_input
    assert not english_words(app)
    app.switch_page("views/my_calendar.py").run()
    assert app.date_input
    assert not english_words(app)


def is_hebrew(name):
    return re.search("[א-ת]", name) is not None


def test_an_english_screen_has_only_english_degrees_and_courses(tabs):
    app = open_app()
    assert not any(is_hebrew(name) for name in app.selectbox(key="degree").options)
    assert not any(is_hebrew(name) for name in app.selectbox(key="plan_course").options)
    assert "Calculus I" in app.selectbox(key="plan_course").options


def test_a_hebrew_screen_has_only_hebrew_degrees_and_their_courses(tabs):
    app = open_app(lang="he")
    assert all(is_hebrew(name) for name in app.selectbox(key="degree").options)
    assert "Calculus I" not in app.selectbox(key="plan_course").options


# ---------- What the browser remembers ----------

def test_the_browser_knows_our_screens_before_we_ask_for_its_memory(tabs, monkeypatch):
    """It answers at once. If it did not know our screens yet, a link to the report screen would
    open the first screen."""
    steps = []
    for place, name in [(st, "navigation"), (memory, "load")]:
        def step(*values, name=name, real=getattr(place, name), **options):
            steps.append(name)
            return real(*values, **options)
        monkeypatch.setattr(place, name, step)
    AppTest.from_file("../app.py", default_timeout=10).run()
    assert steps == ["navigation", "load"]


def test_my_courses_are_one_tap_away(tabs):
    app = open_app()
    app.multiselect(key="my_courses").select("E52").run()
    assert app.pills(key="plan_my_course").options == ["Calculus I", "Another course"]
    app.pills(key="plan_my_course").select("E52")
    app.pills(key="plan_type").select("T2")
    app.text_area(key="plan_text").input("1. Find the price.")
    app.date_input(key="plan_deadline").set_value(model.current_time().date())
    app.number_input(key="plan_hours_per_day").set_value(2)
    press_main_button(app)
    assert tabs["plans"].records[0]["course_id"] == "E52"


def test_nobody_can_choose_all_courses_at_once(tabs):
    """Otherwise it is the first line of the list, and the key Enter chooses more than 70 courses."""
    assert not open_app().multiselect(key="my_courses").proto.select_all


def test_another_course_opens_the_search(tabs):
    app = open_app()
    app.multiselect(key="my_courses").select("E52").run()
    assert "plan_course" not in [field.key for field in app.selectbox]
    app.pills(key="plan_my_course").select("search").run()
    app = plan_a_task(app)
    assert tabs["plans"].records[0]["course_id"] == "E52"


def test_the_browser_keeps_a_new_task_at_once(tabs, browser):
    plan_a_task(open_app())  # and then the user closes the app
    plan_code = tabs["plans"].records[0]["plan_code"]
    assert browser["calendars"] == [plan_code]
    assert len(browser["times"][plan_code]) == 3

    app = open_app("my_calendar")  # the next visit
    assert plan_code in all_text(app)


def test_two_open_tabs_do_not_delete_what_the_other_one_remembers(tabs, browser):
    browser["courses"] = ["E5706"]
    first, second = open_app(), open_app()
    second.multiselect(key="my_courses").select("E52").run()
    first.pills(key="plan_my_course").select("search").run()
    plan_a_task(first)
    assert browser["courses"] == ["E5706", "E52"] and len(browser["calendars"]) == 1


def test_when_the_user_comes_back_to_a_tab_it_knows_the_tasks_of_the_other_one(tabs, browser):
    first, second = open_app(), open_app()
    plan_a_task(first)
    plan_a_task(second.run())  # the user comes back to this tab, and the browser tells it
    first.switch_page("views/my_calendar.py").run().run()
    plan_codes = [plan["plan_code"] for plan in tabs["plans"].records]
    assert all(plan_code in all_text(first) for plan_code in plan_codes)
    assert set(browser["times"]) == set(plan_codes) and len(plan_codes) == 2


def test_after_a_long_break_an_old_answer_of_the_browser_does_not_count(tabs, monkeypatch):
    """The page is still open, but the visit is new. Then the browser first repeats its answer."""
    old = {"visit": "the one before", "memory": {"courses": ["E52"]}}
    monkeypatch.setattr(memory, "browser", lambda **options: SimpleNamespace(answer=old))
    app = open_app()
    assert app.session_state["memory"] == {} and not app.session_state["memory_is_loaded"]


def test_a_quick_choice_counts_more_than_what_the_browser_kept(browser, tabs):
    browser["courses"] = ["E5706"]
    app = AppTest.from_file("../app.py", default_timeout=10).run()  # the browser did not answer yet
    app.multiselect(key="my_courses").select("E52").run()
    assert app.session_state["memory"]["courses"] == ["E52"]


def test_a_link_from_a_calendar_keeps_the_tasks_that_are_already_here(tabs, browser):
    plan_a_task(open_app())
    plan_code = tabs["plans"].records[0]["plan_code"]
    browser["calendars"] = ["CCCCC"]  # this is another phone, with its own tasks
    app = AppTest.from_file("../app.py", default_timeout=10)
    app.query_params["code"] = plan_code
    app.switch_page("views/report.py").run()  # the browser did not answer yet
    app.run()
    assert browser["calendars"] == ["CCCCC", plan_code]
    assert app.radio(key="report_code").value == plan_code


def test_my_courses_in_the_other_language_stay(tabs):
    app = open_app()
    app.multiselect(key="my_courses").select("E52").run()
    press(app, "עברית")
    assert app.multiselect(key="my_courses").value == []
    app.multiselect(key="my_courses").select("H9009").run()
    assert app.session_state["memory"]["courses"] == ["E52", "H9009"]
    press(app, "English")
    assert app.multiselect(key="my_courses").value == ["E52"]


# ---------- Free hours from the user's own calendar ----------

LINK = "https://calendar.google.com/calendar/ical/me/private-123/basic.ics"


@pytest.fixture
def own_calendar(monkeypatch):
    """The user has a shift from 12:00 to 19:00 on January 4. With two breaks, 6 hours are free."""
    def busy_times(link):
        if link != LINK:
            raise model.CalendarError(model.NO_CALENDAR)
        return [tuple(datetime(2027, 1, 4, hour, tzinfo=ZoneInfo("Asia/Jerusalem"))
                      for hour in (12, 19))]

    monkeypatch.setattr(model, "busy_times", busy_times)


def connect_calendar(app, link=LINK):
    app.text_input(key="calendar_link_0").input(link)
    return press(app, "Connect")


def test_a_connected_calendar_fills_in_the_free_hours(tabs, own_calendar):
    app = connect_calendar(open_app())
    hours = app.number_input(key="plan_hours_per_day")
    assert hours.value is None and "Choose the deadline" in captions(app)

    app.date_input(key="plan_deadline").set_value(date(2027, 1, 5)).run()
    assert app.number_input(key="plan_hours_per_day").value == 1  # 20% of the 6 free hours
    assert "your calendar has 6 hours of free time" in captions(app)

    # With another deadline there is another average: 6 hours on January 4, and 14 on January 5
    app.date_input(key="plan_deadline").set_value(date(2027, 1, 6)).run()
    assert app.number_input(key="plan_hours_per_day").value == 2
    assert "14 hours on the freest day and 6 hours on the busiest one" in captions(app)


def test_connecting_replaces_the_number_but_later_the_users_own_number_stays(tabs, own_calendar):
    app = open_app()
    app.date_input(key="plan_deadline").set_value(date(2027, 1, 5))
    app.number_input(key="plan_hours_per_day").set_value(8)
    connect_calendar(app)
    assert app.number_input(key="plan_hours_per_day").value == 1

    app.number_input(key="plan_hours_per_day").set_value(4).run()
    app.date_input(key="plan_deadline").set_value(date(2027, 1, 6)).run()
    assert app.number_input(key="plan_hours_per_day").value == 4
    assert "free time a day" not in captions(app)


def test_a_wrong_link_is_not_remembered(tabs, own_calendar):
    app = connect_calendar(open_app(), "https://example.com/basic.ics")
    assert "We can't read your calendar" in all_text(app)
    assert "calendar_links" not in app.session_state["memory"]


def test_a_calendar_that_stops_working_gets_a_message(tabs, own_calendar):
    app = open_app()
    app.session_state["memory"] = {"calendar_links": ["https://calendar.google.com/an-old-link"]}
    app.date_input(key="plan_deadline").set_value(date(2027, 1, 5)).run()
    assert "We can't read your calendar" in captions(app)
    assert app.number_input(key="plan_hours_per_day").value is None


def test_a_calendar_can_be_disconnected(tabs, own_calendar):
    app = connect_calendar(open_app())
    assert app.session_state["memory"]["calendar_links"] == [LINK]
    assert app.expander[-1].label == "Your calendar is connected"
    press(app, "Disconnect")
    assert app.session_state["memory"]["calendar_links"] == []
    assert app.expander[-1].label == "Fill it in from my calendar"


# ---------- The sign-in with Google ----------

@pytest.fixture
def google(monkeypatch):
    """A pretend Google. The user has a shift from 12:00 to 19:00 on January 4, like in own_calendar.

    google.window is what comes out of Google's window: nothing, a code or a failure. And
    google.button is what our button got the last time.
    """
    google = PretendGoogle()
    google.connect(monkeypatch)
    google.window = {}

    def button(data, **options):
        google.button = data
        return SimpleNamespace(**{"code": None, "failed": None, **google.window})

    monkeypatch.setattr(sign_in, "google_button", button)
    return google


def sign_in_with(google, app, **window):
    """Press the button, and answer in Google's window. Without another answer, the user agrees."""
    google.window = window or {"code": "yes"}
    app.run()
    google.window = {}
    return app


def plan_and_add(app):
    """Plan a task of 4 hours at 1.5 hours a day, and add its times to Google Calendar."""
    return press(plan_a_task(app), ADD)


ADD = "Add it all to my Google Calendar"
THEY_ARE_THERE = "Your work times and deadlines are in your Google Calendar"


def test_without_a_client_in_the_secrets_the_app_has_no_sign_in(tabs):
    app = plan_a_task(open_app())  # our real button would need a client, so this would break
    assert "You sign in only once" not in captions(app)
    assert time_buttons(app)


def test_the_sign_in_fills_in_the_free_hours(tabs, google):
    app = open_app()
    app.date_input(key="plan_deadline").set_value(date(2027, 1, 5))
    app.number_input(key="plan_hours_per_day").set_value(8)
    sign_in_with(google, app)
    assert app.number_input(key="plan_hours_per_day").value == 1  # as with the link of a calendar
    assert "your calendar has 6 hours of free time" in captions(app)
    assert "You sign in only once" not in captions(app)
    assert app.expander[-1].label == "Your calendar is connected"


def test_the_browser_keeps_the_sign_in(tabs, google, browser):
    sign_in_with(google, open_app())
    app = open_app()  # the next visit
    assert "You sign in only once" not in captions(app)
    app.date_input(key="plan_deadline").set_value(date(2027, 1, 5)).run()
    assert app.number_input(key="plan_hours_per_day").value == 1

    browser.clear()  # another phone
    assert "You sign in only once" in captions(open_app())


@pytest.mark.parametrize("screen", ["plan", "my_calendar"])
def test_after_the_sign_in_one_press_adds_all_the_times(tabs, google, screen):
    app = plan_a_task(open_app()).switch_page(f"views/{screen}.py").run()
    assert "Monday, January 4, 17:00 to 18:30" in [
        button.proto.label for button in app.get("link_button")]
    sign_in_with(google, app)
    assert not time_buttons(app)
    # Now we know that the user is busy on January 4, so the work starts a day later
    assert "- Tuesday, January 5, 17:00 to 18:30\n- Wednesday, January 6" in all_text(app)
    assert "- Deadline: Wednesday, February 3" in all_text(app)
    assert app.date_input[0].value == date(2027, 1, 5)
    assert google.our_events() == [] and THEY_ARE_THERE not in all_text(app)

    press(app, ADD)
    assert google.our_events() == ["2027-01-05T17:00", "2027-01-06T17:00", "2027-01-07T17:00"]
    assert google.our_deadlines() == ["2027-02-03"]
    assert THEY_ARE_THERE in all_text(app)
    assert ADD not in [button.label for button in app.button]
    event = google.events["ours@example.com"][0]
    assert "Calculus I" in event["summary"]
    assert tabs["plans"].records[0]["plan_code"] in event["description"]


def test_only_the_times_to_come_go_to_google(tabs, google, monkeypatch):
    app = plan_a_task(sign_in_with(google, open_app()))
    set_clock(monkeypatch, day=6)
    press(app, ADD)
    assert google.our_events() == ["2027-01-06T17:00", "2027-01-07T17:00"]
    set_clock(monkeypatch, day=9)
    app.run()
    assert ADD not in [button.label for button in app.button]
    assert THEY_ARE_THERE not in all_text(app)  # they are over


def test_one_press_on_the_calendar_screen_adds_all_the_tasks(tabs, google):
    app = plan_and_add(sign_in_with(google, open_app()))
    press(app, "Plan another task")
    app = plan_a_task(app).switch_page("views/my_calendar.py").run()
    assert THEY_ARE_THERE not in all_text(app) and len(google.our_events()) == 3
    press(app, ADD)
    assert THEY_ARE_THERE in all_text(app) and len(google.our_events()) > 3


def test_another_first_day_moves_the_times_in_google_too(tabs, google):
    app = plan_and_add(sign_in_with(google, open_app()))
    app.date_input[0].set_value(date(2027, 1, 7)).run()
    assert google.our_events() == ["2027-01-07T17:00", "2027-01-08T17:00", "2027-01-09T17:00"]
    assert THEY_ARE_THERE in all_text(app)


def test_another_time_on_the_first_day_changes_in_google_too(tabs, google):
    app = plan_and_add(sign_in_with(google, open_app()))
    times = start_times(app).options
    start_times(app).select(times[0]).run()
    assert google.our_events() == ["2027-01-05T08:00", "2027-01-06T17:00", "2027-01-07T17:00"]
    assert THEY_ARE_THERE in all_text(app)
    assert "17:00" in times and start_times(app).options == times  # so they can still go back


def test_a_task_that_went_to_google_without_its_deadline_gets_it(tabs, google):
    app = plan_and_add(sign_in_with(google, open_app()))
    deadlines = google.our_deadlines()
    # The way it was before we added deadlines too
    google.events["ours@example.com"].pop()
    memory = app.session_state["memory"]
    memory["in_google"] = memory["times"]
    app.run()
    assert len(deadlines) == 1 and google.our_deadlines() == deadlines


def test_a_late_task_has_its_deadline_in_google_only_once(tabs, google, monkeypatch):
    app = press(plan_a_task(sign_in_with(google, open_app()), days_until_deadline=3), ADD)
    set_clock(monkeypatch, day=8)  # the deadline was yesterday
    app.run()
    app.date_input[0].set_value(date(2027, 1, 8)).run()
    assert "2027-01-08T17:00" in google.our_events()
    assert google.our_deadlines() == ["2027-01-07"]


def test_the_field_shows_the_day_on_which_the_work_really_starts(tabs, google):
    google.events["me@example.com"].append(make_event("2027-01-07T05:00:00Z",
                                                      "2027-01-07T21:00:00Z"))
    app = plan_a_task(sign_in_with(google, open_app()))
    app.date_input[0].set_value(date(2027, 1, 7)).run()  # the user is busy all day
    assert app.date_input[0].value == date(2027, 1, 8)
    app.date_input[0].set_value(None).run()  # this field can't stay empty
    assert app.date_input[0].value == date(2027, 1, 8)
    assert "- Friday, January 8, 17:00 to 18:30" in all_text(app)


def test_the_browser_keeps_the_new_times_before_we_ask_google(tabs, google, browser, monkeypatch):
    app = plan_and_add(sign_in_with(google, open_app()))
    kept = []
    monkeypatch.setattr(google_account, "replace_events",
                        lambda *task: kept.append(json.dumps(browser["times"])))
    app.date_input[0].set_value(date(2027, 1, 7)).run()
    assert "2027-01-09T17:00" in kept[0]  # so nothing gets lost if the user closes the app now


def test_another_first_day_adds_nothing_if_the_user_did_not_ask_for_it(tabs, google):
    app = plan_a_task(sign_in_with(google, open_app()))
    app.date_input[0].set_value(date(2027, 1, 7)).run()
    assert google.our_events() == []


def test_after_two_quick_changes_google_has_the_last_one(tabs, google, monkeypatch):
    app = plan_and_add(sign_in_with(google, open_app()))
    before = google.our_events()
    change = google_account.replace_events

    def change_and_stop(*args):  # the next tap comes before we can remember this change
        monkeypatch.setattr(google_account, "replace_events", change)
        change(*args)
        st.stop()

    monkeypatch.setattr(google_account, "replace_events", change_and_stop)
    app.date_input[0].set_value(date(2027, 1, 7)).run()
    assert google.our_events()[0] == "2027-01-07T17:00"
    app.date_input[0].set_value(date(2027, 1, 5)).run()
    assert google.our_events() == before


def test_a_users_google_calendar_gets_only_one_change_at_a_time(tabs, google, monkeypatch):
    is_locked = []
    monkeypatch.setattr(google_account, "replace_events", lambda permission, *event: is_locked.append(
        google_account.one_at_a_time(permission).locked()))
    plan_and_add(sign_in_with(google, open_app()))
    assert is_locked == [True]
    assert not google_account.one_at_a_time("another user").locked()


@pytest.mark.parametrize("tab", ["reports", "deleted"])
def test_a_task_that_ended_on_another_phone_ends_here_too(tabs, google, browser, tab):
    app = plan_and_add(sign_in_with(google, open_app()))
    plan_code = tabs["plans"].records[0]["plan_code"]
    model.append_row(tab, {"plan_code": plan_code, "actual_hours": 3, "source": "web"})
    app.switch_page("views/my_calendar.py").run()
    assert google.our_events() == google.our_deadlines() == []
    assert browser["times"] == browser["in_google"] == {}


def test_a_deleted_task_is_gone_from_google_too(tabs, google, browser):
    app = plan_and_add(sign_in_with(google, open_app())).switch_page("views/my_calendar.py").run()
    assert "delete it there too" not in all_text(app)
    press(app, "Yes, delete it")
    assert google.our_events() == google.our_deadlines() == []
    assert browser["in_google"] == {}


def test_a_finished_task_is_gone_from_google_too(tabs, google):
    app = plan_and_add(sign_in_with(google, open_app())).switch_page("views/report.py").run()
    app.number_input(key="report_actual").set_value(6)
    app.pills(key="report_on_time").select(True)
    app.button[1].click().run()  # Save. The first button changes the language
    assert app.title[0].value == "Saved, thank you"
    assert google.our_events() == []


def test_the_sign_in_keeps_the_first_day_that_the_user_chose(tabs, google):
    app = plan_a_task(open_app())
    app.date_input[0].set_value(date(2027, 1, 7)).run()
    sign_in_with(google, app)
    assert "- Thursday, January 7, 17:00 to 18:30" in all_text(app)


def test_the_sign_in_keeps_the_time_that_the_user_chose(tabs, google, monkeypatch):
    set_clock(monkeypatch, day=4, hour=22)  # so the work begins tomorrow
    app = plan_a_task(open_app())
    start_times(app).select(start_times(app).options[2]).run()
    sign_in_with(google, app)
    assert "- Tuesday, January 5, 10:00 to 11:30" in all_text(app)


def test_if_the_user_ends_the_sign_in_at_google_they_can_sign_in_again(tabs, google):
    app = plan_and_add(sign_in_with(google, open_app()))
    app.switch_page("views/my_calendar.py").run()
    google.permission = None
    app.date_input[0].set_value(date(2027, 1, 8)).run()
    assert "The sign-in with Google has ended" in all_text(app)
    sign_in_with(google, app, code="yes again")
    press(app, ADD)
    assert google.our_events()[0].startswith("2027-01-08")  # and nothing is left of the old times


def test_signing_in_again_does_not_move_the_times_that_are_in_google(tabs, google, browser):
    app = plan_and_add(sign_in_with(google, open_app()))
    times = google.our_events()
    browser["google"] = None
    app = sign_in_with(google, open_app("my_calendar"), code="yes again")
    assert THEY_ARE_THERE in all_text(app) and google.our_events() == times
    app.date_input[0].set_value(date(2027, 1, 6)).run()
    app.date_input[0].set_value(date(2027, 1, 5)).run()
    assert google.our_events() == times


def test_a_task_that_is_deleted_after_the_sign_in_ended_stays_in_google(tabs, google, browser):
    plan_and_add(sign_in_with(google, open_app()))
    browser["google"] = None
    app = press(open_app("my_calendar"), "Yes, delete it")
    assert "please delete it yourself" in all_text(app)


def test_disconnecting_ends_the_sign_in(tabs, google, browser):
    app = plan_and_add(sign_in_with(google, open_app()))
    press(app, "Plan another task")
    press(app, "Disconnect")
    assert google.permission is None
    assert (browser["google"], browser["in_google"]) == (None, {})
    assert "You sign in only once" in captions(app)


def test_if_the_user_closes_googles_window_there_is_a_message(tabs, google):
    app = sign_in_with(google, open_app(), failed=True)
    assert "You are not signed in yet" in all_text(app)


def test_if_the_user_does_not_tick_every_box_there_is_a_message(tabs, google):
    google.allowed.pop()
    app = sign_in_with(google, open_app())
    assert "StartBy needs every box" in all_text(app)
    assert "You sign in only once" in captions(app)


def test_a_sign_in_that_fails_changes_nothing(tabs, google, browser, monkeypatch):
    app = plan_a_task(open_app())
    times = browser["times"]
    set_clock(monkeypatch, day=6)  # new times would start today
    sign_in_with(google, app, code="an old code")
    assert "We can't reach Google Calendar" in all_text(app)
    assert browser["times"] == times


def test_every_code_is_used_only_once(tabs, google):
    app = open_app()
    google.window = {"code": "an old code"}  # a real button also keeps its last code
    app.run()
    assert "We can't reach Google Calendar" in all_text(app)
    assert google.button["used_code"] == "an old code"  # so the button stops waiting
    app.run()
    assert "We can't reach Google Calendar" not in all_text(app)


def test_if_google_can_not_be_reached_the_user_can_try_again(tabs, google):
    app = plan_a_task(sign_in_with(google, open_app()))
    google.is_reachable = False
    press(app, ADD)
    assert "We can't reach Google Calendar right now" in all_text(app)
    google.is_reachable = True
    press(app, ADD)
    assert len(google.our_events()) == 3
    assert "We can't reach Google Calendar right now" not in all_text(app)


def test_if_we_can_not_see_when_the_user_is_busy_we_say_so(tabs, google):
    app = sign_in_with(google, open_app())
    app.date_input(key="plan_deadline").set_value(date(2027, 1, 20))
    google.is_reachable = False
    google_account.busy_times.clear()  # ten minutes later
    app.run()
    assert "We can't read your calendar right now" in captions(app)
    plan_a_task(app)
    assert "We can't reach Google Calendar right now" in all_text(app)
    assert "- Monday, January 4, 17:00 to 18:30" in all_text(app)


def test_if_a_deleted_task_stays_in_google_we_say_so(tabs, google):
    app = plan_and_add(sign_in_with(google, open_app())).switch_page("views/my_calendar.py").run()
    google.is_reachable = False
    press(app, "Yes, delete it")
    assert "please delete it yourself" in all_text(app)
    assert "There are no open tasks here" in all_text(app)


def test_a_calendar_link_and_the_sign_in_work_together(tabs, google, own_calendar):
    app = connect_calendar(sign_in_with(google, open_app()))
    google.events["me@example.com"].append(make_event("2027-01-05T06:00:00Z",
                                                      "2027-01-05T20:00:00Z"))
    app = plan_a_task(app, days_until_deadline=3)
    assert "- Monday, January 4, 19:30 to" in all_text(app)
    assert "Tuesday, January 5" not in all_text(app)


def test_the_hebrew_sign_in_has_no_english_left(tabs, google):
    app = open_app(lang="he")
    assert not english_words(app)
    sign_in_with(google, app)
    app.selectbox(key="plan_course").select("H9009")
    app.pills(key="plan_type").select("T2")
    app.text_area(key="plan_text").input("1. מצאו את המחיר.")
    app.date_input(key="plan_deadline").set_value(date(2027, 1, 20))
    press_main_button(app)
    assert not english_words(app)
    press(app, "הוספת הכול ליומן Google שלי")
    assert "ומועדי ההגשה נמצאים ביומן" in all_text(app)
    assert not english_words(app)


# ---------- Reporting ----------

def test_reporting_one_of_my_tasks(tabs):
    app = plan_a_task(open_app()).switch_page("views/report.py").run()
    code = tabs["plans"].records[0]["plan_code"]
    assert app.radio(key="report_code").value == code  # there is only one task to choose
    app.number_input(key="report_actual").set_value(6)
    app.pills(key="report_on_time").select(True)
    app.button[1].click().run()  # Save. The first button changes the language
    assert app.title[0].value == "Saved, thank you"
    assert [metric.value for metric in app.metric] == ["4 h", "6 h"]
    assert tabs["reports"].records[0]["plan_code"] == code

    app.button[-1].click().run()  # report another task
    assert "You have no open tasks here" in all_text(app)
    assert app.session_state["memory"]["times"] == {}  # so its time is free again
    app.switch_page("views/plan.py").run()
    assert app.title[0].value == "When do you have to start?"  # and not the answer about this task


def test_only_my_own_tasks_can_be_reported(tabs, browser):
    plan_a_task(open_app())
    browser.clear()
    app = open_app("report")  # another person, whose browser remembers nothing
    assert not app.radio
    assert "You have no open tasks here" in all_text(app)


def test_a_link_in_a_calendar_opens_its_task(tabs):
    app = plan_a_task(open_app())
    app = press_main_button(app)  # plan another task
    plan_a_task(app)
    first, second = [plan["plan_code"] for plan in tabs["plans"].records]
    app = open_app("report", code=second)
    assert len(app.radio(key="report_code").options) == 2
    assert app.radio(key="report_code").value == second


@pytest.mark.parametrize("number", [0, 1])
def test_two_problem_sets_in_one_course_are_two_tasks(tabs, number):
    plan_a_task(press_main_button(plan_a_task(open_app())))
    code = tabs["plans"].records[number]["plan_code"]
    app = open_app("report")
    app.radio(key="report_code").set_value(code)
    app.number_input(key="report_actual").set_value(6)
    app.pills(key="report_on_time").select(True)
    app.button[1].click().run()
    assert [report["plan_code"] for report in tabs["reports"].records] == [code]


def test_the_link_for_classmates_saves_a_plan_and_a_report(tabs):
    app = open_app("report", finished="1")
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


def time_buttons(app):
    """The texts of the buttons with the time slots, without the day."""
    labels = [button.proto.label for button in app.get("link_button")]
    return [label.split(", ")[-1] for label in labels if not label.startswith("Deadline")]


@pytest.mark.parametrize("screen", ["plan", "my_calendar"])
def test_every_work_day_can_go_to_google_calendar(tabs, screen):
    app = plan_a_task(open_app())  # 4 hours at 1.5 hours a day
    app.switch_page(f"views/{screen}.py").run()
    assert time_buttons(app) == ["17:00 to 18:30", "17:00 to 18:30", "17:00 to 18:00"]
    link = app.get("link_button")[0].proto.url
    assert link.startswith("https://calendar.google.com/calendar/render?action=TEMPLATE")
    assert "Calculus+I" in link and "20270104T170000" in link  # the work starts today
    assert tabs["plans"].records[0]["plan_code"] in link
    deadline = app.get("link_button")[-1].proto
    assert deadline.label == "Deadline: Wednesday, February 3"
    assert "text=Deadline%3A" in deadline.url and "Calculus+I" in deadline.url


@pytest.mark.parametrize("screen", ["plan", "my_calendar"])
def test_the_user_can_choose_a_later_day_to_start(tabs, screen):
    app = plan_a_task(open_app())  # 4 hours at 1.5 hours a day, until February 3
    app.switch_page(f"views/{screen}.py").run()
    first_day = app.date_input[0]
    assert first_day.label == "When do you want to start?"
    assert (first_day.value, first_day.min) == (date(2027, 1, 4), date(2027, 1, 4))
    assert first_day.max == date(2027, 1, 31)  # the latest day to start
    assert "Sunday, January 31 is the latest day" in captions(app)

    first_day.set_value(date(2027, 1, 7)).run()
    assert [button.proto.label for button in app.get("link_button")] == [
        "Thursday, January 7, 17:00 to 18:30", "Friday, January 8, 17:00 to 18:30",
        "Saturday, January 9, 17:00 to 18:00", "Deadline: Wednesday, February 3"]
    app.switch_page("views/my_calendar.py").run()
    assert app.date_input[0].value == date(2027, 1, 7)


def start_times(app):
    """The free times on the first day, for the user to choose from."""
    question = app.pills[-1]
    assert question.label == "At what time?"
    return question


@pytest.mark.parametrize("screen", ["plan", "my_calendar"])
def test_the_user_can_choose_a_time_on_the_first_day(tabs, screen, browser):
    app = plan_a_task(open_app())
    app.date_input[0].set_value(date(2027, 1, 7)).run()
    app.switch_page(f"views/{screen}.py").run()
    question = start_times(app)
    assert question.options == [f"{hour:02}:00" for hour in range(8, 21)]
    assert question.value[0].hour == 17
    assert "You work for 1.5 hours." in captions(app)
    assert "You are free at these times" not in captions(app)  # we don't know that

    question.select(question.options[1]).run()
    assert time_buttons(app) == ["09:00 to 10:30", "17:00 to 18:30", "17:00 to 18:00"]
    assert start_times(app).value[0].hour == 9
    app = open_app("my_calendar")  # the next visit
    assert app.date_input[0].value == date(2027, 1, 7) and time_buttons(app)[0] == "09:00 to 10:30"
    app.date_input[0].set_value(date(2027, 1, 8)).run()
    assert time_buttons(app) == ["09:00 to 10:30", "17:00 to 18:30", "17:00 to 18:00"]


def test_after_two_quick_taps_on_the_times_only_the_last_one_counts(tabs, monkeypatch):
    app = plan_a_task(open_app())
    change = times.change_first_time

    def tap_again(task, choice):  # the second tap comes before the screen is new
        change(task, choice)
        st.session_state[f"first_time_{task['plan_code']}"] = choice[0]
        change(task, choice)

    monkeypatch.setattr(times, "change_first_time", tap_again)
    start_times(app).select("12:00").run()
    assert time_buttons(app) == ["08:00 to 09:30", "17:00 to 18:30", "17:00 to 18:00"]


def test_the_times_to_choose_from_are_free(tabs, own_calendar):
    app = plan_a_task(connect_calendar(open_app()), hours_per_day=2, days_until_deadline=2)
    assert start_times(app).options == ["08:00", "09:00", "10:00", "19:30", "20:30"]
    assert "You are free at these times. You work for 1.5 hours." in captions(app)


def test_if_only_one_time_is_free_there_is_no_question(tabs, own_calendar):
    app = plan_a_task(connect_calendar(open_app()), days_until_deadline=1)
    assert time_buttons(app) == ["08:00 to 11:30", "19:30 to 20:00"]
    assert "At what time?" not in [question.label for question in app.pills]


def test_two_tasks_are_never_at_the_same_time(tabs):
    app = plan_a_task(open_app())
    press(app, "Plan another task")
    app = plan_a_task(app)  # 17:00 to 18:30 belongs to the first task, and it needs a break too
    assert start_times(app).options == [
        "08:00", "09:00", "10:00", "11:00", "12:00", "13:00", "14:00", "15:00", "19:00", "20:00"]


def test_work_that_has_to_start_today_has_no_other_day(tabs):
    app = plan_a_task(open_app(), days_until_deadline=3)
    assert app.title[0].value == "Start by Monday, January 4"
    assert not app.date_input
    assert start_times(app).options  # but it has other times


def test_when_the_planned_times_are_over_the_user_can_choose_a_new_day(tabs, monkeypatch):
    app = plan_a_task(open_app(), days_until_deadline=3)  # January 4 to 6
    app.switch_page("views/my_calendar.py")
    set_clock(monkeypatch, day=6, hour=12)
    app.run()
    assert time_buttons(app) == ["17:00 to 18:00"]  # only the last time is still to come
    assert start_times(app).value[0].day == 6

    set_clock(monkeypatch, day=6, hour=18)
    app.run()
    assert not time_buttons(app) and "tap a time" not in all_text(app)
    assert app.date_input[0].value is None
    assert "The planned times are over" in captions(app)
    app.date_input[0].set_value(date(2027, 1, 6)).run()
    assert time_buttons(app) == ["18:00 to 22:00"]


def test_the_work_goes_into_the_free_time_of_a_connected_calendar(tabs, own_calendar, monkeypatch):
    app = connect_calendar(open_app())
    app = plan_a_task(app, days_until_deadline=2, hours_per_day=2)
    assert "We look for free time in your calendar that is close to 17:00" in all_text(app)
    times = ["19:30 to 21:00", "17:00 to 19:30"]  # after the shift, and more on the free day
    assert time_buttons(app) == times

    # The times that the user already put in their calendar stay the same
    monkeypatch.setattr(model, "busy_times", lambda link: [])
    app.switch_page("views/my_calendar.py").run()
    assert time_buttons(app) == times


def test_a_free_day_at_the_end_moves_the_start_date(tabs, own_calendar):
    app = connect_calendar(open_app())
    app = plan_a_task(app, days_until_deadline=2, hours_per_day=3)
    # 4 hours at 3 hours a day are two days of work, but the second day is free enough for them all
    assert app.title[0].value == "Start by Tuesday, January 5"
    assert time_buttons(app) == ["19:30 to 21:00", "17:00 to 19:30"]
    app.date_input[0].set_value(date(2027, 1, 5)).run()
    assert time_buttons(app) == ["17:00 to 21:00"]


def test_if_there_is_no_free_time_we_look_again_later(tabs, own_calendar, monkeypatch):
    app = connect_calendar(open_app())
    a_week = tuple(datetime(2027, 1, day, tzinfo=ZoneInfo("Asia/Jerusalem")) for day in (4, 11))
    monkeypatch.setattr(model, "busy_times", lambda link: [a_week])
    app = plan_a_task(app, days_until_deadline=3)
    assert "Some of the work does not fit into your free time" in all_text(app)
    app.switch_page("views/my_calendar.py").run()
    assert "When to work" not in [part.label for part in app.expander] and not time_buttons(app)

    monkeypatch.setattr(model, "busy_times", lambda link: [])  # the user moved something
    app.run()
    assert "Some of the work does not fit" not in all_text(app)
    assert time_buttons(app) == ["17:00 to 18:30", "17:00 to 18:30", "17:00 to 18:00"]


def test_the_old_times_of_a_task_are_not_in_the_way_of_its_new_ones(tabs, own_calendar, monkeypatch):
    app = connect_calendar(open_app())
    app = plan_a_task(app)
    times = time_buttons(app)
    # The user added the times to their own calendar, so they come back as events
    monkeypatch.setattr(model, "busy_times", lambda link: [
        tuple(datetime.fromisoformat(moment) for moment in slot)
        for slots in app.session_state["memory"]["times"].values() for slot in slots])
    app.date_input[0].set_value(date(2027, 1, 5)).run()
    assert time_buttons(app)[0] == times[1]


def test_two_tasks_get_different_times(tabs):
    app = plan_a_task(open_app())
    app = press_main_button(app)  # plan another task
    app = plan_a_task(app)  # with a break before the times of the first one
    assert time_buttons(app) == ["15:00 to 16:30", "15:00 to 16:30", "15:30 to 16:30"]


def test_a_long_task_shows_only_its_first_times(tabs, monkeypatch):
    monkeypatch.setattr(config, "SLOTS_SHOWN", 2)
    app = plan_a_task(open_app())
    assert len(time_buttons(app)) == 2
    assert "Later, the next times appear" in captions(app)


def test_a_deleted_task_is_gone_and_its_time_is_free_again(tabs):
    app = plan_a_task(open_app())
    plan_code = tabs["plans"].records[0]["plan_code"]
    app.switch_page("views/my_calendar.py").run()
    assert plan_code in all_text(app) and plan_code in app.session_state["memory"]["times"]
    press(app, "Yes, delete it")
    assert "There are no open tasks here" in all_text(app)
    assert app.session_state["memory"]["times"] == {}
    assert tabs["deleted"].records[0]["plan_code"] == plan_code
    app.switch_page("views/plan.py").run()
    assert app.title[0].value == "When do you have to start?"  # and not the answer about this task


def test_if_deleting_fails_the_task_stays(tabs, monkeypatch):
    app = plan_a_task(open_app())
    app.switch_page("views/my_calendar.py").run()
    monkeypatch.setattr(tabs["deleted"], "append_row", BrokenTab().append_row)
    press(app, "Yes, delete it")
    assert "We can't reach our data right now" in all_text(app)
    assert tabs["plans"].records[0]["plan_code"] in all_text(app)


def test_a_code_shows_my_tasks_on_another_device_next_to_the_ones_there(tabs, browser):
    app = plan_a_task(open_app())
    app = press_main_button(app)  # plan another task
    plan_a_task(app)
    browser.clear()
    other_device = plan_a_task(open_app()).switch_page("views/my_calendar.py").run()
    first, second, third = [plan["plan_code"] for plan in tabs["plans"].records]
    assert first not in all_text(other_device)
    other_device.text_input(key="other_plan_code").input(second.lower())
    text = all_text(press_main_button(other_device))
    assert first in text and second in text and third in text


def test_an_unknown_code_gets_a_message(tabs):
    app = open_app("my_calendar")
    app.text_input(key="other_plan_code").input("ZZZZZ")
    assert "We can't find this plan code" in all_text(press_main_button(app))


# ---------- Changing a task ----------

def plan_code_of(tabs):
    """The plan code of the first task."""
    return tabs["plans"].records[0]["plan_code"]


def things_to_change(app, tabs):
    """The list with the deadline, the course and the work times of the first task."""
    return app.selectbox(key=f"change_{plan_code_of(tabs)}")


def save_deadline(app, tabs, day, hour=None):
    """Give the first task another deadline."""
    things_to_change(app, tabs).select(change.DEADLINE).run()
    app.date_input(key=f"new_deadline_{plan_code_of(tabs)}").set_value(day)
    app.time_input(key=f"new_hour_{plan_code_of(tabs)}").set_value(hour)
    return press(app, "Save")


def save_course(app, tabs, type_id, course_id):
    """Say what kind of task the first one really is, and for which course."""
    things_to_change(app, tabs).select(change.COURSE).run()
    kind, course = app.selectbox[-2:]
    kind.select(type_id)
    course.select(course_id)
    return press(app, "Save")


def open_work_time(app, tabs, number):
    """Choose a work time of the first task, such as number 2. We get its field with the day."""
    start, end = app.session_state["memory"]["times"][plan_code_of(tabs)][number - 1]
    things_to_change(app, tabs).select(start).run()
    return app.date_input(key=f"new_day_{plan_code_of(tabs)}")


def free_times(app, tabs):
    """The buttons with the free times on the day of this work time."""
    return app.pills(key=f"new_time_{plan_code_of(tabs)}")


def all_times(app):
    """The buttons with the work times and the deadline."""
    return [button.proto.label for button in app.get("link_button")]


@pytest.mark.parametrize("screen", ["plan", "my_calendar"])
def test_the_user_can_change_the_deadline(tabs, screen):
    app = plan_a_task(open_app())  # until February 3
    app.switch_page(f"views/{screen}.py").run()
    assert things_to_change(app, tabs).options[0] == "Deadline: Wednesday, February 3"
    save_deadline(app, tabs, date(2027, 1, 20), time(14, 30))
    assert app.toast[0].value == "The new deadline is saved."
    new = "Deadline: Wednesday, January 20, 14:30"
    assert things_to_change(app, tabs).options[0] == new == all_times(app)[-1]
    assert things_to_change(app, tabs).proto.set_value  # so the browser shows the new name too
    assert "text=Deadline+at+14%3A30%3A" in app.get("link_button")[-1].proto.url

    # The other screens and the next visit know it too
    app.switch_page("views/plan.py").run()
    assert app.title[0].value == "Start by Sunday, January 17"
    app.switch_page("views/report.py").run()
    assert list(app.radio(key="report_code").proto.captions) == [new]
    app = open_app("my_calendar")
    assert f"{new}. Plan code" in all_text(app)
    things_to_change(app, tabs).select(change.DEADLINE).run()
    assert app.date_input[-1].value == date(2027, 1, 20) and app.time_input[0].value == time(14, 30)
    assert tabs["plans"].records[0]["deadline"] == "2027-02-03"  # we only added a row


@pytest.mark.parametrize("screen", ["plan", "my_calendar"])
def test_the_user_can_correct_the_course_and_the_kind(tabs, browser, screen):
    app = plan_a_task(open_app())
    app.switch_page(f"views/{screen}.py").run()
    save_deadline(app, tabs, date(2027, 1, 20), time(14, 30))
    times = all_times(app)
    assert things_to_change(app, tabs).options[1] == "Kind and course: 🧮 Problem set, Calculus I"
    save_course(app, tabs, "T3", "E5706")
    assert app.toast[0].value == "The change is saved."
    new = "✍️ Essay or report, Statistics: Fundamentals"
    assert things_to_change(app, tabs).options[1] == f"Kind and course: {new}"
    assert all_times(app) == times  # the rest of the task is the same

    # The other screens and the next visit know it too
    app.switch_page("views/report.py").run()
    assert new in app.radio(key="report_code").options[0]
    assert things_to_change(open_app("my_calendar"), tabs).options[1] == f"Kind and course: {new}"
    assert tabs["plans"].records[0]["type_id"] == "T2"  # we only added a row
    assert "moodle_courses" not in browser  # the task is not from Moodle


def test_if_a_correction_can_not_be_saved_the_task_stays_the_same(tabs, monkeypatch):
    app = plan_a_task(open_app())
    monkeypatch.setattr(tabs["changes"], "append_row", BrokenTab().append_row)
    save_course(app, tabs, "T3", "E5706")
    assert "We can't reach our data right now" in all_text(app)
    assert things_to_change(app, tabs).options[1] == "Kind and course: 🧮 Problem set, Calculus I"


def test_the_answer_about_another_task_stays_the_same(tabs):
    app = press(plan_a_task(open_app()), "Plan another task")
    plan_a_task(app, days_until_deadline=20)
    app.switch_page("views/my_calendar.py").run()
    save_deadline(app, tabs, date(2027, 1, 15))  # this is the first task
    app.switch_page("views/plan.py").run()
    assert all_times(app)[-1] == "Deadline: Sunday, January 24"


def test_an_earlier_deadline_gives_the_work_other_times(tabs):
    app = plan_a_task(open_app())  # 1.5 hours on January 4 and 5, and 1 on January 6
    save_deadline(app, tabs, date(2027, 1, 5))
    assert app.title[0].value == "Start today"
    assert all_times(app) == ["Monday, January 4, 17:00 to 21:00", "Deadline: Tuesday, January 5"]


def test_the_work_ends_before_the_hour_of_the_deadline(tabs):
    app = plan_a_task(open_app(), days_until_deadline=1)
    assert time_buttons(app) == ["17:00 to 21:00"]
    save_deadline(app, tabs, date(2027, 1, 4), time(18))
    assert time_buttons(app) == ["13:30 to 17:30"]


def test_a_task_is_late_from_the_hour_of_its_deadline_on(tabs, monkeypatch):
    app = save_deadline(plan_a_task(open_app()), tabs, date(2027, 1, 4), time(12))
    app.switch_page("views/my_calendar.py").run()
    assert "The deadline has passed" not in all_text(app)
    set_clock(monkeypatch, day=4, hour=12)
    assert "The deadline has passed" in all_text(app.run())


def test_the_new_start_date_depends_on_the_users_calendar(tabs, own_calendar):
    app = plan_a_task(connect_calendar(open_app()), hours_per_day=3)
    save_deadline(app, tabs, date(2027, 1, 6))
    # January 4 is busy, and January 5 is free enough for all the 4 hours
    assert app.title[0].value == "Start by Tuesday, January 5"


def test_another_hour_changes_the_times_only_if_they_are_too_late(tabs, own_calendar, monkeypatch):
    app = plan_a_task(connect_calendar(open_app()), days_until_deadline=2, hours_per_day=2)
    times = time_buttons(app)
    monkeypatch.setattr(model, "busy_times", lambda link: [])  # so now there are other free times
    save_deadline(app, tabs, date(2027, 1, 6), time(23, 59))
    assert time_buttons(app) == times
    save_deadline(app, tabs, date(2027, 1, 7), time(23, 59))
    assert time_buttons(app) != times


@pytest.mark.parametrize("day, hour, message", [
    (None, None, "Choose a deadline."),
    (date(2027, 1, 4), time(7), "This time is already over. Choose a later one."),
])
def test_a_wrong_deadline_gets_a_message_and_is_not_saved(tabs, day, hour, message):
    app = save_deadline(plan_a_task(open_app()), tabs, day, hour)
    assert message in all_text(app)
    assert not tabs["changes"].records and all_times(app)[-1] == "Deadline: Wednesday, February 3"


def test_if_the_new_deadline_can_not_be_saved_the_task_stays_the_same(tabs, monkeypatch):
    app = plan_a_task(open_app())
    before = all_times(app)
    monkeypatch.setattr(tabs["changes"], "append_row", BrokenTab().append_row)
    save_deadline(app, tabs, date(2027, 1, 5))
    assert "We can't reach our data right now" in all_text(app)
    assert all_times(app) == before
    assert app.title[0].value == "Start by Sunday, January 31"


def test_a_new_deadline_from_another_phone_counts_here_too(tabs):
    app = plan_a_task(open_app()).switch_page("views/my_calendar.py").run()
    task = tabs["plans"].records[0]
    model.change_plan({**task, "deadline": "2027-01-06", "due_time": "12:00"})
    app.run()
    assert all_times(app) == ["Monday, January 4, 17:00 to 19:00",
                              "Tuesday, January 5, 17:00 to 19:00",
                              "Deadline: Wednesday, January 6, 12:00"]


def test_after_a_new_deadline_only_the_work_that_is_left_gets_times(tabs, browser, monkeypatch):
    app = plan_a_task(open_app()).switch_page("views/my_calendar.py").run()
    first, second, third = browser["times"][plan_code_of(tabs)]
    set_clock(monkeypatch, day=5, hour=19)  # the third one, with an hour, is still to come
    save_deadline(app.run(), tabs, date(2027, 1, 20))
    assert browser["times"][plan_code_of(tabs)] == [first, second, third]


@pytest.mark.parametrize("by_hand", [False, True])
def test_a_new_deadline_for_a_late_task_plans_all_the_work_again(tabs, monkeypatch, by_hand):
    app = plan_a_task(open_app(), days_until_deadline=3).switch_page("views/my_calendar.py").run()
    if by_hand:
        open_work_time(app, tabs, 1)
        free_times(app, tabs).select("12:00").run()
    set_clock(monkeypatch, day=8)
    app.run()
    assert "The deadline has passed" in all_text(app) and not time_buttons(app)
    assert things_to_change(app, tabs).options[0] == "Deadline: Thursday, January 7"
    assert len(things_to_change(app, tabs).options) == 2  # no work time is left
    save_deadline(app, tabs, date(2027, 1, 20))
    assert "The deadline has passed" not in all_text(app)
    assert all_times(app)[0] == "Friday, January 8, 17:00 to 18:30" and len(time_buttons(app)) == 3


@pytest.mark.parametrize("screen", ["plan", "my_calendar"])
def test_the_user_can_move_one_work_time(tabs, screen):
    app = plan_a_task(open_app())  # January 4 to 6
    app.switch_page(f"views/{screen}.py").run()
    day = open_work_time(app, tabs, 2)
    assert (day.value, day.min, day.max) == (date(2027, 1, 5), date(2027, 1, 4), date(2027, 2, 3))
    assert free_times(app, tabs).options == [f"{hour:02}:00" for hour in range(8, 21)]
    day.set_value(date(2027, 1, 9)).run()
    assert "Saturday, January 9, 17:00 to 18:30" in all_times(app)  # it is still at 17:00
    assert free_times(app, tabs).value[0].hour == 17

    free_times(app, tabs).select("10:00").run()
    new = "Saturday, January 9, 10:00 to 11:30"
    assert all_times(app)[:3] == [
        "Monday, January 4, 17:00 to 18:30", "Wednesday, January 6, 17:00 to 18:00", new]
    assert things_to_change(app, tabs).options[4] == new
    assert free_times(app, tabs).value[0].hour == 10  # and it is still open
    assert new in all_times(open_app("my_calendar"))  # the next visit

    day = app.date_input(key=day.key).set_value(None).run().date_input(key=day.key)
    assert day.value == date(2027, 1, 9) and new in all_times(app)  # they emptied the field


def test_only_the_work_time_from_the_list_moves(tabs):
    app = plan_a_task(open_app())
    open_work_time(app, tabs, 2)
    open_work_time(app, tabs, 1)
    free_times(app, tabs).select("18:00").run()  # the time from before does not count as busy
    assert time_buttons(app) == ["18:00 to 19:30", "17:00 to 18:30", "17:00 to 18:00"]


def test_on_another_day_the_work_gets_the_closest_free_time(tabs, own_calendar):
    app = plan_a_task(connect_calendar(open_app()))
    assert all_times(app)[0] == "Tuesday, January 5, 17:00 to 18:30"
    open_work_time(app, tabs, 1).set_value(date(2027, 1, 4)).run()  # with a shift until 19:00
    assert all_times(app)[0] == "Monday, January 4, 19:30 to 21:00"
    assert free_times(app, tabs).options == ["08:00", "09:00", "10:00", "19:30", "20:30"]


def test_another_day_and_another_time_can_come_together(tabs):
    # The browser sends a day that the user typed only when they tap on something else
    app = plan_a_task(open_app())
    open_work_time(app, tabs, 1).set_value(date(2027, 1, 9))
    free_times(app, tabs).select("10:00").run()
    assert "Saturday, January 9, 10:00 to 11:30" in all_times(app) and len(time_buttons(app)) == 3


def test_a_second_tap_before_the_screen_is_new_counts_too(tabs, monkeypatch):
    app = plan_a_task(open_app())
    move = change.move

    def tap_twice(task):
        move(task)
        eight = datetime(2027, 1, 5, 8, tzinfo=ZoneInfo("Asia/Jerusalem"))
        change.state[f"new_time_{task['plan_code']}"] = (eight, eight + timedelta(hours=1.5))
        move(task)

    monkeypatch.setattr(change, "move", tap_twice)
    open_work_time(app, tabs, 2)
    free_times(app, tabs).select("12:00").run()
    assert time_buttons(app) == ["17:00 to 18:30", "08:00 to 09:30", "17:00 to 18:00"]


def test_a_tap_on_a_time_that_is_gone_adds_no_work(tabs, monkeypatch):
    app = plan_a_task(open_app())
    move = change.move

    def plan_again_and_move(task):  # the user has just changed the first day too
        times.start_from(task["plan_code"], datetime(2027, 1, 10, 17))
        times.find_slots(task)
        move(task)

    monkeypatch.setattr(change, "move", plan_again_and_move)
    open_work_time(app, tabs, 2)
    free_times(app, tabs).select("12:00").run()
    assert all_times(app)[0] == "Sunday, January 10, 17:00 to 18:30" and len(time_buttons(app)) == 3


def test_a_day_without_free_time_gets_a_message(tabs, own_calendar, monkeypatch):
    app = plan_a_task(connect_calendar(open_app()))
    a_day = tuple(datetime(2027, 1, day, tzinfo=ZoneInfo("Asia/Jerusalem")) for day in (9, 10))
    monkeypatch.setattr(model, "busy_times", lambda link: [a_day])
    before = all_times(app)
    day = open_work_time(app, tabs, 1).set_value(date(2027, 1, 9))
    app.run()
    assert app.toast[0].value == ("There is no free time for 1.5 hours on Saturday, January 9. "
                                  "Choose another day.")
    assert all_times(app) == before
    assert app.date_input(key=day.key).value == date(2027, 1, 5)  # the work is still there
    press(app, "עברית")
    app.date_input(key=day.key).set_value(date(2027, 1, 9)).run()
    assert "ביום שבת, 9 בינואר" in app.toast[0].value and not english_words(app)


def test_the_work_of_a_late_task_can_move_to_any_day(tabs, monkeypatch):
    app = plan_a_task(open_app(), days_until_deadline=0).switch_page("views/my_calendar.py").run()
    set_clock(monkeypatch, day=5)
    app.run()
    app.date_input[0].set_value(date(2027, 1, 5)).run()  # there is still work to do
    day = open_work_time(app, tabs, 1)
    assert day.max > date(2027, 1, 30)
    day.set_value(date(2027, 1, 30)).run()
    free_times(app, tabs).select("10:00").run()
    assert time_buttons(app) == ["10:00 to 14:00"]


def test_a_new_deadline_and_a_moved_time_change_in_google_too(tabs, google):
    app = plan_and_add(sign_in_with(google, open_app()))
    assert "change it there too" not in captions(app)
    save_deadline(app, tabs, date(2027, 1, 20), time(14, 30))
    assert google.our_deadlines() == ["2027-01-20"]
    assert "Deadline at 14:30" in str(google.events["ours@example.com"])
    save_deadline(app, tabs, date(2027, 1, 20), time(16))  # only another hour
    assert "Deadline at 16:00" in str(google.events["ours@example.com"])

    open_work_time(app, tabs, 1).set_value(date(2027, 1, 9)).run()
    assert google.our_events()[-1] == "2027-01-09T17:00" and len(google.our_events()) == 3
    free_times(app, tabs).select("10:00").run()
    assert google.our_events()[-1] == "2027-01-09T10:00" and len(google.our_events()) == 3


def test_a_time_that_the_user_chose_by_hand_stays(tabs, google, browser):
    app = plan_a_task(open_app())
    assert "change it there too" in captions(app)
    open_work_time(app, tabs, 2).set_value(date(2027, 1, 9)).run()
    free_times(app, tabs).select("10:00").run()
    times = all_times(app)[:-1]
    save_deadline(app, tabs, date(2027, 1, 20))
    assert all_times(app)[:-1] == times
    sign_in_with(google, app)
    assert "- Saturday, January 9, 10:00 to 11:30" in all_text(app)

    app.date_input[0].set_value(date(2027, 1, 6)).run()  # but another first day plans it all again
    assert "Saturday, January 9" not in all_text(app) and browser["by_hand"] == {}


def test_a_time_that_was_chosen_by_hand_moves_if_the_deadline_is_earlier(tabs):
    app = plan_a_task(open_app())
    open_work_time(app, tabs, 2).set_value(date(2027, 1, 9)).run()
    free_times(app, tabs).select("10:00").run()
    save_deadline(app, tabs, date(2027, 1, 8))
    assert all_times(app)[:-1] == ["Monday, January 4, 17:00 to 18:30",
                                   "Tuesday, January 5, 17:00 to 18:30",
                                   "Wednesday, January 6, 17:00 to 18:00"]


def test_changing_a_task_in_hebrew_has_no_english_left(tabs):
    app = plan_a_task(open_app()).switch_page("views/my_calendar.py").run()
    press(app, "עברית")
    things_to_change(app, tabs).select(change.DEADLINE).run()
    assert app.time_input and not english_words(app)
    app.time_input[0].set_value(time(14))
    press(app, "שמירה")
    assert not english_words(app)
    names = things_to_change(app, tabs).options
    assert names[0].endswith(", 14:00") and not any(re.search("[a-z]", name) for name in names[2:])
    open_work_time(app, tabs, 1)
    assert free_times(app, tabs) and not english_words(app)

    things_to_change(app, tabs).select(change.COURSE).run()
    kind, course = app.selectbox[-2:]
    assert course.value is None  # the task has an English course, and this list only Hebrew ones
    press(app, "שמירה")
    assert len(tabs["changes"].records) == 1 and not app.exception  # only the deadline
    course.select("H1")
    press(app, "שמירה")
    assert not english_words(app)


# ---------- Insights ----------

def save_reports(count, course_id="E52"):
    """Save finished tasks of 2 hours that really took 4 hours."""
    plan = {"type_id": "T1", "course_id": course_id, "estimated_hours": 2, "is_retro": True,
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
    chart = json.loads(app.get("vega_lite_chart")[0].proto.spec)
    assert chart["padding"] == {"right": 10}  # room for the last number below the bars


def test_insights_shows_the_courses_in_the_users_language(tabs):
    save_reports(5)
    save_reports(2, course_id="H9009")
    app = open_app("insights")
    assert app.metric[0].value == "7"
    app.segmented_control[0].select("By course").run()
    assert list(app.table[0].value["By course"]) == ["Calculus I"]
    assert "2 reports about courses in the other language" in captions(app)


def test_if_every_report_is_about_the_other_language_there_is_no_chart(tabs):
    save_reports(5, course_id="H9009")
    app = open_app("insights")
    app.segmented_control[0].select("By course").run()
    assert not app.exception and not app.table
    assert "5 reports about courses in the other language" in captions(app)


# ---------- Updating the app ----------

@pytest.fixture
def our_files(monkeypatch):
    """For tests that load our files again. Afterwards the other tests get the old ones back."""
    names = ["config", "controller", "google_account", "model"]
    names += [name for name in sys.modules if name.startswith("views")]
    for name in names:
        monkeypatch.setitem(sys.modules, name, sys.modules[name])


@pytest.mark.parametrize("file, name, value, loads_again", [
    (config, "LOADED_AT", config.LOADED_AT, False),
    (config, "LOADED_AT", 0, True),  # our files changed after that
    (google_account, "config", "an older config", True),  # Streamlit missed this file
], ids=["no update", "an update", "an update with a new file"])
def test_the_app_loads_our_files_again_after_an_update(monkeypatch, our_files, file, name, value,
                                                       loads_again):
    monkeypatch.setattr(file, name, value)
    AppTest.from_file("../app.py", default_timeout=10).run()
    assert (sys.modules["model"] is not model) == loads_again


def load_with_a_problem(monkeypatch, file, problem):
    """Load our files again. The problem comes once, when Python is about to load this file."""
    problems = [problem]

    def find_spec(name, path, target=None):
        if name == file and problems:
            problems.pop()()

    monkeypatch.setattr(config, "LOADED_AT", 0)
    monkeypatch.setattr(sys, "meta_path", [SimpleNamespace(find_spec=find_spec), *sys.meta_path])
    app = AppTest.from_file("../app.py", default_timeout=10).run()
    assert not problems
    return app


@pytest.mark.parametrize("forgotten, file", [
    ("views.common", "views.hebrew"),  # app.py loads common, and common loads hebrew
    ("views.sign_in", "google_account"),  # a screen loads sign_in, and sign_in loads google_account
])
def test_if_streamlit_forgets_a_file_while_we_load_it_we_start_again(monkeypatch, our_files, tabs,
                                                                     forgotten, file):
    model.read_tables(0)  # the new files find the task types in the cache
    app = load_with_a_problem(monkeypatch, file, lambda: sys.modules.pop(forgotten))
    assert not app.exception and app.title


@pytest.mark.parametrize("file", ["views.hebrew", "google_account"])
def test_a_mistake_in_our_files_is_not_hidden(monkeypatch, our_files, file):
    app = load_with_a_problem(monkeypatch, file, lambda: {}["a mistake"])
    assert "a mistake" in app.exception[0].message
