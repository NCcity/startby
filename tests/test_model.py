"""Tests for the model. They use a pretend sheet and a pretend AI, never the real ones.

All the numbers here are invented for testing.
"""

import base64
import io
import json
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pandas as pd
import pytest
import requests
from PIL import Image

import config
import controller
import model
from model import find_deadline, read_assignment  # the real ones, before conftest.py replaces them
from pretend_ai import make_question
from pretend_sheet import BrokenTab, PretendTab, use_tabs

JAN_4 = datetime(2027, 1, 4, 10, 30, tzinfo=ZoneInfo("Asia/Jerusalem"))


def save_example_plan(**changes):
    plan = {"created_at": JAN_4, "course_id": "E52", "type_id": "T1", "estimated_hours": 4,
            "factor_used": 1.4, "expected_hours": 5.6, "deadline": date(2027, 1, 10),
            "hours_per_day": 1.5, "start_by": date(2027, 1, 6), "is_retro": False, "source": "web"}
    return model.save_plan({**plan, **changes})


# ---------- Reading and saving ----------

def test_the_task_types_that_a_user_can_choose_from(tabs):
    task_types = model.load_task_types()
    assert list(task_types["type_id"]) == ["T1", "T2", "T3", "T4", "T5"]
    assert list(task_types["start_factor"]) == [1.0] * 5
    assert set(config.TYPE_PICTURES) == set(task_types["type_id"])


def test_every_course_has_one_name_and_every_degree_has_courses():
    courses = model.load_courses()
    assert not courses.isna().any(axis=None)
    assert (courses.groupby("course_id")["course"].nunique() == 1).all()
    assert (courses.groupby("degree")["course_id"].nunique() >= 5).all()
    assert config.OTHER_COURSE not in set(courses["course_id"])


def test_every_degree_and_every_course_has_one_language():
    courses = model.load_courses()
    assert set(courses["language"]) == {"en", "he"}
    assert (courses.groupby("degree")["language"].nunique() == 1).all()
    assert (courses.groupby("course_id")["language"].nunique() == 1).all()
    is_hebrew = courses["degree"].str.contains("[א-ת]")
    assert (is_hebrew == (courses["language"] == "he")).all()


def test_an_empty_sheet_works(tabs):
    tasks = controller.finished_tasks(model.load_plans(), model.load_reports(), test_mode=False)
    plan = {"type_id": "T1", "course_id": "E52"}
    assert controller.correction_factor(plan, tasks, start_factor=1.0) == (1.0, 0)


def test_a_saved_plan_can_be_read_back(tabs):
    code = save_example_plan()
    plan = model.load_plans().iloc[0]
    assert plan["plan_code"] == code
    assert plan["created_at"] == JAN_4
    assert plan["course_id"] == "E52"
    assert plan["estimated_hours"] == 4
    assert plan["deadline"] == date(2027, 1, 10)
    assert plan["start_by"] == date(2027, 1, 6)
    assert plan["source"] == "web"
    assert not plan["is_retro"]
    assert pd.isna(plan["own_hours"])  # an empty cell is a missing number


def test_the_first_task_starts_a_calendar_and_the_next_ones_join_it(tabs):
    first = save_example_plan(calendar_code=None)
    second = save_example_plan(calendar_code=first)
    plans = model.load_plans()
    assert list(plans["plan_code"]) == [first, second]
    assert list(plans["calendar_code"]) == [first, first]


def test_a_past_task_saves_a_plan_without_dates_and_a_report(tabs):
    plan = {"type_id": "T1", "estimated_hours": 2, "own_hours": 1.5, "is_retro": True,
            "source": "web"}
    model.save_past_task(plan, {"actual_hours": 4, "on_time": True, "source": "web"})
    saved_plan, saved_report = tabs["plans"].records[0], tabs["reports"].records[0]
    assert saved_plan["deadline"] == saved_plan["hours_per_day"] == saved_plan["start_by"] == ""
    assert saved_plan["is_retro"]
    assert saved_report["plan_code"] == saved_plan["plan_code"]
    assert list(model.load_plans()["own_hours"]) == [1.5]


