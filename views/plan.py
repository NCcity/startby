"""VIEW: plan a task. This is the home screen."""

import streamlit as st

import config
import controller
import model
from views import common
from views.common import count, say, short_hours

state = st.session_state

OWN_ESTIMATE = "My own estimate"
PDF_ESTIMATE = "From a PDF"


# ---------- When the user does something ----------

def read_file():
    """Runs when the user uploads a PDF or removes it. Counts the questions."""
    if state.plan_file is None:
        return
    text, page_count = model.read_pdf(state.plan_file)
    has_text = text.strip() != ""
    state.plan_pdf = {"text": text, "has_text": has_text, "page_count": page_count}
    state.plan_questions = controller.count_questions(text) if has_text else None


def plan_from_form():
    """What the user entered, with the field names of the plans table."""
    plan = {
        "type_id": state.plan_type,
        "subject_id": state.plan_subject,
        "deadline": state.plan_deadline,
        "hours_per_day": state.plan_hours_per_day,
        "is_retro": False,
        "source": common.source(),
        "calendar_code": state.get("calendar_code"),
    }
    if state.plan_choice == PDF_ESTIMATE:
        plan["estimate_from"] = config.FROM_PDF
        plan["question_count"] = state.plan_questions
        plan["page_count"] = state.plan_pdf["page_count"]
    else:
        plan["estimate_from"] = config.FROM_USER
        plan["estimated_hours"] = state.plan_estimate
    return plan


def add_pdf_estimate(plan):
    """Fill in the hours of a plan that comes from a PDF: our counting, and the AI if it is on."""
    plan["counted_hours"] = controller.hours_from_counting(
        plan["type_id"], plan["question_count"], plan["page_count"])
    plan["ask_ai"] = state.get("plan_ask_ai", False) and state.plan_pdf["has_text"]
    plan["ai_hours"], plan["ai_problem"] = None, None
    if plan["ask_ai"]:
        plan["ai_hours"], plan["ai_problem"] = model.ai_estimate(
            state.plan_pdf["text"], common.type_names()[plan["type_id"]],
            common.subject_names()[plan["subject_id"]], plan["question_count"])
    plan["estimated_hours"] = controller.pdf_estimate(plan["counted_hours"], plan["ai_hours"])


def save():
    """Runs when the user presses the button. Checks, asks the controller, and saves."""
    state.plan_error = None
    plan = plan_from_form()
    today = model.current_time().date()
    state.plan_problems = controller.validate_plan(
        plan, set(state.task_types["type_id"]), set(state.subjects["subject_id"]), today)
    if state.plan_problems:
        return

    try:
        if plan["estimate_from"] == config.FROM_PDF:
            add_pdf_estimate(plan)
        plan["factor_used"], plan["report_count"] = common.current_factor(plan)
        plan.update(controller.recommend(plan["estimated_hours"], plan["factor_used"],
                                         plan["deadline"], plan["hours_per_day"], today))
        # Remember the answer before saving. Then a second click finds it and saves nothing.
        state.plan_result = plan
        plan["plan_code"] = model.save_plan(plan)
    except model.SheetError as error:
        state.pop("plan_result", None)
        state.plan_error = str(error)


def start_again():
    del state.plan_result


# ---------- The form ----------

def upload_pdf():
    """The place for the file. The rest of the form appears after we could read one."""
    file = st.file_uploader(say("Upload the assignment"), type="pdf", key="plan_file",
                            max_upload_size=config.MAX_PDF_SIZE, on_change=read_file)
    if model.ai_is_ready():
        st.toggle(say("Also ask Google's AI"), value=True, key="plan_ask_ai")
        st.caption(say("The AI gets the text of the file, and Google may use it to improve its "
                       "products. We save only numbers, never the file."))
    else:
        st.caption(say("We save only numbers, never the file."))

    if file is None:
        st.stop()
    if state.plan_pdf["page_count"] == 0:
        st.error(say("We can't open this file. Try another one, or use your own estimate."))
        st.stop()


