"""VIEW: plan a task. This is the home screen."""

import html
from datetime import datetime, timedelta

import streamlit as st

import config
import controller
import model
from views import change, common, memory, sign_in, times
from views.common import count, say

state = st.session_state


# ---------- When the user does something ----------

def plan_from_form():
    """What the user entered, with the field names of the plans table."""
    return {
        **common.task_from_form("plan"),
        "deadline": state.get("plan_deadline"),
        "hours_per_day": state.get("plan_hours_per_day"),
        "is_retro": False,
    }


def check():
    """What is missing or wrong in the form now: a message for each of these fields."""
    return controller.validate_plan(plan_from_form(), set(common.type_names()),
                                    set(common.course_names()), model.current_time().date())


def save():
    """Runs when the user presses the button. Checks, asks for an estimate, and saves."""
    state.error = None
    state.problems = check()
    if state.problems:
        return

    plan = {
        **plan_from_form(),
        "due_time": hour_in_moodle(),
        "calendar_code": next(iter(common.my_calendars()), None),  # None starts a new calendar
        "moodle": state.get("moodle"),  # the sheet has no column for it, so it stays in the browser
    }
    today = plan["created_at"].date()
    try:
        common.add_estimate(plan, "plan")
        plan["free_hours"] = times.free_hours(plan)
        plan.update(controller.recommend(
            plan["estimated_hours"], plan["factor_used"], plan["deadline"], plan["hours_per_day"],
            today, plan["free_hours"]))
        plan["plan_code"] = model.new_plan_code()
        # Remember everything before saving. Then a second click finds the answer and saves nothing.
        state.plan_result = plan
        remember_for_next_time(plan)
        model.save_plan(plan)
    except (model.AIError, model.SheetError) as error:
        state.pop("plan_result", None)
        state.error = error


def remember_for_next_time(plan):
    """What this phone or computer remembers, so the user doesn't have to tell us again."""
    if not common.my_calendars():
        memory.remember("calendars", [plan["plan_code"]])
    if not times.is_connected():
        memory.remember("hours_per_day", plan["hours_per_day"])
    if state.get("moodle", {}).get("course"):  # on some pages, Moodle does not name the course
        times.remember_course(state.moodle["course"], plan["course_id"])


def start_again():
    del state.plan_result
    state.pop("moodle", None)
    state.moodle_deadline = None


def new_assignment():
    """Runs when the user gives us a file or a text. Then we look at what it is."""
    state.is_new = True


def connect(link):
    """Try the link of a calendar. If it works, remember it and fill in the free hours."""
    try:
        with st.spinner(say(times.SEARCHING)):
            model.busy_times(link)
    except model.CalendarError as error:
        st.error(say(str(error)))
    else:
        links = {*times.my_links(), link}  # a set has nothing twice
        memory.remember("calendar_links", list(links))
        times.replace_free_hours()
        st.rerun()


def disconnect():
    """Forget the links of the calendars, and end the sign-in with Google."""
    memory.remember("calendar_links", [])
    if sign_in.permission():
        sign_in.sign_out()
        memory.remember("in_google", {})


# ---------- What we fill in by ourselves ----------

NOTHING = {"deadline": None, "course_id": None, "type_id": None}


def take_from_moodle():
    """Our Chrome extension puts what Moodle says about a homework in the link: its address, its
    title, its course, its deadline, such as ?deadline=2027-01-10T23:59, and what the teacher wrote
    next to the files.

    We take it out of the link, so we fill it in only once, and the user can still change it. We
    wait for the memory of the browser, because that starts the screen again. Then the field would
    lose the day.
    """
    if not state.memory_is_loaded or "homework" not in st.query_params:
        return
    state.moodle = {name: st.query_params.pop(name, "") for name in ["homework", "title", "course"]}
    words = st.query_params.pop("text", "")
    if words:
        state.plan_text = words
    deadline = st.query_params.pop("deadline", "")
    try:
        state.moodle_deadline = datetime.strptime(deadline, "%Y-%m-%dT%H:%M")
    except ValueError:
        return  # Moodle has no deadline, so we look for it in the assignment
    state.plan_deadline = state.moodle_deadline.date()


def hour_in_moodle():
    """The hour of the deadline, or an empty text if we don't know it or if it is over."""
    deadline = state.get("moodle_deadline")
    if deadline is None or deadline.date() != state.plan_deadline:
        return ""
    return f"{deadline:%H:%M}" if deadline > model.current_time().replace(tzinfo=None) else ""