def test_a_report_changes_the_next_factor(tabs):
    code = save_example_plan(estimated_hours=2)
    model.save_report({"plan_code": code, "actual_hours": 8, "on_time": True, "source": "web"})
    tasks = controller.finished_tasks(model.load_plans(), model.load_reports(), test_mode=False)
    plan = {"type_id": "T1", "course_id": "E52"}
    factor, report_count = controller.correction_factor(plan, tasks, start_factor=1.0)
    assert factor == pytest.approx((4 + 5) / 6)
    assert report_count == 1


def test_times_are_israel_time(tabs):
    save_example_plan(created_at=model.current_time())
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
        tabs["plans"].append_row(["BADDD", "", "E52", "T1", bad_hours] + [""] * 9)
    model.load_plans.clear()
    assert len(model.load_plans()) == 1


def test_an_older_sheet_gets_the_new_headings():
    columns = model.TABLES["plans"]
    tab = PretendTab([columns[:12], ["AB2CD"] + [""] * 11])
    model.add_new_headings(tab, columns)
    assert tab.row_values(1) == columns
    assert tab.updated_cell == "M1"  # after the 12 old headings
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


# ---------- Asking the AI ----------

class PretendAnswer:
    """What Google sends back. It has only the part that the model reads."""

    def __init__(self, content):
        self.content = content

    def json(self):
        return self.content


def answer_with(text):
    """What Google sends back if the AI writes this text."""
    return PretendAnswer({"candidates": [{"content": {"parts": [{"text": text}]}}]})


def refusal(message):
    """What Google sends back if it does not let the AI answer."""
    return PretendAnswer({"error": {"code": 503, "message": message}})


@pytest.fixture(autouse=True)
def forget_the_answers():
    """The answers of the pretend AI from other tests."""
    model.first_answer.clear()


def use_pretend_google(monkeypatch, post):
    """Call the function post instead of Google."""
    monkeypatch.setattr(model.st, "secrets", {"gemini_key": "made-up"})
    monkeypatch.setattr(config, "AI_PAUSE_SECONDS", 0)
    monkeypatch.setattr(requests, "post", post)


def ask(monkeypatch, post, files=(), text="1. Find the price."):
    """Read an assignment, but call the function post instead of Google."""
    use_pretend_google(monkeypatch, post)
    return read_assignment(files=files, text=text, about="Problem set, Calculus I",
                           language="English")


def upload(name, content):
    """A file the way Streamlit gives it to us: its content and its name."""
    file = io.BytesIO(content)
    file.name = name
    return file


def phone_picture():
    """A picture from a phone that lies on its side, with a hidden note about the camera."""
    picture = Image.new("RGB", (4000, 3000), "white")
    note = picture.getexif()
    note[274] = 6  # turn it to the right before you show it
    note[271] = "The name of the phone"
    file = io.BytesIO()
    picture.save(file, "JPEG", exif=note)
    return upload("page.JPG", file.getvalue())


QUESTION = make_question(25, level="hard")
GOOD_ANSWER = json.dumps({"questions": [QUESTION]})


def test_the_ai_describes_every_question(monkeypatch):
    questions = ask(monkeypatch, lambda *args, **options: answer_with(GOOD_ANSWER))
    assert questions == [QUESTION]


def test_we_ask_the_ai_for_every_field():
    question = model.AI_ANSWER["properties"]["questions"]["items"]
    assert set(question["required"]) == set(make_question())


def test_the_ai_gets_the_files_and_the_text(monkeypatch):
    sent = {}

    def post(address, **options):
        sent.update(options["json"])
        return answer_with(GOOD_ANSWER)

    ask(monkeypatch, post, [upload("a.pdf", b"a PDF"), phone_picture()], "1. Find the price.")
    about, pdf, picture, text = sent["contents"][0]["parts"]
    assert "Problem set, Calculus I" in about["text"] and "English" in about["text"]
    assert pdf["inlineData"]["mimeType"] == "application/pdf"
    assert base64.b64decode(pdf["inlineData"]["data"]) == b"a PDF"
    assert picture["inlineData"]["mimeType"] == "image/jpeg"
    assert "1. Find the price." in text["text"]


