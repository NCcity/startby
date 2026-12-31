"""VIEW: a calendar with the work days and the deadlines of the user's tasks."""

import html

import streamlit as st

import config
import controller
import model
from views import change, common, sign_in, times
from views.common import number, say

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
    parts += [label(task, number(hours), "work") for task, hours in day["work"]]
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

def show_task(task, now):
    """The details of one task, its time slots, and a link to report it."""
    with common.card(task["plan_code"]):
        st.html(label(task, html.escape(common.task_name(task)), "task"))
        if controller.due_moment(task, now) <= now:
            st.write(say("The deadline has passed. If you finished, please report your time."))
        st.write(say("Deadline: {date}. Plan code: {code}",
                     date=common.deadline_of(task), code=task["plan_code"]))
        times.warn_if_it_does_not_fit(task)
        if task["slots"]:
            with st.expander(say("When to work"), icon="📅", key=f"times_{task['plan_code']}"):
                times.ask_first_day(task)
                times.ask_first_time(task)
                times.show_events(task)
        change.change_task(task)
        with st.container(horizontal=True, vertical_alignment="center"):
            st.page_link("views/report.py", label=say("Report time"), icon="⏱️",
                         query_params=common.address(code=task["plan_code"]))
            delete_button(task["plan_code"])


def delete_button(plan_code):
    """A button that asks once more, and then deletes the task."""
    with st.popover(say("Delete"), icon="🗑️"):
        st.write(say("Delete this task? You can't get it back."))
        if plan_code not in times.tasks_in_google():
            st.write(say("If you added it to Google Calendar or Apple Calendar, delete it there "
                         "too."))
        if st.button(say("Yes, delete it"), key=f"delete_{plan_code}", width="stretch"):
            try:
                model.delete_plan(plan_code)
            except model.SheetError as error:
                st.error(say(str(error)))
            else:
                times.forget_task(plan_code)
                st.rerun()


# ---------- The screen ----------

common.load_types()
try:
    plans, reports = common.plans_and_reports()
except model.SheetError as error:
    st.error(say(str(error)))
    st.stop()

common.banner("calendar", say("Your calendar"))
tasks = times.my_tasks(plans, reports)
if tasks:
    now = model.current_time()
    with common.card("weeks"):
        show_weeks(controller.calendar_weeks(tasks, now.date()), now.date())
        times.google_part(tasks)
    for task in tasks:
        show_task(task, now)
else:
    sign_in.show_problem()
    with common.card("empty"):
        st.write(say("There are no open tasks here. When you plan a task, its work days and its "
                     "deadline appear in this calendar."))
        st.page_link("views/plan.py", label=say("Plan a task"), icon="✏️",
                     query_params=common.address())

common.ask_for_code(plans)