def fill_in_details():
    """If the assignment is new, fill in its deadline, its course and its kind.

    We can replace what we filled in before, such as from the first page. What the user chose stays.
    """
    assignment = common.assignment_from_form("plan")
    before = state.setdefault("found", NOTHING)
    if state.get("is_new"):
        now = find_details(assignment)
        if state.get("plan_deadline") in (None, before["deadline"]):
            state.plan_deadline = now["deadline"]
        if common.chosen_course("plan") in (None, before["course_id"]):
            common.fill_in_course(now["course_id"], "plan")
        if state.get("plan_type") in (None, before["type_id"]):
            state.plan_type = now["type_id"]
        state.found = now
        state.start_now = "moodle" in state
    if not any(assignment.values()):
        state.found = NOTHING  # the form is empty, so there is nothing to say about a day
        state.start_now = False
    state.is_new = False


def find_details(assignment):
    """What the AI sees in the assignment, and what we know about it from Moodle."""
    if not any(assignment.values()):
        return NOTHING
    courses = common.course_names(common.courses_in_my_language())
    types = common.type_names()
    moodle = state.get("moodle", {})
    in_moodle = ""
    if moodle:
        in_moodle = f"In Moodle, its course is {moodle['course']}, and its title is {moodle['title']}."
    try:
        with st.spinner(say("Looking at the assignment...")):
            found = model.find_details(**assignment, today=model.current_time().date(),
                                       in_moodle=in_moodle, courses=courses, types=types)
    except model.AIError:
        return state.found  # what we found before, such as on the first page

    known = times.moodle_courses().get(moodle.get("course"))
    course = known if known in courses else found["course_id"]
    if course not in courses:  # a course from Moodle that is not in our list is another course
        course = config.OTHER_COURSE if moodle else None
    return {"deadline": found["deadline"], "course_id": course,
            "type_id": found["type_id"] if found["type_id"] in types else None}


# ---------- The form ----------

def ask_if_we_are_right():
    """A note if the course and the kind of task are the ones that we filled in."""
    ours = [state.found["course_id"], state.found["type_id"]]
    if None not in ours and ours == [common.chosen_course("plan"), state.plan_type]:
        st.caption(say("We chose the course and the kind of task for you. Are they right?"))


def ask_deadline():
    """The question about the deadline, and a note about the one in Moodle or the assignment."""
    # A date before today can't be chosen, and Streamlit empties the field if we fill one in
    today = model.current_time().date()
    st.date_input(say("When is the deadline?"), value=None, min_value=today,
                  max_value=today + timedelta(days=config.MAX_DEADLINE_DAYS),
                  format="DD/MM/YYYY", key="plan_deadline")
    found, in_moodle = state.found["deadline"], state.get("moodle_deadline")
    in_moodle = in_moodle and in_moodle.date()
    if state.plan_deadline is not None and state.plan_deadline == in_moodle:
        st.caption(say("This date comes from Moodle. Is it right?"))
    elif found is not None and found == state.plan_deadline:
        st.caption(say("We found this date in the assignment. Is it right?"))
    elif in_moodle is not None and in_moodle < today and state.plan_deadline is None:
        st.caption(say("Moodle says {date}, but that day is over. Choose another one.",
                       date=f"{in_moodle:%d/%m/%Y}"))
    elif found is not None and found < today and state.plan_deadline is None:
        st.caption(say("The assignment says {date}, but that day is over. Choose another one.",
                       date=f"{found:%d/%m/%Y}"))
    common.show_problem(check, "deadline")


def fill_in_free_hours():
    """Fill in the free hours: from the user's calendar, or the number from their last task.

    We never change their own number. The answer is a note for the user, or None.
    """
    if state.get("plan_hours_per_day") not in (None, state.get("filled_hours")):
        return None
    if not times.is_connected():
        state.plan_hours_per_day = state.filled_hours = memory.recall("hours_per_day")
        return None
    if state.plan_deadline is None:
        return say("Choose the deadline, and we fill this in from your calendar.")

    free_hours = times.free_hours({"deadline": state.plan_deadline})
    if free_hours is None:
        return say("We can't read your calendar right now. Connect it again, or type the hours "
                   "yourself.")
    state.filled_hours = controller.hours_for_one_task(free_hours)
    state.plan_hours_per_day = state.filled_hours
    return about_free_hours(free_hours)


