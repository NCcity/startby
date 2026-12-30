"""StartBy: how long will it really take, and when do you have to start?

This is the file that starts the app. It only handles the navigation. Run it with:

    python -m streamlit run app.py
"""

import streamlit as st

st.set_page_config(page_title="StartBy", layout="centered")

# Test mode is on when the link ends with ?test=1. We remember it, and add the same ending
# to the links between the screens. So it stays on when the user moves or reloads the page.
if st.query_params.get("test") == "1":
    st.session_state.test_mode = True
st.session_state.setdefault("test_mode", False)
link_ending = {"test": "1"} if st.session_state.test_mode else None

pages = [
    st.Page("views/plan.py", title="Plan a task", default=True),
    st.Page("views/report.py", title="Report time"),
    st.Page("views/insights.py", title="Insights"),
]
current_page = st.navigation(pages, position="hidden")

st.html("<style>.stMainBlockContainer {padding-top: 3rem}</style>")  # less empty space on phones
st.markdown("#### :primary[StartBy]")
with st.container(horizontal=True):
    for page in pages:
        st.page_link(page, query_params=link_ending)

if st.session_state.test_mode:
    st.badge("Test mode", color="gray")

current_page.run()
