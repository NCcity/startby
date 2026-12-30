"""VIEW: a calendar with the work days and the deadlines of the user's tasks."""

import html

import streamlit as st

import config
import controller
import model
from views import common
from views.common import count, number, say

state = st.session_state


# ---------- The table with the weeks ----------

def color(task):
    """Every task keeps its own colour. If there are many tasks, the rest get the last colour."""
    last = len(config.TASK_COLORS) - 1
    return config.TASK_COLORS[min(task["number"], last)]


def label(task, text, look):
    """A small coloured label: the letter of the task and a text."""
    return (f'<div class="{look}" style="--color: {color(task)}">'
            f"<b>{common.letter(task['number'])}</b> {text}</div>")


def day_cell(day, today):
    """One day of the calendar, as a cell of an HTML table."""
    look = "today" if day["date"] == today else "past" if day["date"] < today else "later"
    parts = [f'<div class="date">{day["date"].day}</div>']
    parts += [label(task, number(task["hours_each_day"]), "work") for task in day["work"]]
    if len(day["work"]) > 1:
        parts.append(f'<div class="total">= {number(day["total"])}</div>')
    parts += [label(task, say("due"), "due") for task in day["due"]]
    return f'<td class="{look}">{"".join(parts)}</td>'


def show_weeks(weeks, today):
    """The calendar itself: a table with a row for each week and a column for each day."""
    headings = "".join(f"<th>{name}</th>" for name in common.day_names())
    rows = ["".join(day_cell(day, today) for day in week) for week in weeks]
    st.html(f'<table class="calendar"><tr>{headings}</tr><tr>{"</tr><tr>".join(rows)}</tr></table>')
    st.caption(say("The numbers are hours of work."))


# ---------- The list of tasks ----------

def show_task(task, today):
    """The details of one task, and a link to report it."""
    hours = count(task["hours_each_day"], "hour")
    first_day, last_day = common.long_date(task["first_day"]), common.long_date(task["last_day"])

    with common.card(task["plan_code"]):
        st.html(label(task, html.escape(common.task_name(task)), "task"))
        if task["deadline"] < today:
            st.write(say("The deadline has passed. If you finished, please report your time."))
        elif task["first_day"] == task["last_day"]:
            st.write(say("Work {hours} on {day}.", hours=hours, day=first_day))
        else:
            st.write(say("Work {hours} a day, from {first_day} to {last_day}.",
                         hours=hours, first_day=first_day, last_day=last_day))
        st.write(say("Deadline: {date}. Plan code: {code}",
                     date=common.long_date(task["deadline"]), code=task["plan_code"]))
        if task["deadline"] >= today:
            common.calendar_buttons(task)
        st.page_link("views/report.py", label=say("Report time"), icon="⏱️",
                     query_params=common.address(code=task["plan_code"]))


# ---------- Opening a calendar ----------

def open_calendar(plan_code, plans):
    """Open the calendar that this plan is in."""
    calendar_code = controller.find_calendar(controller.clean_plan_code(plan_code), plans)
    if calendar_code is None:
        st.error(say("We can't find this plan code. Check it and try again."))
    else:
        state.calendar_code = calendar_code
        st.rerun()


def ask_for_code(plans):
    """A field for a plan code from another visit or another device."""
    with st.form("open_calendar", border=False):
        st.text_input(say("Do you have a plan code from before? It opens your calendar."),
                      placeholder=say("For example AB2CD"), key="calendar_plan_code")
        if st.form_submit_button(say("Open my calendar"), width="stretch", size="large"):
            open_calendar(state.calendar_plan_code, plans)


common.load_types()
try:
    plans, reports = common.plans_and_reports()
except model.SheetError as error:
    st.error(say(str(error)))
    st.stop()

common.banner("calendar", say("Your calendar"))
if "calendar_code" not in state and "code" in st.query_params:
    open_calendar(st.query_params["code"], plans)

tasks = []
if "calendar_code" in state:
    st.query_params["code"] = state.calendar_code  # a bookmark of this page opens this calendar
    tasks = controller.open_tasks(state.calendar_code, plans, reports)

if tasks:
    today = model.current_time().date()
    with common.card("weeks"):
        show_weeks(controller.calendar_weeks(tasks, today), today)
    for task in tasks:
        show_task(task, today)
else:
    with common.card("empty"):
        st.write(say("There are no open tasks here. When you plan a task, its work days and its "
                     "deadline appear in this calendar."))
        st.page_link("views/plan.py", label=say("Plan a task"), icon="✏️",
                     query_params=common.address())

with common.card("code"):
    ask_for_code(plans)