def about_free_hours(free_hours):
    """What we tell the user about the free time in their calendar."""
    average = count(round(controller.average_free_hours(free_hours)), "hour")
    share = f"{config.FREE_TIME_SHARE:.0%}"
    if len(free_hours) == 1:  # there is only one day left
        return say("Until then, your calendar has {hours} of free time. We count {share} of it for "
                   "this task.", hours=average, share=share)
    return say("This is the average. Until then, your calendar has about {hours} of free time a "
               "day: {most} on the freest day and {least} on the busiest one. We count {share} of "
               "it for this task. A free day gets more of the work, and a busy day little or "
               "nothing.", hours=average, share=share,
               most=count(max(free_hours.values()), "hour"),
               least=count(min(free_hours.values()), "hour"))


def ask_free_hours():
    """The question about the free hours, and the place to connect a calendar."""
    with st.container():  # one part of the page, so the list below stays open when it changes
        note = fill_in_free_hours()
        question = "How many free hours a day do you have for it?"
        if times.is_connected():
            question = "How many hours a day do you have for it, on average?"
        common.ask_hours(question, key="plan_hours_per_day")
        if note:
            st.caption(note)
        common.show_problem(check, "hours_per_day")

    title = "Your calendar is connected" if times.is_connected() else "Fill it in from my calendar"
    with st.expander(say(title), icon="📅", key="connect_calendar"):
        connect_calendar()


def connect_calendar():
    """The sign-in with Google, and below it a field for the link of a calendar."""
    if times.is_connected():
        st.button(say("Disconnect"), on_click=disconnect)
    if sign_in.is_possible() and sign_in.permission() is None:
        sign_in.show_problem()
        times.ask_to_sign_in()
    st.write(say("**Without a sign-in:** connect a calendar with its link."))

    google, apple = st.tabs(["Google Calendar", "Apple Calendar"])
    google.markdown(say(
        "1. On a computer, open the [settings of Google Calendar]"
        "(https://calendar.google.com/calendar/r/settings).\n"
        "2. Choose your calendar under **Settings for my calendars**, and then **Integrate "
        "calendar**.\n"
        "3. Scroll down to **Secret address in iCal format**, and press the copy button there. "
        "The link contains the word **private**. A university account may not have it."))
    apple.markdown(say(
        "1. On your iPhone, open the Calendar app and tap **Calendars**.\n"
        "2. Tap ⓘ next to a calendar in iCloud, and turn on **Public Calendar**.\n"
        "3. Tap **Share Link**, and then **Copy**."))
    with st.form("connect", border=False):
        # Every calendar gets its own field, so the field is empty again after connecting
        link = st.text_input(say("Paste the link here"), key=f"calendar_link_{len(times.my_links())}")
        if st.form_submit_button(say("Connect"), width="stretch"):
            connect(link.strip())
    st.caption(say("Whoever has this link can see your calendar, so don't share it. This phone or "
                   "computer remembers it for you. We only look at when your events start and end, "
                   "and we save nothing."))


def show_form():
    common.load_types()
    common.banner("plan", say("When do you have to start?"))
    with common.card("form"):
        st.write(say("Give us your assignment. We look at every question by itself, and work out "
                     "how long it takes an average student and when you have to start."))
        if not st.context.is_embedded:  # in its panel, the user already has our extension
            with st.container(key="get_extension"):
                st.page_link("views/extension.py", icon="🧩", query_params=common.address(),
                             label=say("Is your homework in Moodle? Get our Chrome extension"))
        take_from_moodle()
        common.give_assignment(check, "plan", on_change=new_assignment)
        fill_in_details()
        common.choose_course(check, "plan")
        common.choose_type(check, "plan")
        ask_if_we_are_right()
        ask_deadline()
        ask_free_hours()
        if state.pop("start_now", False):
            state.saving = "plan"  # the extension brought everything, so we press the button
        common.save_button("plan", "Find my start date", common.READING, save)


# ---------- The answer ----------

def show_answer(plan):
    """The most important thing on the screen: when to start."""
    if plan["status"] == "on track":
        common.banner("on_track", say("Start by {date}", date=common.long_date(plan["start_by"])))
    elif plan["fits"]:
        common.banner("hurry", say("Start today"))
    else:
        common.banner("too_much", say("This does not fit"))


