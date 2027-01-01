"""VIEW: report how long a task really took.

The user chooses one of the tasks that they planned. The link /report?finished=1 opens another
form, for classmates who finished a task without a plan in StartBy. The menu never leads there.
"""

import streamlit as st

import controller
import model
from views import common, sign_in, times
from views.common import say

state = st.session_state

PAST_TASK = "finished" in st.query_params


# ---------- When the user presses Save ----------

def report_from_form():
    """What the user entered about the time, with the field names of the reports table."""
    return {
        "plan_code": state.get("report_code"),
        "actual_hours": state.get("report_actual"),
        "on_time": state.get("report_on_time"),
        "source": common.source(),
    }


def past_plan_from_form():
    """What the user entered about a task without a plan, with the names of the plans table."""
    return {
        **common.task_from_form("report"),
        "own_hours": state.get("report_own_hours"),
        "is_retro": True,
    }


def check():
    """What is missing or wrong in the form now: a message for each of these fields."""
    if PAST_TASK:
        return {
            **controller.validate_plan(past_plan_from_form(), set(common.type_names()),
                                       set(common.course_names())),
            **controller.validate_report(report_from_form()),
        }
    plans, reports = common.plans_and_reports()
    return controller.validate_report(report_from_form(), set(plans["plan_code"]),
                                      set(reports["plan_code"]))


def save_my_task(report):
    """Save a report about a task that the user planned."""
    plans, reports = common.plans_and_reports()
    plan = plans.set_index("plan_code").loc[report["plan_code"]]
    remember_result(plan["estimated_hours"], report["actual_hours"])
    model.save_report(report)
    times.forget_task(report["plan_code"])


def save_past_task(report):
    """Save a task that was finished without a plan: first its plan, then its report."""
    plan = past_plan_from_form()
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
    """Runs when the user presses the button. Checks, and saves."""
    state.error = None
    try:
        state.problems = check()
        if state.problems:
            return
        if PAST_TASK:
            save_past_task(report_from_form())
        else:
            save_my_task(report_from_form())
        state.party = True
    except (model.AIError, model.SheetError) as error:
        state.pop("report_result", None)
        state.error = error


def start_again():
    del state.report_result


# ---------- The two forms ----------

def show_my_tasks():
    """The form for one of the tasks that the user planned."""
    try:
        plans, reports = common.plans_and_reports()
    except model.SheetError as error:
        st.error(say(str(error)))
        st.stop()

    # A link in the user's own calendar brings a plan code with it. First we wait for the memory.
    if "code" in st.query_params and state.memory_is_loaded:
        state.report_code = st.query_params.pop("code")
        common.open_calendar(state.report_code, plans)

    times.forget_closed_tasks(reports)
    tasks = controller.open_tasks(common.my_calendars(), plans, reports)
    if tasks:
        with common.card("form"):
            choose_task(tasks)
            ask_about_time("report", "One moment...")
    else:
        with common.card("empty"):
            st.write(say("You have no open tasks here. Plan a task first. When you finish it, come "
                         "back and tell us how long it took."))
            st.page_link("views/plan.py", label=say("Plan a task"), icon="✏️",
                         query_params=common.address())
    common.ask_for_code(plans)


def choose_task(tasks):
    """The list of the open tasks, each with its deadline.

    Streamlit knows each line by its text. So the plan code is there too, or two problem sets in
    one course would be the same task.
    """
    names = {task["plan_code"]: f"{common.task_name(task)} :gray[{task['plan_code']}]"
             for task in tasks}
    deadlines = [say("Deadline: {date}", date=common.deadline_of(task)) for task in tasks]
    if state.get("report_code") not in names:
        state.report_code = tasks[0]["plan_code"] if len(tasks) == 1 else None
    st.radio(say("Which task did you finish?"), list(names), format_func=names.get,
             captions=deadlines, key="report_code")
    common.show_problem(check, "plan_code")


def show_past_task():
    """The form for a task that was finished without a plan in StartBy."""
    with common.card("form"):
        st.write(say("Tell us about an assignment that you already finished. It takes a minute, and "
                     "it helps other students to start in time."))
        common.give_assignment(check, "report")
        common.choose_course(check, "report")
        common.choose_type(check, "report")
        common.ask_hours("Before you started, how many hours did you think it would take?",
                         key="report_own_hours")
        common.show_problem(check, "own_hours")
        ask_about_time("past", common.READING)


def ask_about_time(form, waiting):
    """The end of both forms: how long it took, and the button. waiting is the text meanwhile."""
    common.ask_hours("How many hours did it really take?", key="report_actual")
    common.show_problem(check, "actual_hours")
    answers = {True: say("Yes"), False: say("No")}
    st.pills(say("Did you submit it on time?"), list(answers), format_func=answers.get,
             key="report_on_time", size="large")
    common.show_problem(check, "on_time")
    common.save_button(form, "Save", waiting, save)
    st.caption(say("Reports are anonymous. We don't ask for names, emails or grades."))


# ---------- After saving ----------

def show_result(result):
    """The estimate next to the hours that it really took."""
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
    sign_in.show_problem()
    with common.card("result"):
        show_result(state.report_result)
    st.button(say("Report another task"), type="primary", width="stretch", size="large",
              on_click=start_again)
    common.scroll_to(".st-key-top")
else:
    common.load_types()
    common.banner("report", say("How long did it really take?"))
    if PAST_TASK:
        show_past_task()
    else:
        show_my_tasks()