def test_a_picture_becomes_upright_and_small_and_loses_its_hidden_notes():
    picture = Image.open(io.BytesIO(model.small_picture(phone_picture())))
    assert picture.size == (1500, 2000)
    assert dict(picture.getexif()) == {}


def test_a_broken_picture_gets_its_own_message(monkeypatch):
    with pytest.raises(model.AIError, match="take it again"):
        ask(monkeypatch, None, [upload("page.jpg", b"not a picture")])


@pytest.mark.parametrize("answer, deadline", [("2027-01-14", date(2027, 1, 14)), ("", None)])
def test_the_ai_looks_for_the_deadline(monkeypatch, answer, deadline):
    use_pretend_google(monkeypatch, lambda *args, **options: answer_with(
        json.dumps({"deadline": answer})))
    assert find_deadline(files=[], text="Submit by 14/1", today=date(2027, 1, 4)) == deadline


@pytest.mark.parametrize("problem", ["busy", "too slow"])
def test_if_one_ai_does_not_answer_we_ask_the_next_one(monkeypatch, problem):
    asked = []

    def post(address, **options):
        asked.append(address)
        if len(asked) > 1:
            return answer_with(GOOD_ANSWER)
        if problem == "too slow":
            raise requests.Timeout
        return refusal("This model is busy.")

    assert len(ask(monkeypatch, post)) == 1
    assert len(asked) == 2
    assert config.AI_MODELS[0] in asked[0] and config.AI_MODELS[1] in asked[1]


def test_if_every_ai_is_busy_we_get_the_reason(monkeypatch):
    with pytest.raises(model.AIError, match="try again") as error:
        ask(monkeypatch, lambda *args, **options: refusal("This model is busy."))
    assert error.value.reason == "This model is busy."


@pytest.mark.parametrize("answer", [
    "Hi", "{}", '{"questions": [{"name": "1", "level": "easy"}]}',
    json.dumps({"questions": [make_question(level="impossible")]}),
])
def test_a_strange_answer_of_the_ai_is_an_error(monkeypatch, answer):
    with pytest.raises(model.AIError, match="try again"):
        ask(monkeypatch, lambda *args, **options: answer_with(answer))


def test_we_ask_again_only_when_something_changed(monkeypatch):
    answers = iter(["a broken answer", GOOD_ANSWER, GOOD_ANSWER])

    def post(*args, **options):
        return answer_with(next(answers))

    with pytest.raises(model.AIError):
        ask(monkeypatch, post)
    ask(monkeypatch, post)  # the first answer was broken, so this asks again
    ask(monkeypatch, post)  # the same assignment, so this remembers the answer
    assert len(list(answers)) == 1

    answers = iter([GOOD_ANSWER])
    monkeypatch.setattr(config, "AI_ROLE", "Other instructions")
    ask(monkeypatch, post)  # the AI has new instructions, so this asks again
    assert list(answers) == []


def test_a_text_without_questions_gets_its_own_message(monkeypatch):
    with pytest.raises(model.AIError, match="We found no questions"):
        ask(monkeypatch, lambda *args, **options: answer_with('{"questions": []}'))


def test_an_error_never_shows_our_key(monkeypatch):
    def post(*args, headers, **options):
        raise requests.ConnectionError(f"no internet, headers {headers}")

    with pytest.raises(model.AIError) as error:
        ask(monkeypatch, post)
    assert error.value.reason == "ConnectionError"
    assert "made-up" not in str(error.value)


# ---------- The user's own calendar ----------

