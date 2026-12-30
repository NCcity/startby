"""A pretend Google Calendar for the tests, so they never touch a real one."""

from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import requests

import config
import google_account


class PretendGoogle:
    """Works like the parts of Google that we use, but only in memory.

    It has one user, with a shift from 12:00 to 19:00 on January 4. In world time that is two hours
    earlier. The user can sign in with a code that starts with "yes". Every code works only once.
    """

    def __init__(self):
        self.allowed = set(config.GOOGLE_SCOPES)  # the boxes that the user ticks in Google's window
        self.our_address = config.APP_ADDRESS  # what Google wants to hear when we bring a code
        self.permission = None  # the refresh token, after the user signed in
        self.used_codes = set()
        self.is_reachable = True
        self.calendars = [{"id": "me@example.com", "accessRole": "owner", "primary": True}]
        self.events = {"me@example.com": [make_event("2027-01-04T10:00:00Z", "2027-01-04T17:00:00Z")]}
        self.requests = []  # what we asked, such as "POST freeBusy"
        self.tokens_given = 0

    def connect(self, monkeypatch):
        """From now on, our app talks to this Google."""
        monkeypatch.setattr(google_account, "our_client", lambda: {
            "client_id": "our-id", "client_secret": "our-secret"})
        monkeypatch.setattr(requests, "post", self.post)
        monkeypatch.setattr(requests, "request", self.request)
        google_account.sign_in.clear()
        google_account.access_token.clear()
        google_account.busy_times.clear()

    def post(self, address, data, timeout):
        """The part of Google that gives us tokens, and the one that ends a permission."""
        self.check_connection()
        if address == google_account.END_PERMISSION:
            self.permission = None
            return answer({})
        if data["client_secret"] != "our-secret":
            return answer({"error": "invalid_client"}, 401)
        if data["grant_type"] == "authorization_code":
            if data["redirect_uri"] != self.our_address:
                return answer({"error": "redirect_uri_mismatch"}, 400)
            if data["code"] in self.used_codes or not data["code"].startswith("yes"):
                return answer({"error": "invalid_grant"}, 400)
            self.used_codes.add(data["code"])
            self.permission = "a-permission"
            self.tokens_given += 1
            return answer({"refresh_token": self.permission, "access_token": "access",
                           "scope": " ".join(sorted(self.allowed))})
        if data["refresh_token"] != self.permission:
            return answer({"error": "invalid_grant"}, 400)
        self.tokens_given += 1
        return answer({"access_token": "access"})

    def request(self, method, address, headers, timeout, params=None, json=None):
        """Google Calendar."""
        self.check_connection()
        path = address.removeprefix(google_account.CALENDARS + "/").replace("%40", "@")
        self.requests.append(f"{method} {path}")
        if self.permission is None or headers != {"Authorization": "Bearer access"}:
            return answer({"error": {"errors": [{"reason": "authError"}]}}, 401)

        if path == "users/me/calendarList":
            return answer({"items": self.calendars})
        if path == "calendars":
            calendar = {**json, "id": "ours@example.com", "accessRole": "owner", "selected": True}
            self.calendars.append(calendar)
            self.events[calendar["id"]] = []
            return answer(calendar)
        if path == "freeBusy":
            if len(json["items"]) > 50:
                return answer({"error": {"errors": [{"reason": "tooManyCalendarsRequested"}]}}, 400)
            return answer({"calendars": {
                item["id"]: {"busy": self.busy(item["id"], json["timeMin"], json["timeMax"])}
                for item in json["items"]}})

        _, calendar_id, _, *event_id = path.split("/")
        events = self.events[calendar_id]
        if method == "POST":
            events.append({**json, "id": f"event{len(self.requests)}"})
            return answer(events[-1])
        if method == "DELETE":
            events[:] = [event for event in events if event["id"] != event_id[0]]
            return SimpleNamespace(status_code=204, content=b"")
        plan_code = params["privateExtendedProperty"].removeprefix("plan_code=")
        return answer({"items": [
            event for event in events
            if event["extendedProperties"]["private"]["plan_code"] == plan_code
            and moment(event["end"]) > datetime.fromisoformat(params["timeMin"])]})

    def busy(self, calendar_id, first, last):
        """When the user is busy in this calendar, from the first moment to the last one."""
        first, last = datetime.fromisoformat(first), datetime.fromisoformat(last)
        return [{"start": moment(event["start"]).isoformat(), "end": moment(event["end"]).isoformat()}
                for event in self.events[calendar_id]
                if moment(event["start"]) < last and moment(event["end"]) > first
                and event.get("transparency") != "transparent"]

    def check_connection(self):
        if not self.is_reachable:
            raise requests.ConnectionError("no internet")

    def our_events(self):
        """The start of the work times in the calendar StartBy, such as 2027-01-05T17:00."""
        return sorted(event["start"]["dateTime"][:16]
                      for event in self.events.get("ours@example.com", [])
                      if "dateTime" in event["start"])

    def our_deadlines(self):
        """The days with a deadline in the calendar StartBy, such as 2027-01-20."""
        return sorted(event["start"]["date"] for event in self.events.get("ours@example.com", [])
                      if "date" in event["start"])


def answer(content, status=200):
    """An answer the way the package requests gives it to us."""
    return SimpleNamespace(status_code=status, content=b"...", json=lambda: content)


def make_event(start, end, **fields):
    """An event the way Google describes it."""
    return {"start": {"dateTime": start}, "end": {"dateTime": end}, **fields}


def moment(when):
    """The start or the end of an event as a time. A day without a time begins at midnight."""
    if "date" in when:
        return datetime.fromisoformat(when["date"]).replace(tzinfo=ZoneInfo(config.TIMEZONE))
    return datetime.fromisoformat(when["dateTime"])
