"""Small parts that more than one screen uses."""

import streamlit as st

import config
import controller
import model


def get_task_types():
    """The task types. If the sheet is unreachable, use the ones we already have on screen."""
    try:
        with st.spinner("One moment..."):
            st.session_state.task_types = model.load_task_types()
    except model.SheetError as error:
        if "task_types" not in st.session_state:
            st.error(str(error))
            st.stop()
    return st.session_state.task_types


def finished_tasks():
    """The finished tasks that count now, in normal mode or in test mode."""
    return controller.finished_tasks(
        model.load_plans(), model.load_reports(), st.session_state.test_mode)


def current_factor(type_id):
    """The correction factor right now, and how many reports are behind it."""
    start_factors = st.session_state.task_types.set_index("type_id")["start_factor"]
    return controller.correction_factor(
        type_id, finished_tasks(), start_factors[type_id], model.load_notebook_factors())


def source():
    """What we write in the source field of a new row."""
    return config.SOURCE_TEST if st.session_state.test_mode else config.SOURCE_WEB


def choose_task_type(task_types, key):
    """The question about the kind of task."""
    names = task_types.set_index("type_id")["name"]
    st.pills("What kind of task is it?", list(names.index), format_func=names.get, key=key,
             size="large")


def ask_hours(question, key):
    """A question with a number of hours as the answer."""
    st.number_input(question, value=None, step=0.5, format="%g", key=key)


def show_problem(problems, field):
    """The message under a field, if there is a problem with it."""
    if field in problems:
        st.markdown(f":red[{problems[field]}]")


def scroll_to_top():
    """Show the top of the page. On a phone, the answer would otherwise be out of sight."""
    st.html("<script>document.querySelector('.stMain').scrollTo(0, 0)</script>",
            unsafe_allow_javascript=True)


def number(value):
    """A short number: 4 and not 4.0, 5.6 and not 5.5999."""
    return f"{value:.1f}".removesuffix(".0")


def count(amount, word):
    """An amount with its word: 1 hour, 5.6 hours."""
    text = number(amount)
    return f"{text} {word}" if text == "1" else f"{text} {word}s"


def short_hours(amount):
    """Hours for a small space: 5.6 h."""
    return f"{number(amount)} h"


def long_date(day):
    """A date such as Wednesday, January 6."""
    return f"{day:%A, %B} {day.day}"
