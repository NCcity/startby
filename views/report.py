"""VIEW: report how long a task really took."""

import streamlit as st

import controller
import model
from views import common
from views.common import say

state = st.session_state

WITH_CODE = "I have a plan code"
PAST_TASK = "I already finished a task"


# ---------- When the user presses Save ----------

def save_with_code(report):
    """Check and save a report for a plan that was made in the app."""
    plans, reports = common.plans_and_reports()
    report["plan_code"] = controller.clean_plan_code(state.report_code)

    state.report_problems = controller.validate_report(
        report, set(plans["plan_code"]), set(reports["plan_code"]))
    if state.report_problems:
        return

    plan = plans.set_index("plan_code").loc[report["plan_code"]]
    remember_result(plan["estimated_hours"], report["actual_hours"])
    model.save_report(report)


def save_past_task(report):
    """Check and save a task that was finished without a plan in the app."""
    plan = {
        **common.task_from_form("report"),
        "own_hours": state.report_own_hours,
        "is_retro": True,
    }
    state.report_problems = {
        **controller.validate_plan(plan, set(common.type_names()), set(common.course_names())),
        **controller.validate_report(report),
    }
    if state.report_problems:
        return

    common.add_estimate(plan, "report")
    plan["expected_hours"] = controller.expected_hours(plan["estimated_hours"], plan["factor_used"])
    remember_result(plan["estimated_hours"], report["actual_hours"], plan["own_hours"])
    model.save_past_task(plan, report)


def remember_result(estimated_hours, actual_hours, own_hours=None):
    """Keep what we show after saving. We do it before saving, so a second click saves nothing."""
    state.report_result = {
        "own_hours": own_hours,
        "estimated_hours": estimated_hours,
        "actual_hours": actual_hours,
        "ratio": controller.task_ratio(actual_hours, estimated_hours),
    }


def save():
    """Runs when the user presses the button."""
    state.report_error = None
    report = {
        "actual_hours": state.report_actual,
        "on_time": state.report_on_time,
        "source": common.source(),
    }
    try:
        if state.report_choice == WITH_CODE:
            save_with_code(report)
        else:
            save_past_task(report)
        state.party = "report_result" in state
    except (model.AIError, model.SheetError) as error:
        state.pop("report_result", None)
        state.report_error = error


def start_again():
    del state.report_result


def forget_problems():
    state.report_problems = {}
    state.report_error = None


# ---------- What we show ----------

def show_form():
    common.load_types()
    problems = state.get("report_problems", {})
    # A link in the calendar brings the plan code with it.
    state.setdefault("report_code", st.query_params.get("code", ""))

    common.banner("report", say("How long did it really take?"))
    with common.card("form"):
        st.pills(say("What do you want to report?"), [WITH_CODE, PAST_TASK], default=WITH_CODE,
                 format_func=say, size="large", required=True, key="report_choice",
                 persist_state="page", label_visibility="collapsed", on_change=forget_problems)
        if state.report_choice == PAST_TASK:
            common.choose_course(problems, "report")

        with st.form("report", border=False):
            if state.report_choice == WITH_CODE:
                waiting = "One moment..."
                st.text_input(say("Your plan code"), placeholder=say("For example AB2CD"),
                              key="report_code")
                common.show_problem(problems, "plan_code")
            else:
                waiting = common.READING
                common.choose_type(problems, "report")
                common.give_assignment(problems, "report")
                common.ask_hours("Before you started, how many hours did you think it would take?",
                                 key="report_own_hours")
                common.show_problem(problems, "own_hours")

            common.ask_hours("How many hours did it really take?", key="report_actual")
            common.show_problem(problems, "actual_hours")
            answers = {True: say("Yes"), False: say("No")}
            st.pills(say("Did you submit it on time?"), list(answers), format_func=answers.get,
                     key="report_on_time", size="large")
            common.show_problem(problems, "on_time")
            common.save_button("Save", waiting, save)

        if state.get("report_error"):
            common.show_error(state.report_error)
        st.caption(say("Reports are anonymous. We don't ask for names, emails or grades."))


def show_result(result):
    hours = {"Average student": result["estimated_hours"], "Really took": result["actual_hours"]}
    if result["own_hours"] is not None:
        hours = {"You expected": result["own_hours"], **hours}
    common.show_hours(hours)

    ratio = common.number(result["ratio"])
    if ratio == "1":
        st.write(say("The estimate was about right."))
    else:
        st.write(say("The task took about {ratio} times the estimate.", ratio=ratio))
    st.write(say("Your report now helps the next student who plans a task like this."))


if "report_result" in state:
    common.banner("saved", say("Saved, thank you"))
    if state.pop("party", False):
        st.balloons()
    with common.card("result"):
        show_result(state.report_result)
    st.button(say("Report another task"), type="primary", width="stretch", size="large",
              on_click=start_again)
    common.scroll_to(".st-key-top")
else:
    show_form()