def show_work(plan):
    """How much work it is for each day."""
    if plan["status"] == "on track" and plan["free_hours"] is not None:
        st.write(say("This is the latest day to start, with {spare} before the deadline. You work "
                     "the most on the days when you have the most free time.",
                     spare=count(config.BUFFER_DAYS, "spare day")))
        return
    if plan["status"] == "on track":
        st.write(say("That is {days} of work at {hours} a day, with {spare} before the deadline.",
                     days=count(plan["work_days"], "day"),
                     hours=count(plan["hours_per_day"], "hour"),
                     spare=count(config.BUFFER_DAYS, "spare day")))
        return

    hours = count(plan["needed_hours_per_day"], "hour")
    if plan["days_left"] == 1:
        needed = say("**{hours} today**", hours=hours)
    else:
        needed = say("**{hours} a day** for {days}", hours=hours,
                     days=count(plan["days_left"], "day"))

    if plan["fits"]:
        st.write(say("To finish in time you need about {needed}. "
                     "The latest day to start was {date}.",
                     needed=needed, date=common.long_date(plan["start_by"])))
    else:
        st.write(say("You would need about {needed}. "
                     "Make the task smaller, or ask for more time.", needed=needed))


def show_estimate(plan):
    """The time for an average student, and what the reports of other students make of it."""
    common.show_hours({"Average student": plan["estimated_hours"],
                       "Expected time": plan["expected_hours"]})

    if plan["report_count"] == 0:
        st.write(say("There are no reports about tasks like this yet, "
                     "so the expected time is the same as for an average student."))
        return

    factor = common.number(plan["factor_used"])
    if factor == "1":
        st.write(say("Going by similar tasks, we expect it to take about as long as the estimate."))
    else:
        st.write(say("Going by similar tasks, we expect it to take about {factor} times "
                     "the estimate.", factor=factor))
    st.write(say("This is based on {reports}. Evidence: **{level}**.",
                 reports=count(plan["report_count"], "report"),
                 level=say(controller.evidence_level(plan["report_count"]))))


def show_questions(questions):
    """The time of each question, with a bar. A tap on a question opens its steps.

    The longest question has a full bar. The colour of the number shows how hard the question is.
    """
    longest = max(controller.question_minutes(question) for question in questions)
    rows = ""
    for question in questions:
        minutes = controller.question_minutes(question)
        rows += (f"<li class=\"{question['level']}\"><details><summary>"
                 f"<b>{html.escape(question['name'])}</b>"
                 f"<span>{html.escape(question['work'])}</span>"
                 f"<i>{say('{minutes} min', minutes=minutes)}</i>"
                 f'<progress value="{minutes}" max="{longest}"></progress></summary>'
                 f"<div>{steps_of(question)}</div></details></li>")
    st.subheader(say("Where the time goes"))
    st.write(say("Tap a question to see its steps."))
    st.html(f'<ul class="questions">{rows}</ul>')


def steps_of(question):
    """The lines that open after a tap: every step of a question with its minutes."""
    lines = f"<span>{say('How hard is it?')}</span><i>{say(question['level'])}</i>"
    for step in question["steps"]:
        lines += (f"<span>{html.escape(step['step'])}</span>"
                  f"<i>{say('{minutes} min', minutes=step['minutes'])}</i>")
    return lines + (f"<span>{say('Trial and error')}</span>"
                    f"<i>{say('{minutes} min', minutes=question['trial_and_error'])}</i>")


def show_times(plan):
    """When the user can work on the task, and how to put these times in their own calendar."""
    st.subheader(say("When to work"))
    plan["slots"] = times.slots_of(plan)
    times.ask_first_day(plan)
    times.ask_first_time(plan)
    if times.my_events() is None:
        st.write(say("We don't know when you are busy, so we suggest times around {hour}:00. "
                     "Connect your calendar, and we look for free time in it.",
                     hour=config.WORK_STARTS))
    else:
        st.write(say("We look for free time in your calendar that is close to {hour}:00, with a "
                     "break of at least {minutes} minutes before and after everything else.",
                     hour=config.WORK_STARTS, minutes=config.BREAK_MINUTES))
    times.warn_if_it_does_not_fit(plan)
    times.google_part([plan])
    times.show_events(plan)
    change.change_task(plan)


def show_report_later(plan):
    """What to do when the task is done, and the code for other devices."""
    st.subheader(say("When you finish"))
    st.write(say("This phone or computer remembers your task. Open **Report time** and tell us how "
                 "long it really took. Every report improves the next recommendation."))
    st.write(say("On another phone or computer, this code shows your tasks:"))
    st.code(plan["plan_code"], language=None)


if "plan_result" in state:
    result = state.plan_result
    show_answer(result)
    with common.card("work"):
        show_work(result)
        show_estimate(result)
    with common.card("times"):
        show_times(result)
    with common.card("questions"):
        show_questions(result["questions"])
    with common.card("later"):
        show_report_later(result)
    st.button(say("Plan another task"), width="stretch", size="large", on_click=start_again)
    common.scroll_to(".st-key-top")
else:
    show_form()
