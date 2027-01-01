"""Small parts that more than one screen uses."""

from pathlib import Path

import streamlit as st

import config
import controller
import model
from views import hebrew, memory

PICTURES = Path(__file__).parent.parent / "pictures"
READING = "Reading the assignment, question by question..."  # while we wait for the AI
SEARCH = "search"  # the answer to the question about the course if it is not one of my courses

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


def courses_in_my_language():
    """On an English screen the English degrees and courses, on a Hebrew one the Hebrew ones."""
    courses = model.load_courses()
    return courses[courses["language"] == ("he" if state.hebrew else "en")]


def course_names(courses=None):
    """The name of each course in this table by its course_id. Without a table, of all courses."""
    if courses is None:
        courses = model.load_courses()
    names = dict(zip(courses["course_id"], courses["course"]))
    return {config.OTHER_COURSE: say("Another course"), **names}


def task_name(plan):
    """The type and the course of a task, such as 🧮 Problem set, Calculus I."""
    return f"{type_names().get(plan['type_id'], '')}, {course_names().get(plan['course_id'], '')}"


def deadline_of(task):
    """The deadline of a task, such as Sunday, January 10. If we know the hour, it is there too."""
    day = long_date(task["deadline"])
    return f"{day}, {task['due_time']}" if task.get("due_time") else day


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

def choose_degree(key):
    """The question about the degree. The answer is a table with the courses to choose from."""
    courses = courses_in_my_language()
    degree = st.selectbox(say("What do you study?"), courses["degree"].unique(), index=None,
                          key=key, placeholder=say("All degrees"), persist_state="session")
    return courses if degree is None else courses[courses["degree"] == degree]


def choose_course(check, key):
    """The question about the course: a button for each of my courses, or a search in all of them."""
    question = say("Which course is the task for?")
    names = course_names(courses_in_my_language())
    my_courses = my_courses_in(names)

    with st.container():  # one part of the page, so the list below stays open when it changes
        choice = SEARCH
        if my_courses:
            buttons = {**{course: names[course] for course in my_courses},
                       SEARCH: say("Another course")}
            choice = st.pills(question, list(buttons), format_func=buttons.get,
                              key=f"{key}_my_course", size="large")
        if choice == SEARCH:
            names = course_names(choose_degree("degree"))
            st.selectbox(question, list(names), index=None, format_func=names.get,
                         key=f"{key}_course", placeholder=say("Search for the course"))
        show_problem(check, "course_id")

    with st.expander(say("My courses this semester"), icon="⭐"):
        choose_my_courses(my_courses)


def my_courses_in(names):
    """My courses this semester, but only the ones in this list."""
    return [course for course in memory.recall("courses") or [] if course in names]


def choose_my_courses(my_courses):
    """The list of my courses. We remember every change at once."""
    of_degree = choose_degree("my_degree")["course_id"]
    options = dict.fromkeys([*my_courses, *of_degree])  # has every course only once
    state.my_courses = my_courses
    st.multiselect(say("Which courses do you take now?"), list(options),
                   format_func=course_names().get, key="my_courses", select_all=False,
                   placeholder=say("Search for the course"), on_change=remember_my_courses)
    st.caption(say("This phone or computer remembers them. Then you choose a course with one tap."))


def remember_my_courses():
    """Runs when the user changes the list. My courses in the other language stay as they are."""
    names = course_names(courses_in_my_language())
    others = [course for course in memory.recall("courses") or [] if course not in names]
    memory.remember("courses", others + state.my_courses)


def fill_in_course(course, key):
    """Choose a course in the form, as if the user did it. None means no course."""
    my_courses = my_courses_in(course_names(courses_in_my_language()))
    if my_courses:
        state[f"{key}_my_course"] = course if course in [None, *my_courses] else SEARCH
    state[f"{key}_course"] = course
    state.degree = None  # the list of one degree may not have this course


def chosen_course(key):
    """The course of a task: one of my courses, or the one from the search."""
    choice = state.get(f"{key}_my_course", SEARCH)
    return state.get(f"{key}_course") if choice == SEARCH else choice


def choose_type(check, key):
    """The question about the kind of task."""
    names = type_names()
    st.pills(say("What kind of task is it?"), list(names), format_func=names.get,
             key=f"{key}_type", size="large")
    show_problem(check, "type_id")


def give_assignment(check, key, on_change="rerun"):
    """The place for the assignment: pictures, a PDF or its text.

    A phone offers its camera here, because we accept pictures. on_change can be a function that
    runs when the user gives us something new.
    """
    st.file_uploader(say("Take a picture of every page, or upload the assignment as a PDF"),
                     type=config.FILE_TYPES, accept_multiple_files=True, key=f"{key}_files",
                     max_upload_size=config.MAX_FILE_SIZE, on_change=on_change)
    st.text_area(say("Or paste its text here"), key=f"{key}_text", height=100,
                 max_chars=config.MAX_TEXT_LENGTH, on_change=on_change)
    show_problem(check, "assignment")
    st.caption(say("Google's AI reads the assignment, and Google may use it to improve its "
                   "products, so keep names and faces out of the pictures. We don't save it."))


