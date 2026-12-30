"""Tests for the sign-in with Google. They use a pretend Google, so they never touch a real one."""

from datetime import date, datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
import requests

import config
import google_account
import model
from pretend_google import PretendGoogle, make_event


@pytest.fixture
def google(monkeypatch):
    """A pretend Google, on Monday, January 4 at 7:00."""
    google = PretendGoogle()
    google.connect(monkeypatch)
    monkeypatch.setattr(model, "current_time", lambda: israel(4, 7))
    return google


@pytest.fixture
def permission(google):
    """The permission of a user who signed in."""
    return google_account.sign_in("yes")


def israel(day, hour, minute=0):
    """A time in January 2027, in Israel."""
    return datetime(2027, 1, day, hour, minute, tzinfo=ZoneInfo("Asia/Jerusalem"))


def add_task(permission, plan_code, *slots, deadline=None):
    """Put a task in our calendar. Its deadline is a day in January."""
    events = [{"title": "Essay", "start": start, "end": end, "all_day": False}
              for start, end in slots]
    if deadline:
        events.append({"title": "Deadline: Essay", "start": date(2027, 1, deadline),
                       "end": date(2027, 1, deadline + 1), "all_day": True})
    google_account.replace_events(permission, plan_code, events, "Some notes")


# ---------- Signing in ----------

def test_signing_in_gives_us_a_permission(google):
    assert google_account.sign_in("yes") == "a-permission"


def test_some_apps_have_to_say_postmessage(google):
    google.our_address = "postmessage"
    assert google_account.sign_in("yes") == "a-permission"


def test_the_button_may_send_the_same_code_twice(google):
    google_account.sign_in("yes")  # Google itself accepts it only once
    assert google_account.sign_in("yes") == "a-permission"


def test_a_code_that_does_not_work_gets_a_message(google):
    with pytest.raises(model.CalendarError, match="try again"):
        google_account.sign_in("an old code")


def test_the_user_has_to_tick_every_box(google):
    google.allowed.remove(config.GOOGLE_SCOPES[-1])
    with pytest.raises(model.CalendarError, match="tick them all"):
        google_account.sign_in("yes")


class PretendSecrets(dict):
    """Works like st.secrets. If there is no file with secrets, we may not even look into it."""

    def load_if_toml_exists(self):
        return bool(self)


@pytest.mark.parametrize("secrets, client", [
    ({}, None),
    ({"gemini_key": "made-up"}, None),
    ({"google_sign_in": {"client_id": " our-id "}}, {"client_id": "our-id"}),
])
def test_our_client_is_in_the_secrets(monkeypatch, secrets, client):
    monkeypatch.setattr(google_account.st, "secrets", PretendSecrets(secrets))
    assert google_account.our_client() == client


def test_we_ask_for_an_access_token_only_once(google, permission):
    google_account.list_calendars(permission)
    google_account.list_calendars(permission)
    assert google.tokens_given == 2  # one for the code, and one for our requests


# ---------- When the user is busy ----------

def test_the_busy_times_are_in_israel_time(permission):
    [(start, end)] = google_account.busy_times(permission)
    assert start.isoformat() == "2027-01-04T12:00:00+02:00"
    assert end.isoformat() == "2027-01-04T19:00:00+02:00"


def test_we_look_at_the_calendars_with_a_tick(google, permission):
    for name, look in {"lectures": {"selected": True}, "a friend": {}}.items():
        google.calendars.append({"id": name, "accessRole": "reader", **look})
    google.events["lectures"] = [make_event("2027-04-12T08:00:00Z", "2027-04-12T10:00:00Z")]
    google.events["a friend"] = [make_event("2027-01-05T08:00:00Z", "2027-01-05T10:00:00Z")]
    shift, lecture = google_account.busy_times(permission)
    assert lecture[0] == datetime(2027, 4, 12, 11, tzinfo=ZoneInfo("Asia/Jerusalem"))  # summer time


def test_a_user_may_have_very_many_calendars(google, permission):
    for number in range(60):  # Google answers about 50 of them at once
        google.calendars.append({"id": f"c{number}", "accessRole": "reader", "selected": True})
        google.events[f"c{number}"] = []
    assert google_account.busy_times(permission) == [(israel(4, 12), israel(4, 19))]


# ---------- Our own calendar ----------

def test_the_work_times_go_into_a_new_calendar(google, permission):
    add_task(permission, "AAAAA", (israel(5, 17), israel(5, 18, 30)), (israel(6, 17), israel(6, 18)))
    ours = google.calendars[-1]
    assert (ours["summary"], ours["timeZone"]) == ("StartBy", "Asia/Jerusalem")
    event = google.events[ours["id"]][0]
    assert (event["summary"], event["description"]) == ("Essay", "Some notes")
    assert event["start"] == {"dateTime": "2027-01-05T17:00:00+02:00"}
    assert event["end"] == {"dateTime": "2027-01-05T18:30:00+02:00"}
    assert event["reminders"]["overrides"] == [{"method": "popup", "minutes": 10}]
    assert google.our_events() == ["2027-01-05T17:00", "2027-01-06T17:00"]
    assert len(google.events["me@example.com"]) == 1  # we never change the user's own events


