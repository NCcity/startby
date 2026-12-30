"""StartBy: how long will it really take, and when do you have to start?

This is the file that starts the app. It only handles the navigation, the language
and test mode. Run it with:

    python -m streamlit run app.py
"""

import sys
from pathlib import Path

import streamlit as st

import config

FOLDER = Path(__file__).parent


def forget_old_files():
    """After an update of the app, forget our old files, so the imports below load the new ones.

    Streamlit does this itself, but only while somebody has the app open. Otherwise it keeps old
    files in memory, and the app breaks because old and new files don't fit together.
    We also forget the answers of the AI, because it may have new instructions now.
    """
    files = [*FOLDER.glob("*.py"), *FOLDER.glob("views/*.py")]
    last_change = max(file.stat().st_mtime for file in files)
    if last_change > config.LOADED_AT:
        for name in ["config", "controller", "model", "views", "views.common", "views.hebrew"]:
            sys.modules.pop(name, None)
        st.cache_data.clear()


forget_old_files()
from views import common
from views.common import say

state = st.session_state

# A link can end with ?test=1 for test mode, ?lang=he for Hebrew, or both. We remember them,
# and the links between the screens carry them too. So they stay on when the page is reloaded.
if "test" in st.query_params:
    state.test_mode = st.query_params["test"] == "1"
if "lang" in st.query_params:
    state.hebrew = st.query_params["lang"] == "he"
state.setdefault("test_mode", False)
state.setdefault("hebrew", False)

# The first task that the user plans starts a calendar.
if "plan_result" in state:
    state.setdefault("calendar_code", state.plan_result["plan_code"])
calendar_address = {"code": state.calendar_code} if "calendar_code" in state else {}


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
current_page = st.navigation(list(pages.values()), position="hidden")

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
    extra = calendar_address if name == "calendar" else {}
    with column.container(key=f"menu_{look}_{name}"):
        st.page_link(page, query_params=common.address(**extra), width="stretch")

if state.test_mode:
    st.badge(say("Test mode"), color="gray")

current_page.run()
