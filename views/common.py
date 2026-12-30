"""Small parts that more than one screen uses."""

from pathlib import Path
from urllib.parse import urlencode

import streamlit as st

import config
import controller
import model
from views import hebrew

PICTURES = Path(__file__).parent.parent / "pictures"
READING = "Reading the assignment, question by question..."  # while we wait for the AI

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

def load_types():
    """Get the task types. If the sheet is unreachable, keep the last ones."""
    try:
        with st.spinner(say("One moment...")):
            state.task_types = model.load_task_types()
    except model.SheetError as error:
        if "task_types" not in state:
            st.error(say(str(error)))
            st.stop()


def type_names():
    """The picture and the name of each task type, in the user's language, by its type_id."""
    names = state.task_types.set_index("type_id")["name"]
    return {type_id: f"{config.TYPE_PICTURES.get(type_id, '')} {say(name)}"
            for type_id, name in names.items()}


def course_names(degree=None):
    """The name of each course by its course_id: of one degree, or of all of them."""
    courses = model.load_courses()
    if degree is not None:
        courses = courses[courses["degree"] == degree]
    names = dict(zip(courses["course_id"], courses["course"]))
    return {config.OTHER_COURSE: say("Another course"), **names}


def task_name(plan):
    """The type and the course of a task, such as 🧮 Problem set, Calculus I."""
    return f"{type_names().get(plan['type_id'], '')}, {course_names().get(plan['course_id'], '')}"


def plans_and_reports():
    """The plans and reports that count now, in normal mode or in test mode."""
    plans = controller.rows_that_count(model.load_plans(), state.test_mode)
    reports = controller.rows_that_count(model.load_reports(), state.test_mode)
    return plans, reports


def finished_tasks():
    """The finished tasks that count now, in normal mode or in test mode."""
    return controller.finished_tasks(model.load_plans(), model.load_reports(), state.test_mode)


def source():
    """What we write in the source field of a new row."""
    return config.SOURCE_TEST if state.test_mode else config.SOURCE_WEB


# ---------- Parts of the forms ----------
# Every field has a key such as plan_course or report_course, so each screen has its own fields.

def choose_course(problems, key):
    """The question about the course. The degree only makes the list of courses shorter."""
    degrees = model.load_courses()["degree"].unique()
    degree = st.selectbox(say("What do you study?"), degrees, index=None, key="degree",
                          placeholder=say("All degrees"), persist_state="session")
    names = course_names(degree)
    st.selectbox(say("Which course is the task for?"), list(names), index=None,
                 format_func=names.get, key=f"{key}_course", placeholder=say("Search for the course"))
    show_problem(problems, "course_id")


def choose_type(problems, key):
    """The question about the kind of task."""
    names = type_names()
    st.pills(say("What kind of task is it?"), list(names), format_func=names.get,
             key=f"{key}_type", size="large")
    show_problem(problems, "type_id")


def give_assignment(problems, key):
    """The place for the assignment: a file, its text, or both."""
    st.file_uploader(say("Upload the assignment as a PDF"), type="pdf", key=f"{key}_file",
                     max_upload_size=config.MAX_FILE_SIZE)
    st.text_area(say("Or paste its text here"), key=f"{key}_text", height=120,
                 max_chars=config.MAX_TEXT_LENGTH)
    show_problem(problems, "assignment")
    st.caption(say("Google's AI reads the assignment, and Google may use it to improve its "
                   "products. We don't save it."))


def ask_hours(question, key):
    """A question with a number of hours as the answer."""
    st.number_input(say(question), value=None, step=0.5, format="%g", key=key)


def save_button(label, waiting, save):
    """The main button of a form. It runs the function save, and then draws the screen again."""
    above = st.empty()
    if st.form_submit_button(say(label), type="primary", width="stretch", size="large"):
        with above.container(key="waiting"):
            st.image(PICTURES / "reading.svg", width=130)
            scroll_to(".st-key-waiting")
            with st.spinner(say(waiting)):
                save()
        st.rerun()


