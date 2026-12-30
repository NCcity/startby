"""Small parts that more than one screen uses."""

import streamlit as st

import config
import controller
import model
from views import hebrew

state = st.session_state


# ---------- Two languages ----------

def say(text, **values):
    """The text in the user's language. The values replace the names in {} brackets."""
    if state.hebrew:
        text = hebrew.TEXTS.get(text, text)
    return text.format(**values)


def number(value):
    """A short number: 4 and not 4.0, 5.6 and not 5.5999."""
    return f"{value:.1f}".removesuffix(".0")


def count(amount, word):
    """An amount with its word: 1 hour, 5.6 hours."""
    text = number(amount)
    if state.hebrew:
        one, two, many = hebrew.WORDS[word]
        return {"1": one, "2": two}.get(text, f"{text} {many}")
    return f"{text} {word}" if text == "1" else f"{text} {word}s"


def short_hours(amount):
    """Hours for a small space: 5.6 h."""
    return say("{hours} h", hours=number(amount))


def long_date(day):
    """A date such as Wednesday, January 6."""
    if state.hebrew:
        return f"יום {hebrew.DAYS[day.isoweekday() % 7]}, {day.day} ב{hebrew.MONTHS[day.month - 1]}"
    return f"{day:%A, %B} {day.day}"


def day_names():
    """The names of the days for the top of the calendar, from Sunday."""
    if state.hebrew:
        return hebrew.DAYS
    return ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]


def letter(number):
    """The letter that marks a task in the calendar: A for the first one, then B, C and so on."""
    letters = hebrew.LETTERS if state.hebrew else "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    return letters[number % len(letters)]


def address(**extra):
    """What a link to another screen carries, so test mode and the language stay on."""
    parts = dict(extra)
    if state.test_mode:
        parts["test"] = "1"
    if state.hebrew:
        parts["lang"] = "he"
    return parts


# ---------- Data for the screens ----------

def load_lists():
    """Get the task types and the subjects. If the sheet is unreachable, keep the last ones."""
    try:
        with st.spinner(say("One moment...")):
            state.task_types = model.load_task_types()
            state.subjects = model.load_subjects()
    except model.SheetError as error:
        if "subjects" not in state:
            st.error(say(str(error)))
            st.stop()


def type_names():
    """The name of each task type, in the user's language, by its type_id."""
    names = state.task_types.set_index("type_id")["name"]
    return {type_id: say(name) for type_id, name in names.items()}


def subject_names():
    """The name of each subject, in the user's language, by its subject_id."""
    names = state.subjects.set_index("subject_id")["name"]
    return {subject_id: say(name) for subject_id, name in names.items()}


def plans_and_reports():
    """The plans and reports that count now, in normal mode or in test mode."""
    plans = controller.rows_that_count(model.load_plans(), state.test_mode)
    reports = controller.rows_that_count(model.load_reports(), state.test_mode)
    return plans, reports


def finished_tasks():
    """The finished tasks that count now, in normal mode or in test mode."""
    return controller.finished_tasks(model.load_plans(), model.load_reports(), state.test_mode)


def current_factor(plan):
    """The correction factor for this plan right now, and how many reports are behind it."""
    start_factors = state.task_types.set_index("type_id")["start_factor"]
    return controller.correction_factor(
        plan, finished_tasks(), start_factors[plan["type_id"]], model.load_notebook_factors())


def source():
    """What we write in the source field of a new row."""
    return config.SOURCE_TEST if state.test_mode else config.SOURCE_WEB


# ---------- Parts of the forms ----------

def choose_type_and_subject(problems, key):
    """The questions about the kind of task and its subject."""
    types, subjects = type_names(), subject_names()
    st.pills(say("What kind of task is it?"), list(types), format_func=types.get,
             key=f"{key}_type", size="large")
    show_problem(problems, "type_id")
    st.pills(say("What subject is it?"), list(subjects), format_func=subjects.get,
             key=f"{key}_subject", size="large")
    show_problem(problems, "subject_id")


def ask_hours(question, key):
    """A question with a number of hours as the answer."""
    st.number_input(say(question), value=None, step=0.5, format="%g", key=key)


def save_button(label, save):
    """The main button of a form. It runs the function save, and then draws the screen again."""
    if st.form_submit_button(say(label), type="primary", width="stretch", size="large"):
        with st.spinner(say("One moment...")):
            save()
        st.rerun()


def show_problem(problems, field):
    """The message under a field, if there is a problem with it."""
    if field in problems:
        st.markdown(f":red[{say(problems[field])}]")


def scroll_to_top():
    """Show the top of the page. On a phone, the answer would otherwise be out of sight."""
    st.html("<script>document.querySelector('.stMain').scrollTo(0, 0)</script>",
            unsafe_allow_javascript=True)