def ask_hours(question, key):
    """A question with a number of hours as the answer."""
    st.number_input(say(question), value=None, step=0.5, format="%g", key=key)


def save_button(form, label, waiting, save):
    """The main button of a form. It runs the function save, and then draws the screen again. If the
    sheet or the AI did not answer, a message below it says so.

    When a phone loses the connection, Streamlit stops in the middle. So we remember that we are
    saving this form, and go on when the phone is back. app.py forgets it if the user leaves.
    """
    above = st.empty()
    if st.button(say(label), type="primary", width="stretch", size="large"):
        state.saving = form
    if state.get("saving") == form:
        with above.container(key="waiting"):
            st.image(PICTURES / "reading.svg", width=130)
            scroll_to(".st-key-waiting")
            with st.spinner(say(waiting)):
                save()
        state.saving = None
        state.has_tried = True
        st.rerun()
    if state.pop("has_tried", False):
        with above:
            scroll_to("[class*=st-key-problem]")  # the first thing that is missing
    if state.error:
        show_error(state.error)


def show_problem(check, field):
    """The message under a field that was missing or wrong at the last press on the button.

    check is the function that finds the problems in the form. When the user has solved this one, a
    ✓ takes the place of the message. So the button does not move just when the user presses it.
    """
    if field not in state.problems:
        return
    if field in check():
        with st.container(key=f"problem_{field}"):  # save_button looks for this name
            st.markdown(f":red[{say(state.problems[field])}]")
    else:
        with st.container(key=f"solved_{field}"):
            st.markdown(":green[✓]")


def show_error(error):
    """The message when the sheet or the AI did not answer. The form keeps what the user typed."""
    st.error(say(str(error)) + " " + say("Your answers are still here."))
    if state.test_mode and hasattr(error, "reason"):
        st.code(error.reason, language=None, wrap_lines=True)  # what the AI said, for our team


# ---------- A task that the user entered ----------

def assignment_from_form(key):
    """The files and the text that the user gave us."""
    # If the user was away for a long time, Streamlit has deleted the files. Then they have no name
    files = [file for file in state.get(f"{key}_files") or [] if hasattr(file, "name")]
    return {"files": files, "text": (state.get(f"{key}_text") or "").strip()}


def task_from_form(key):
    """What the user entered about a task, with the field names of the plans table."""
    return {
        "created_at": model.current_time(),
        "course_id": chosen_course(key),
        "type_id": state.get(f"{key}_type"),
        "has_assignment": any(assignment_from_form(key).values()),
        "source": source(),
    }


def add_estimate(plan, key):
    """Ask the AI about the assignment, and fill in the hours and the correction factor."""
    plan["questions"] = model.read_assignment(
        **assignment_from_form(key),
        about=f"The assignment is: {task_name(plan)}.",
        language="Hebrew" if state.hebrew else "English",
    )
    plan["estimated_hours"] = controller.total_hours(plan["questions"])

    start_factors = state.task_types.set_index("type_id")["start_factor"]
    plan["factor_used"], plan["report_count"] = controller.correction_factor(
        plan, finished_tasks(), start_factors[plan["type_id"]], model.load_notebook_factors())


# ---------- Which tasks are the user's ----------

def my_calendars():
    """The codes of the calendars that this phone or computer remembers."""
    return memory.recall("calendars") or []


def open_calendar(plan_code, plans):
    """Remember the calendar that this plan is in. Then the user sees its tasks too."""
    calendar_code = controller.find_calendar(controller.clean_plan_code(plan_code), plans)
    if calendar_code is None:
        st.error(say("We can't find this plan code. Check it and try again."))
    elif calendar_code not in my_calendars():
        memory.remember("calendars", [*my_calendars(), calendar_code])
        st.rerun()


def ask_for_code(plans):
    """A field for a plan code, for tasks that the user planned on another phone or computer."""
    with card("code"), st.form("open_calendar", border=False):
        st.text_input(say("Did you plan a task on another phone or computer? Enter its plan code."),
                      placeholder=say("For example AB2CD"), key="other_plan_code")
        if st.form_submit_button(say("Show my tasks"), width="stretch", size="large"):
            open_calendar(state.other_plan_code, plans)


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
    """Scroll to the first part of the page with this CSS selector, if there is one.

    On a phone, it would otherwise be out of sight.
    """
    st.html(f"<script>document.querySelector('{part}')?.scrollIntoView({{block: 'center'}})</script>",
            unsafe_allow_javascript=True)
