"""What StartBy remembers on this phone or computer, so nobody needs a login.

It is a dictionary with the user's courses, the code of their tasks and when they work on them,
and the links of their calendars. The user's own browser keeps it from visit to visit, and none of
it goes to our Google Sheet.
"""

import json

import streamlit as st

state = st.session_state

# A small part of the page that shows nothing. If Python gives it news, the browser keeps them
# with what it already has. If not, it tells Python what the browser kept the last time.
SCRIPT = """
export default function({ data, setStateValue }) {
    const kept = localStorage.getItem(data.name) ?? "{}";
    if (data.news)
        localStorage.setItem(data.name, JSON.stringify({ ...JSON.parse(kept), ...data.news }));
    else setStateValue("kept", kept);
}
"""
browser = st.components.v2.component("memory", js=SCRIPT)


def place():
    """The name under which the browser keeps everything. Test mode has its own memory."""
    return "startby_test" if state.test_mode else "startby"


def load():
    """Get what the browser kept the last time. app.py does this at the start of every run."""
    state.setdefault("memory", {})
    state.setdefault("news", {})  # what changed during this visit
    state.setdefault("memory_is_loaded", False)
    with st.container(key="memory_load"):
        if not state.memory_is_loaded:
            answer = browser(key="load", data={"name": place()}, on_kept_change=lambda: None)
            if answer.kept is not None:
                state.memory = {**json.loads(answer.kept), **state.memory}
                state.memory_is_loaded = True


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