def test_the_deadline_is_an_event_for_the_whole_day(google, permission):
    add_task(permission, "AAAAA", (israel(5, 17), israel(5, 18)), deadline=10)
    event = google.events["ours@example.com"][-1]
    assert event["summary"] == "Deadline: Essay"
    assert (event["start"], event["end"]) == ({"date": "2027-01-10"}, {"date": "2027-01-11"})
    assert event["reminders"]["overrides"] == []  # it would come in the middle of the night
    # The user is still free on this day. Our calendar counts too when we ask when they are busy
    assert google_account.busy_times(permission)[-1] == (israel(5, 17), israel(5, 18))

    add_task(permission, "AAAAA")  # the task is finished
    assert google.our_deadlines() == []


def test_new_times_replace_the_old_ones_of_the_same_task(google, permission):
    add_task(permission, "AAAAA", (israel(5, 17), israel(5, 18)))
    add_task(permission, "BBBBB", (israel(6, 17), israel(6, 18)))
    add_task(permission, "AAAAA", (israel(7, 17), israel(7, 18)))
    assert google.our_events() == ["2027-01-06T17:00", "2027-01-07T17:00"]
    add_task(permission, "BBBBB")  # the task is finished
    assert google.our_events() == ["2027-01-07T17:00"]


def test_times_that_are_over_stay(google, permission, monkeypatch):
    add_task(permission, "AAAAA", (israel(4, 17), israel(4, 18)), (israel(5, 17), israel(5, 18)))
    monkeypatch.setattr(model, "current_time", lambda: israel(5, 7))
    add_task(permission, "AAAAA", (israel(6, 17), israel(6, 18)))
    assert google.our_events() == ["2027-01-04T17:00", "2027-01-06T17:00"]


def test_we_make_only_one_calendar_even_if_it_gets_another_name(google, permission):
    add_task(permission, "AAAAA", (israel(5, 17), israel(5, 18)))
    google.calendars[-1]["summary"] = "Homework"
    add_task(permission, "BBBBB", (israel(6, 17), israel(6, 18)))
    assert google.requests.count("POST calendars") == 1


def test_the_calendar_startby_of_a_friend_is_not_ours(google, permission):
    google.calendars.append({"id": "a friend", "accessRole": "reader", "summary": "StartBy",
                             "description": config.APP_ADDRESS})
    add_task(permission, "AAAAA", (israel(5, 17), israel(5, 18)))
    assert google.our_events() == ["2027-01-05T17:00"]


def test_the_new_times_count_as_busy_at_once(permission):
    assert len(google_account.busy_times(permission)) == 1
    add_task(permission, "AAAAA", (israel(5, 17), israel(5, 18)))
    assert (israel(5, 17), israel(5, 18)) in google_account.busy_times(permission)


# ---------- If something goes wrong ----------

@pytest.mark.parametrize("asked_before", [False, True])
def test_if_the_user_ends_the_permission_at_google_we_say_so(google, permission, asked_before):
    if asked_before:  # then we still have an access token
        google_account.list_calendars(permission)
    google.permission = None
    with pytest.raises(google_account.SignInEnded, match="sign in again"):
        google_account.busy_times(permission)


@pytest.mark.parametrize("asked_before", [False, True])
def test_if_google_can_not_be_reached_there_is_a_message(google, permission, asked_before):
    if asked_before:
        google_account.list_calendars(permission)
    google.is_reachable = False
    with pytest.raises(model.CalendarError, match="try again in a minute"):
        google_account.busy_times(permission)
    google_account.sign_out(permission)  # this has no answer to wait for, so there is no error


def test_our_log_says_why_google_refused_but_not_who_the_user_is(google, permission, monkeypatch,
                                                                 caplog):
    refusal = {"error": {"message": "me@example.com is too fast",
                         "errors": [{"reason": "rateLimitExceeded"}]}}
    google_account.access_token(permission)
    monkeypatch.setattr(requests, "request", lambda *args, **options: SimpleNamespace(
        status_code=403, json=lambda: refusal))
    with pytest.raises(model.CalendarError, match="try again in a minute"):
        google_account.list_calendars(permission)
    assert "403 rateLimitExceeded" in caplog.text
    assert "me@example.com" not in caplog.text and permission not in caplog.text


def test_after_signing_out_the_permission_is_gone(google, permission):
    google_account.sign_out(permission)
    assert google.permission is None
