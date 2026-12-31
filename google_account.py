"""MODEL: the user's own Google Calendar, for users who sign in with Google.

Google asks the user in its own window, and gives us a code. For the code we get a refresh token:
the permission of this user. Their own browser remembers it, so they sign in only once, and we never
save it. Outside of our app it is useless, because Google also asks for the secret of our app.

For the requests we need an access token too. Google gives us one for the refresh token, and it
works for an hour.
"""

import logging
import threading
from datetime import datetime, timedelta
from urllib.parse import quote

import requests
import streamlit as st

import config
import model

TOKENS = "https://oauth2.googleapis.com/token"
END_PERMISSION = "https://oauth2.googleapis.com/revoke"
CALENDARS = "https://www.googleapis.com/calendar/v3"

NO_ANSWER = "We can't reach Google Calendar right now. Please try again in a minute."
ENDED = "The sign-in with Google has ended. Please sign in again."
BOXES = "StartBy needs every box in Google's window. Please sign in again, and tick them all."


class SignInEnded(model.CalendarError):
    """The permission does not work any more, for example because the user ended it at Google."""


# ---------- The permission ----------

def our_client():
    """The ID and the secret of our app at Google, or None if they are not in our secrets."""
    if not st.secrets.load_if_toml_exists() or "google_sign_in" not in st.secrets:
        return None
    return {name: value.strip() for name, value in st.secrets["google_sign_in"].items()}


def ask_for_token(**question):
    """Ask Google for a token. The answer is a dictionary with the token or with an error."""
    try:
        answer = requests.post(TOKENS, data={**question, **our_client()},
                               timeout=config.WAIT_SECONDS).json()
    except requests.RequestException as error:
        answer = {"error": type(error).__name__}
    if "error" in answer:
        logging.warning("Google gave us no token: %s", answer["error"])
    return answer


@st.cache_data(ttl=config.CACHE_SECONDS, show_spinner=False)
def sign_in(code):
    """The refresh token for the code from Google's window.

    Google accepts every code only once, but our button may send it twice. So we remember the
    answer for a minute.
    """
    # Google wants to hear where the code came from: from the address of our app. Some apps have
    # to say postmessage instead, so we try that too.
    for address in [config.APP_ADDRESS, "postmessage"]:
        token = ask_for_token(grant_type="authorization_code", code=code, redirect_uri=address)
        if token.get("error") != "redirect_uri_mismatch":
            break
    if "refresh_token" not in token:
        raise model.CalendarError(NO_ANSWER)
    if not set(config.GOOGLE_SCOPES) <= set(token["scope"].split()):
        raise model.CalendarError(BOXES)
    return token["refresh_token"]


@st.cache_data(ttl=config.ACCESS_SECONDS, show_spinner=False)
def access_token(refresh_token):
    """The access token for our requests. We remember it for a while."""
    token = ask_for_token(grant_type="refresh_token", refresh_token=refresh_token)
    if token.get("error") == "invalid_grant":
        raise SignInEnded(ENDED)
    if "access_token" not in token:
        raise model.CalendarError(NO_ANSWER)
    return token["access_token"]


def sign_out(refresh_token):
    """End the permission. The user can also do that in their Google account."""
    try:
        requests.post(END_PERMISSION, data={"token": refresh_token}, timeout=config.WAIT_SECONDS)
    except requests.RequestException as error:
        logging.warning("Could not end a permission: %s", type(error).__name__)


# ---------- Reading the user's calendars ----------

def ask_calendar(refresh_token, method, path, **content):
    """Send a request to Google Calendar. Returns its answer."""
    access = {"Authorization": f"Bearer {access_token(refresh_token)}"}
    try:
        answer = requests.request(method, f"{CALENDARS}/{path}", headers=access,
                                  timeout=config.WAIT_SECONDS, **content)
    except requests.RequestException as error:
        logging.warning("Google Calendar did not answer: %s", type(error).__name__)
        raise model.CalendarError(NO_ANSWER) from None
    if answer.status_code == 401:  # the user ended the permission less than an hour ago
        raise SignInEnded(ENDED)
    if answer.status_code >= 400:
        logging.warning("Google Calendar refused a request: %s", reason(answer))
        raise model.CalendarError(NO_ANSWER)
    return answer.json() if answer.content else {}


