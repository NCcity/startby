"""VIEW: plan a task. This is the home screen."""

import streamlit as st

import config
import controller
import model
from views import common

state = st.session_state


def save():
    """Runs when the user presses the button. Checks, asks the controller, and saves."""
    if "plan_result" in state:
        return  # a second click on the same plan
    state.plan_error = None
    today = model.current_time().date()

    state.plan_problems = controller.validate_plan(
        state.plan_type, state.plan_estimate, set(state.task_types["type_id"]),
        deadline=state.plan_deadline, hours_per_day=state.plan_hours_per_day, today=today)
    if state.plan_problems:
        return

    try:
        factor, report_count = common.current_factor(state.plan_type)
        result = controller.recommend(
            state.plan_estimate, factor, state.plan_deadline, state.plan_hours_per_day, today)
        plan_code = model.save_plan(
            state.plan_type, state.plan_estimate, factor, result["expected_hours"],
            state.plan_deadline, state.plan_hours_per_day, result["start_by"],
            source=common.source())
    except model.SheetError as error:
        state.plan_error = str(error)
        return

    state.plan_result = {
        **result,
        "plan_code": plan_code,
        "estimated_hours": state.plan_estimate,
        "hours_per_day": state.plan_hours_per_day,
        "factor": factor,
        "report_count": report_count,
    }


def start_again():
    del state.plan_result


def show_form():
    task_types = common.get_task_types()
    problems = state.get("plan_problems", {})

    st.title("When do you have to start?")
    st.write("Enter your task. We correct your estimate using what other students reported.")

    with st.form("plan", border=False):
        common.choose_task_type(task_types, key="plan_type")
        common.show_problem(problems, "type_id")
        common.ask_hours("How many hours do you think it will take?", key="plan_estimate")
        common.show_problem(problems, "estimated_hours")
        st.date_input("When is the deadline?", value=None, format="DD/MM/YYYY", key="plan_deadline")
        common.show_problem(problems, "deadline")
        common.ask_hours("How many free hours a day do you have for it?", key="plan_hours_per_day")
        common.show_problem(problems, "hours_per_day")
        st.form_submit_button("Find my start date", type="primary", width="stretch", size="large",
                              on_click=save)

    if state.get("plan_error"):
        st.error(state.plan_error + " Your answers are still here.")


def show_answer(result):
    """The most important thing on the screen: when to start."""
    if result["status"] == "on track":
        work_days = common.count(result["work_days"], "day")
        hours_per_day = common.count(result["hours_per_day"], "hour")
        spare_days = common.count(config.BUFFER_DAYS, "spare day")
        st.title(f"Start by :primary[{common.long_date(result['start_by'])}]")
        st.write(f"That is {work_days} of work at {hours_per_day} a day, "
                 f"with {spare_days} before the deadline.")
        return

    needed = common.count(result["needed_hours_per_day"], "hour")
    if result["days_left"] == 1:
        needed = f"**{needed} today**"
    else:
        needed = f"**{needed} a day** for {common.count(result['days_left'], 'day')}"

    if result["fits"]:
        st.title("Start :primary[today]")
        st.write(f"To finish in time you need about {needed}. "
                 f"The latest day to start was {common.long_date(result['start_by'])}.")
    else:
        st.title("This does not fit")
        st.write(f"You would need about {needed}. "
                 "Make the task smaller, or ask for more time.")


def show_reasons(result):
    """Where the answer comes from."""
    left, right = st.columns(2, wrap=False)
    left.metric("Your estimate", common.short_hours(result["estimated_hours"]))
    right.metric("Expected time", common.short_hours(result["expected_hours"]))

    if result["report_count"] == 0:
        st.write("There are no reports about this kind of task yet, "
                 "so this is just your own estimate.")
        return

    factor = common.number(result["factor"])
    comparison = "about as long as" if factor == "1" else f"about {factor} times"
    reports = common.count(result["report_count"], "report")
    evidence = controller.evidence_level(result["report_count"])
    st.write(f"Going by similar tasks, we expect it to take {comparison} your estimate. "
             f"This is based on {reports}. Evidence: **{evidence}**.")


def show_plan_code(result):
    st.subheader("Keep your plan code")
    st.code(result["plan_code"], language=None)
    st.write("When you finish, enter this code under **Report time** and tell us how long it "
             "really took. Every report improves the next recommendation.")


if "plan_result" in state:
    common.scroll_to_top()
    show_answer(state.plan_result)
    show_reasons(state.plan_result)
    show_plan_code(state.plan_result)
    st.button("Plan another task", width="stretch", size="large", on_click=start_again)
else:
    show_form()