def ask_questions(problems):
    """The number of questions in the PDF. We fill it in, and the user can correct it."""
    if state.plan_pdf["has_text"]:
        counted = controller.count_questions(state.plan_pdf["text"])
        st.write(say("We counted {questions} on {pages}. Change the number if it is not right.",
                     questions=count(counted, "question"),
                     pages=count(state.plan_pdf["page_count"], "page")))
    else:
        st.write(say("This PDF has no text that we can read. Please count the questions yourself."))
    st.number_input(say("How many questions do you have to solve?"), value=None, step=1,
                    key="plan_questions")
    common.show_problem(problems, "question_count")


def show_form():
    common.load_lists()
    problems = state.get("plan_problems", {})

    st.title(say("When do you have to start?"))
    st.write(say("Enter your task. We correct the estimate using what other students reported."))
    st.segmented_control(say("How do you want to estimate the time?"),
                         [OWN_ESTIMATE, PDF_ESTIMATE], default=OWN_ESTIMATE, format_func=say,
                         size="large", required=True, key="plan_choice", persist_state="page")
    if state.plan_choice == PDF_ESTIMATE:
        upload_pdf()

    with st.form("plan", border=False):
        common.choose_type_and_subject(problems, key="plan")
        if state.plan_choice == PDF_ESTIMATE:
            ask_questions(problems)
        else:
            common.ask_hours("How many hours do you think it will take?", key="plan_estimate")
            common.show_problem(problems, "estimated_hours")
        st.date_input(say("When is the deadline?"), value=None, format="DD/MM/YYYY",
                      key="plan_deadline")
        common.show_problem(problems, "deadline")
        common.ask_hours("How many free hours a day do you have for it?", key="plan_hours_per_day")
        common.show_problem(problems, "hours_per_day")
        common.save_button("Find my start date", save)

    if state.get("plan_error"):
        st.error(say(state.plan_error) + " " + say("Your answers are still here."))


# ---------- The answer ----------

def show_answer(plan):
    """The most important thing on the screen: when to start."""
    if plan["status"] == "on track":
        st.title(say("Start by :primary[{date}]", date=common.long_date(plan["start_by"])))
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
        st.title(say("Start :primary[today]"))
        st.write(say("To finish in time you need about {needed}. "
                     "The latest day to start was {date}.",
                     needed=needed, date=common.long_date(plan["start_by"])))
    else:
        st.title(say("This does not fit"))
        st.write(say("You would need about {needed}. "
                     "Make the task smaller, or ask for more time.", needed=needed))


def show_pdf_estimate(plan):
    """How we got the estimate from the PDF."""
    st.write(say("We counted {questions} on {pages}. That gives about {hours}.",
                 questions=count(plan["question_count"], "question"),
                 pages=count(plan["page_count"], "page"),
                 hours=count(plan["counted_hours"], "hour")))
    if plan["ai_hours"] is not None:
        st.write(say("The AI expects about {hours}, so we combined the two.",
                     hours=count(plan["ai_hours"], "hour")))
    elif plan["ask_ai"]:
        st.write(say("The AI did not answer, so we used only our counting."))
        if state.test_mode:
            st.code(plan["ai_problem"], language=None, wrap_lines=True)  # the reason, for our team


def show_reasons(plan):
    """Where the answer comes from."""
    from_pdf = plan["estimate_from"] == config.FROM_PDF
    left, right = st.columns(2, wrap=False)
    left.metric(say("Estimate from the PDF") if from_pdf else say("Your estimate"),
                short_hours(plan["estimated_hours"]))
    right.metric(say("Expected time"), short_hours(plan["expected_hours"]))
    if from_pdf:
        show_pdf_estimate(plan)

    if plan["report_count"] == 0:
        st.write(say("There are no reports about tasks like this yet, "
                     "so the expected time is the same as the estimate."))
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


def show_plan_code(plan):
    st.subheader(say("Keep your plan code"))
    st.code(plan["plan_code"], language=None)
    st.write(say("When you finish, enter this code under **Report time** and tell us how long it "
                 "really took. Every report improves the next recommendation."))
    st.write(say("Your task is now in your **Calendar**. This code opens it on any device."))


if "plan_result" in state:
    common.scroll_to_top()
    show_answer(state.plan_result)
    show_reasons(state.plan_result)
    show_plan_code(state.plan_result)
    st.button(say("Plan another task"), width="stretch", size="large", on_click=start_again)
else:
    show_form()