def reason(answer):
    """Why Google refused, such as 403 rateLimitExceeded. Its whole text could name the user."""
    try:
        return f"{answer.status_code} {answer.json()['error']['errors'][0]['reason']}"
    except (ValueError, LookupError, TypeError):
        return answer.status_code


def list_calendars(refresh_token):
    """All the calendars in the user's Google Calendar."""
    return ask_calendar(refresh_token, "GET", "users/me/calendarList",
                        params={"maxResults": 250})["items"]


@st.cache_data(ttl=config.CALENDAR_CACHE_SECONDS, show_spinner=False)
def busy_times(refresh_token):
    """When the user is busy: the start and the end of everything in their calendars.

    We look at their main calendar, and at the others that have a tick in Google Calendar. Google
    does not tell us what the events are about.
    """
    calendars = [{"id": calendar["id"]} for calendar in list_calendars(refresh_token)
                 if calendar.get("primary") or calendar.get("selected")]
    today = model.current_time().replace(hour=0, minute=0, second=0)
    events = []
    for number_of_days in range(0, config.LOOK_AHEAD_DAYS, config.BUSY_DAYS):
        first_day = today + timedelta(days=number_of_days)
        answer = ask_calendar(refresh_token, "POST", "freeBusy", json={
            "timeMin": first_day.isoformat(),
            "timeMax": (first_day + timedelta(days=config.BUSY_DAYS)).isoformat(),
            "items": calendars[:config.MAX_CALENDARS],
        })
        for calendar in answer["calendars"].values():
            events += [(to_time(busy["start"]), to_time(busy["end"]))
                       for busy in calendar.get("busy", [])]
    return events


def to_time(text):
    """A time from Google, such as 2027-01-04T15:00:00Z, in Israel time."""
    return model.israel_time(datetime.fromisoformat(text))


# ---------- Our own calendar in the user's Google Calendar ----------

@st.cache_resource(show_spinner=False)
def one_at_a_time(refresh_token):
    """A lock for each user. Without it, two quick clicks could both add the same events."""
    return threading.Lock()


def our_calendar(refresh_token):
    """The ID of the calendar StartBy. If the user does not have it yet, we make it.

    We know it by our address in its description, so the user may give it another name.
    """
    for calendar in list_calendars(refresh_token):
        is_ours = config.APP_ADDRESS in calendar.get("description", "")
        if is_ours and calendar["accessRole"] == "owner":
            return calendar["id"]
    calendar = ask_calendar(refresh_token, "POST", "calendars", json={
        "summary": config.GOOGLE_CALENDAR,
        "description": config.APP_ADDRESS,
        "timeZone": config.TIMEZONE,
    })
    return calendar["id"]


def replace_events(refresh_token, plan_code, events, notes):
    """Put the events of a task in our calendar, in place of its old ones.

    Every event carries the plan code, and so we find the old ones. The ones that are over stay.
    """
    path = f"calendars/{quote(our_calendar(refresh_token))}/events"
    old_events = ask_calendar(refresh_token, "GET", path, params={
        "privateExtendedProperty": f"plan_code={plan_code}",
        "timeMin": model.current_time().isoformat(),
        "maxResults": 250,
    })["items"]
    for event in old_events:
        ask_calendar(refresh_token, "DELETE", f"{path}/{event['id']}")
    for event in events:
        ask_calendar(refresh_token, "POST", path, json=for_google(event, plan_code, notes))
    busy_times.clear(refresh_token)  # so the next time we ask Google again


def for_google(event, plan_code, notes):
    """An event the way Google wants it. A deadline lasts all day, but it leaves the user free."""
    time = "date" if event["all_day"] else "dateTime"
    reminder = {"method": "popup", "minutes": config.REMINDER_MINUTES}
    return {
        "summary": event["title"],
        "description": notes,
        "start": {time: event["start"].isoformat()},
        "end": {time: event["end"].isoformat()},
        "transparency": "transparent" if event["all_day"] else "opaque",
        "reminders": {"useDefault": False, "overrides": [] if event["all_day"] else [reminder]},
        "extendedProperties": {"private": {"plan_code": plan_code}},
    }
