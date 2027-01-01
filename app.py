"""StartBy: how long will it really take, and when do you have to start?

This is the file that starts the app. It only handles the navigation, the language
and test mode. Run it with:

    python -m streamlit run app.py
"""

import sys
import time
from pathlib import Path

import streamlit as st

FOLDER = Path(__file__).parent
OUR_FILES = {file.stem: file for file in FOLDER.glob("*.py")}
OUR_FILES |= {f"views.{file.stem}": file for file in FOLDER.glob("views/*.py")}


def is_old(name):
    """Does this file still use an older config? Then it was loaded before the last update."""
    return getattr(sys.modules.get(name), "config", config) is not config


def forget_old_files():
    """After an update of the app, forget our old files, so the imports below load the new ones.

    Streamlit does this itself, but not always. It keeps old files in memory while nobody has the
    app open, and it can miss a file that is new. Then the app breaks, because old and new files
    don't fit together.
    """
    last_change = max(file.stat().st_mtime for file in OUR_FILES.values())
    if last_change > config.LOADED_AT or any(is_old(name) for name in OUR_FILES):
        for name in ["views", *OUR_FILES]:
            sys.modules.pop(name, None)


def start_again(error):
    """While an update arrives, Streamlit can forget a file that we are just loading.

    Then Python raises a KeyError with the name of this file, so we wait a moment and start again.
    Any other KeyError is a mistake in our code.
    """
    if error.args[0] not in ["views", *OUR_FILES]:
        raise error
    time.sleep(1)
    st.rerun()


try:
    import config
    forget_old_files()
    from views import common, memory
    from views.common import say
except KeyError as error:
    start_again(error)

state = st.session_state

# A link can end with ?test=1 for test mode, ?lang=he for Hebrew, or both. We remember them,
# and the links between the screens carry them too. So they stay on when the page is reloaded.
if "test" in st.query_params:
    state.test_mode = st.query_params["test"] == "1"
if "lang" in st.query_params:
    state.hebrew = st.query_params["lang"] == "he"
state.setdefault("test_mode", False)
state.setdefault("hebrew", False)


def change_language():
    state.hebrew = not state.hebrew
    st.query_params["lang"] = "he" if state.hebrew else "en"


st.set_page_config(page_title="StartBy", page_icon=str(common.PICTURES / "logo.svg"),
                   layout="centered")
pages = {
    "plan": st.Page("views/plan.py", title=say("Plan a task"), icon="✏️", default=True),
    "report": st.Page("views/report.py", title=say("Report time"), icon="⏱️"),
    "calendar": st.Page("views/my_calendar.py", title=say("Calendar"), icon="📅",
                        url_path="calendar"),
    "insights": st.Page("views/insights.py", title=say("Insights"), icon="📊"),
}
extension = st.Page("views/extension.py", title=say("StartBy for Moodle"), icon="🧩")
privacy = st.Page("views/privacy.py", title=say("Privacy and terms"), icon="🔒")
current_page = st.navigation([*pages.values(), extension, privacy], position="hidden")

# This comes after the line above, because the browser answers at once. If it did not know our
# screens by then, a link to another screen would open the first one.
memory.load()
memory.save("start")

st.html(FOLDER / "views" / "style.css")
if state.hebrew:
    st.html(FOLDER / "views" / "hebrew.css")  # turns the screens from right to left

with st.container(key="top", horizontal=True, vertical_alignment="center"):
    st.image(common.PICTURES / "logo.svg", width=44)
    st.markdown("### StartBy")
    st.button("English" if state.hebrew else "עברית", on_click=change_language)

# The menu: a coloured tile for each screen. The tile of the current screen is filled.
for column, (name, page) in zip(st.columns(4, gap="xsmall", wrap=False), pages.items()):
    look = "on" if page == current_page else "off"
    with column.container(key=f"menu_{look}_{name}"):
        st.page_link(page, query_params=common.address(), width="stretch")

if state.test_mode:
    st.badge(say("Test mode"), color="gray")

if current_page.url_path != state.get("screen"):  # the user has just come to this screen
    state.screen = current_page.url_path
    state.problems, state.error = {}, None  # they were about the last press on a button

try:
    current_page.run()
except KeyError as error:
    start_again(error)
for page in [extension, privacy]:
    st.page_link(page, query_params=common.address())
memory.save("end")
state.saving = None  # we only get here if nothing is left to save