CALENDAR = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Invented//EN
BEGIN:VEVENT
UID:1
SUMMARY:A lecture every Monday, but not on January 11
DTSTART;TZID=Asia/Jerusalem:20261019T100000
DTEND;TZID=Asia/Jerusalem:20261019T130000
RRULE:FREQ=WEEKLY;UNTIL=20270125T215959Z
EXDATE;TZID=Asia/Jerusalem:20270111T100000
END:VEVENT
BEGIN:VEVENT
UID:2
SUMMARY:A meeting in UTC, two hours behind Israel
DTSTART:20270105T080000Z
DTEND:20270105T090000Z
END:VEVENT
BEGIN:VEVENT
UID:3
SUMMARY:A meeting without a time zone
DTSTART:20270106T080000
DTEND:20270106T090000
END:VEVENT
BEGIN:VEVENT
UID:4
SUMMARY:A birthday
DTSTART;VALUE=DATE:20270107
END:VEVENT
BEGIN:VEVENT
UID:5
SUMMARY:A meeting that was cancelled
DTSTART:20270107T080000Z
DTEND:20270107T090000Z
STATUS:CANCELLED
END:VEVENT
BEGIN:VEVENT
UID:6
SUMMARY:Something the user marked as free
DTSTART:20270107T080000Z
DTEND:20270107T090000Z
TRANSP:TRANSPARENT
END:VEVENT
END:VCALENDAR
""".replace("\n", "\r\n")
GOOGLE_LINK = "https://calendar.google.com/calendar/ical/me/private-123/basic.ics"


def read_calendar(monkeypatch, content=CALENDAR, link=GOOGLE_LINK, status=200):
    """Read a calendar on January 4, but from a pretend internet. Returns what we asked it for."""
    asked = []

    def get(address, **options):
        asked.append((address, options))
        answer = requests.Response()
        answer.url, answer.status_code, answer._content = address, status, content.encode()
        return answer

    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(model, "current_time", lambda: JAN_4)
    model.busy_times.clear()
    try:
        return asked, model.busy_times(link)
    except model.CalendarError as error:
        return asked, error


def test_a_calendar_gives_us_the_times_when_the_user_is_busy(monkeypatch):
    _, times = read_calendar(monkeypatch)
    assert [f"{start:%d/%m %H:%M} to {end:%H:%M}" for start, end in sorted(times)] == [
        "04/01 10:00 to 13:00", "05/01 10:00 to 11:00", "06/01 08:00 to 09:00",
        "18/01 10:00 to 13:00", "25/01 10:00 to 13:00"]


@pytest.mark.parametrize("link", [GOOGLE_LINK, "webcal://p12-caldav.icloud.com/published/2/abc"])
def test_we_open_the_links_of_google_and_apple(monkeypatch, link):
    [(address, options)], times = read_calendar(monkeypatch, link=link)
    assert address == link.replace("webcal", "https")
    assert not options["allow_redirects"]  # the answer can't send us to another address
    assert len(times) == 5


@pytest.mark.parametrize("link", [
    "", "my calendar", "https://example.com/basic.ics", "http://calendar.google.com/basic.ics",
    "https://calendar.google.com.example.com/basic.ics", "https://example.com/.icloud.com/abc",
    "https://calendar.google.com@example.com/abc", "https://example.com\\.icloud.com/abc",
    "https://example.com/https://calendar.google.com/basic.ics",
])
def test_we_never_open_another_link(monkeypatch, link):
    asked, error = read_calendar(monkeypatch, link=link)
    assert asked == []
    assert isinstance(error, model.CalendarError)


@pytest.mark.parametrize("link", [
    "https://calendar.google.com/calendar/ical/me/public/basic.ics",
    "https://calendar.google.com/calendar/embed?src=me", "me@example.com",
])
def test_whoever_copies_the_wrong_link_hears_which_one_is_right(monkeypatch, link):
    _, error = read_calendar(monkeypatch, link=link, status=404)
    assert "copy the **Secret address in iCal format**" in str(error)


def test_the_address_of_a_public_calendar_works(monkeypatch):
    _, times = read_calendar(
        monkeypatch, link="https://calendar.google.com/calendar/ical/holidays/public/basic.ics")
    assert len(times) == 5


@pytest.mark.parametrize("answer", [
    {"status": 404}, {"status": 302, "content": ""}, {"content": "<html>A web page</html>"},
])
def test_a_calendar_we_cant_read_gets_a_message_without_its_link(monkeypatch, caplog, answer):
    _, error = read_calendar(monkeypatch, **answer)
    assert "We can't read your calendar" in str(error)
    assert "Could not read a calendar" in caplog.text
    assert str(answer.get("status", "ValueError")) in caplog.text  # so we can find the reason
    assert "private-123" not in caplog.text + str(error)
