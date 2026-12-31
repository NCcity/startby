"""What StartBy remembers on this phone or computer, so nobody needs a login.

It is a dictionary with the user's courses, the code of their tasks and when they work on them,
and the links of their calendars. The user's own browser keeps it from visit to visit, and none of
it goes to our Google Sheet.
"""

import random

import streamlit as st

state = st.session_state

# A small part of the page that shows nothing. If Python gives it news, the browser keeps them
# with what it already has. If not, it tells Python what the browser keeps.
SCRIPT = """
let visit;  // the number of the visit that knows it already
let known;  // what this tab read or wrote the last time
let tell = () => {};

// StartBy may have remembered something new in another tab, so we look when the user comes back
document.addEventListener("visibilitychange", () => tell());
window.addEventListener("focus", () => tell());

export default function({ data, setStateValue }) {
    const read = () => {
        try { return localStorage.getItem(data.name) ?? "{}"; }
        catch { return "{}"; }  // this user does not let their browser keep anything
    };
    if (data.news) {
        known = JSON.stringify({ ...JSON.parse(read()), ...data.news });
        try { localStorage.setItem(data.name, known); } catch {}
        return;
    }
    tell = () => {
        if (visit === data.visit && known === read()) return;
        visit = data.visit;
        known = read();
        setStateValue("answer", { visit, memory: JSON.parse(known) });
    };
    tell();
}
"""
browser = st.components.v2.component("memory", js=SCRIPT)


def place():
    """The name under which the browser keeps everything. Test mode has its own memory."""
    return "startby_test" if state.test_mode else "startby"


def load():
    """Get what the browser keeps. app.py does this at the start of every run."""
    state.setdefault("memory", {})
    state.setdefault("news", {})  # what changed during this visit
    state.setdefault("memory_is_loaded", False)
    state.setdefault("visit", random.randrange(10**9))  # a number, to know this visit again
    with st.container(key="memory_load"):
        answer = browser(key="load", data={"name": place(), "visit": state.visit},
                         on_answer_change=lambda: None).answer

    # After a long break, the page is still open but the visit is new. Then the browser first
    # repeats its last answer to the old visit, and we wait for the next one.
    if answer is None or answer["visit"] != state.visit or answer == state.get("last_answer"):
        return
    if state.memory_is_loaded:
        state.news = {}  # another tab changed something after us, so our own news are old
    state.memory = {**answer["memory"], **state.news}
    state.memory_is_loaded = True
    state.last_answer = answer


def save(moment):
    """Give the browser the news of this visit. The moment is start or end.

    app.py does this twice in every run: at the end, and at the start, because what comes after
    it can take a while. So nothing gets lost if the user closes the app in the meantime.
    """
    with st.container(key=f"memory_{moment}"):
        if state.news:
            browser(key=moment, data={"name": place(), "news": state.news})


def recall(name):
    """What we remember under this name, or None."""
    return state.memory.get(name)


def remember(name, value):
    """Remember this from now on."""
    state.memory = {**state.memory, name: value}
    state.news = {**state.news, name: value}
