"""What StartBy remembers on this phone or computer, so nobody needs a login.

It is a dictionary with the user's courses, the code of their tasks and when they work on them,
and the links of their calendars. The user's own browser keeps it from visit to visit, and none of
it goes to our Google Sheet.
"""

import json

import streamlit as st

state = st.session_state

# A small part of the page that shows nothing. If Python gives it something to save, the browser
# keeps it. If not, it tells Python what the browser kept the last time.
SCRIPT = """
export default function({ data, setStateValue }) {
    if (data.save) localStorage.setItem(data.name, data.save);
    else setStateValue("kept", localStorage.getItem(data.name) ?? "{}");
}
"""
browser = st.components.v2.component("memory", js=SCRIPT)


def load():
    """Exchange news with the browser. app.py does this at the start of every run."""
    state.setdefault("memory", {})
    loaded = state.get("memory_is_loaded", False)
    name = "startby_test" if state.test_mode else "startby"  # test mode has its own memory
    answer = browser(key="memory_of_the_browser", on_kept_change=lambda: None,
                     data={"name": name, "save": json.dumps(state.memory) if loaded else None})
    if not loaded and answer.kept is not None:
        state.memory = {**json.loads(answer.kept), **state.memory}
        state.memory_is_loaded = True


def recall(name):
    """What we remember under this name, or None."""
    return state.memory.get(name)


def remember(name, value):
    """Remember this from now on. The browser gets it at the start of the next run."""
    state.memory = {**state.memory, name: value}