def show_problem(problems, field):
    """The message under a field, if there is a problem with it."""
    if field in problems:
        st.markdown(f":red[{say(problems[field])}]")


def show_error(error):
    """The message when the sheet or the AI did not answer. The form keeps what the user typed."""
    st.error(say(str(error)) + " " + say("Your answers are still here."))
    if state.test_mode and hasattr(error, "reason"):
        st.code(error.reason, language=None, wrap_lines=True)  # what the AI said, for our team


# ---------- A task that the user entered ----------

def task_from_form(key):
    """What the user entered about a task, with the field names of the plans table."""
    return {
        "created_at": model.current_time(),
        "course_id": state[f"{key}_course"],
        "type_id": state[f"{key}_type"],
        "has_assignment": state[f"{key}_file"] is not None or state[f"{key}_text"].strip() != "",
        "source": source(),
    }


def add_estimate(plan, key):
    """Ask the AI about the assignment, and fill in the hours and the correction factor."""
    pdf = state[f"{key}_file"]
    plan["questions"] = model.read_assignment(
        pdf=pdf.getvalue() if pdf else None,
        text=state[f"{key}_text"].strip(),
        about=f"The assignment is: {task_name(plan)}.",
        language="Hebrew" if state.hebrew else "English",
    )
    plan["estimated_hours"] = controller.total_hours(plan["questions"])

    start_factors = state.task_types.set_index("type_id")["start_factor"]
    plan["factor_used"], plan["report_count"] = controller.correction_factor(
        plan, finished_tasks(), start_factors[plan["type_id"]], model.load_notebook_factors())


# ---------- The look: style.css uses the keys of these parts ----------

def banner(picture, title):
    """The top of a screen: its title next to our clock. Every picture has its own colour."""
    with st.container(key=f"banner_{picture}"):
        left, right = st.columns([2, 1], wrap=False, vertical_alignment="center")
        left.title(title)
        right.image(PICTURES / f"{picture}.svg")


def card(name):
    """A white card around a part of a screen. Every card on a screen needs its own name."""
    return st.container(key=f"card_{name}")


def show_hours(hours_by_name):
    """Numbers of hours next to each other, each with its name above it."""
    columns = st.columns(len(hours_by_name), wrap=False)
    for column, (name, hours) in zip(columns, hours_by_name.items()):
        column.metric(say(name), say("{hours} h", hours=number(hours)), height="stretch")


def scroll_to(part):
    """Scroll to a part of the page. On a phone, it would otherwise be out of sight."""
    st.html(f"<script>document.querySelector('{part}').scrollIntoView({{block: 'center'}})</script>",
            unsafe_allow_javascript=True)


# ---------- The user's own calendar ----------

def calendar_buttons(plan):
    """Two buttons that put the work days of a task in Google Calendar or Apple Calendar."""
    hours = controller.work_period(plan)["hours_each_day"]
    title = say("{task}: {hours} a day", task=task_name(plan), hours=count(hours, "hour"))
    report_link = f"{config.APP_ADDRESS}/report?{urlencode(address(code=plan['plan_code']))}"
    notes = "\n".join([
        say("Deadline: {date}. Plan code: {code}",
            date=long_date(plan["deadline"]), code=plan["plan_code"]),
        say("When you finish, tell us how long it took: {link}", link=report_link),
    ])

    icon = ":material/calendar_add_on:"
    with st.container(horizontal=True, gap="xsmall"):
        st.link_button("Google Calendar", controller.google_calendar_link(plan, title, notes),
                       icon=icon)
        st.download_button("Apple Calendar", controller.calendar_file(plan, title, notes),
                           file_name=f"startby-{plan['plan_code']}.ics", mime="text/calendar",
                           icon=icon, key=f"file_{plan['plan_code']}", on_click="ignore")
