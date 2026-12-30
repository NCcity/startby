"""VIEW: plan a task. This is the home screen."""

import html

import streamlit as st

import config
import controller
import model
from views import common, memory
from views.common import count, say

state = st.session_state


# ---------- When the user does something ----------

def save():
    """Runs when the user presses the button. Checks, asks for an estimate, and saves."""
    state.plan_error = None
    plan = {
        **common.task_from_form("plan"),
        "deadline": state.plan_deadline,
        "hours_per_day": state.plan_hours_per_day,
        "is_retro": False,
        "calendar_code": next(iter(common.my_calendars()), None),  # None starts a new calendar
    }
    today = plan["created_at"].date()
    state.plan_problems = controller.validate_plan(
        plan, set(common.type_names()), set(common.course_names()), today)
    if state.plan_problems:
        return

    try:
        common.add_estimate(plan, "plan")
        plan.update(controller.recommend(plan["estimated_hours"], plan["factor_used"],
                                         plan["deadline"], plan["hours_per_day"], today))
        # Remember the answer before saving. Then a second click finds it and saves nothing.
        state.plan_result = plan
        plan["plan_code"] = model.save_plan(plan)
        if not common.my_calendars():
            memory.remember("calendars", [plan["plan_code"]])
    except (model.AIError, model.SheetError) as error:
        state.pop("plan_result", None)
        state.plan_error = error


def start_again():
    del state.plan_result


def new_assignment():
    """Runs when the user gives us a file or a text. Then we look for its deadline."""
    state.look_for_deadline = True


# ---------- The form ----------

def fill_in_deadline():
    """If the assignment is new and names its deadline, fill it in. The user can still change it."""
    assignment = common.assignment_from_form("plan")
    if state.get("look_for_deadline") and any(assignment.values()):
        with st.spinner(say("Looking for the deadline in the assignment...")):
            try:
                state.found_deadline = model.find_deadline(
                    **assignment, today=model.current_time().date())
            except model.AIError:
                state.found_deadline = None  # then the user chooses the day
        if state.found_deadline is not None:
            state.plan_deadline = state.found_deadline
    state.look_for_deadline = False


def ask_deadline(problems):
    """The question about the deadline, and a note if we filled it in."""
    st.date_input(say("When is the deadline?"), value=None, format="DD/MM/YYYY",
                  key="plan_deadline")
    if state.plan_deadline is not None and state.plan_deadline == state.get("found_deadline"):
        st.caption(say("We found this date in the assignment. Is it right?"))
    common.show_problem(problems, "deadline")


def show_form():
    common.load_types()
    problems = state.get("plan_problems", {})

    common.banner("plan", say("When do you have to start?"))
    with common.card("form"):
        st.write(say("Give us your assignment. We look at every question by itself, and work out "
                     "how long it takes an average student and when you have to start."))
        common.give_assignment(problems, "plan", on_change=new_assignment)
        fill_in_deadline()
        common.choose_course(problems, "plan")
        common.choose_type(problems, "plan")
        ask_deadline(problems)
        common.ask_hours("How many free hours a day do you have for it?", key="plan_hours_per_day")
        common.show_problem(problems, "hours_per_day")
        common.save_button("Find my start date", common.READING, save)

        if state.get("plan_error"):
            common.show_error(state.plan_error)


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


def show_next_steps(plan):
    """What the user can do with the plan: put it in a calendar, and report it later."""
    st.subheader(say("Put it in your calendar"))
    common.calendar_buttons(plan)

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
    with common.card("questions"):
        show_questions(result["questions"])
    with common.card("next"):
        show_next_steps(result)
    st.button(say("Plan another task"), width="stretch", size="large", on_click=start_again)
    common.scroll_to(".st-key-top")
else:
    show_form()
