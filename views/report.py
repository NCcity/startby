"""VIEW: report how long a task really took."""

import streamlit as st

import controller
import model
from views import common

state = st.session_state

WITH_CODE = "I have a plan code"
PAST_TASK = "I already finished a task"


def save_with_code():
    """Check and save a report for a plan that was made in the app."""
    plans = controller.rows_that_count(model.load_plans(), state.test_mode)
    reports = controller.rows_that_count(model.load_reports(), state.test_mode)
    plan_code = controller.clean_plan_code(state.report_code)

    state.report_problems = controller.validate_report(
        state.report_actual, state.report_on_time, plan_code=plan_code,
        plan_codes=set(plans["plan_code"]), reported_codes=set(reports["plan_code"]))
    if state.report_problems:
        return None

    model.save_report(plan_code, state.report_actual, state.report_on_time, common.source())
    return plans.set_index("plan_code").loc[plan_code, "estimated_hours"]


def save_past_task():
    """Check and save a task that was finished without a plan in the app."""
    state.report_problems = {
        **controller.validate_plan(state.report_type, state.report_estimate,
                                   set(state.task_types["type_id"]), is_retro=True),
        **controller.validate_report(state.report_actual, state.report_on_time, is_retro=True),
    }
    if state.report_problems:
        return None

    factor, _ = common.current_factor(state.report_type)
    expected = controller.expected_hours(state.report_estimate, factor)
    model.save_past_task(state.report_type, state.report_estimate, factor, expected,
                         state.report_actual, state.report_on_time, common.source())
    return state.report_estimate


def save():
    """Runs when the user presses the button."""
    if "report_result" in state:
        return  # a second click on the same report
    state.report_error = None

    try:
        if state.report_choice == WITH_CODE:
            estimated_hours = save_with_code()
        else:
            estimated_hours = save_past_task()
    except model.SheetError as error:
        state.report_error = str(error)
        return

    if estimated_hours is not None:
        state.report_result = {
            "estimated_hours": estimated_hours,
            "actual_hours": state.report_actual,
            "ratio": controller.task_ratio(state.report_actual, estimated_hours),
        }


def start_again():
    del state.report_result


def forget_problems():
    state.report_problems = {}
    state.report_error = None


def show_form():
    task_types = common.get_task_types()
    problems = state.get("report_problems", {})

    st.title("How long did it really take?")
    st.segmented_control("What do you want to report?", [WITH_CODE, PAST_TASK], default=WITH_CODE,
                         size="large",
                         required=True, key="report_choice", persist_state="page",
                         label_visibility="collapsed", on_change=forget_problems)

    with st.form("report", border=False):
        if state.report_choice == WITH_CODE:
            st.text_input("Your plan code", placeholder="For example AB2CD", key="report_code")
            common.show_problem(problems, "plan_code")
        else:
            common.choose_task_type(task_types, key="report_type")
            common.show_problem(problems, "type_id")
            common.ask_hours("Before you started, how many hours did you think it would take?",
                             key="report_estimate")
            common.show_problem(problems, "estimated_hours")

        common.ask_hours("How many hours did it really take?", key="report_actual")
        common.show_problem(problems, "actual_hours")
        st.pills("Did you submit it on time?", [True, False], key="report_on_time", size="large",
                 format_func=lambda on_time: "Yes" if on_time else "No")
        common.show_problem(problems, "on_time")
        st.form_submit_button("Save", type="primary", width="stretch", size="large", on_click=save)

    if state.get("report_error"):
        st.error(state.report_error + " Your answers are still here.")
    st.caption("Reports are anonymous. We don't ask for names, emails or grades.")


def show_result(result):
    st.title("Saved, thank you")
    left, right = st.columns(2, wrap=False)
    left.metric("Estimated", common.short_hours(result["estimated_hours"]))
    right.metric("Really took", common.short_hours(result["actual_hours"]))

    ratio = common.number(result["ratio"])
    if ratio == "1":
        st.write("The estimate was about right.")
    else:
        st.write(f"The task took about {ratio} times the estimate.")
    st.write("Your report now helps the next student who plans a task like this.")


if "report_result" in state:
    common.scroll_to_top()
    show_result(state.report_result)
    st.button("Report another task", type="primary", width="stretch", size="large",
              on_click=start_again)
else:
    show_form()
