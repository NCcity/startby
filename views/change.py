"""A part of two screens: change a task, such as its deadline or one of its work times."""

from datetime import time, timedelta

import streamlit as st

import config
import controller
import model
from views import common, memory, times
from views.common import say

# The first two things that the user can change. The others are the work times
DEADLINE = "deadline"
COURSE = "course"

state = st.session_state


def change_task(task):
    """The place where the user changes the deadline, the course, or a work time to come."""
    plan_code = task["plan_code"]
    slots = {start.isoformat(): (start, end)
             for start, end in controller.slots_to_come(task["slots"], model.current_time())}
    names = {DEADLINE: say("Deadline: {date}", date=common.deadline_of(task)),
             COURSE: say("Kind and course: {task}", task=common.task_name(task)),
             **{start: times.name_of_slot(slot) for start, slot in slots.items()}}

    # With a key, this part stays open when something above it changes
    with st.expander(say("Change this task"), icon="✏️", key=f"changes_{plan_code}"):
        key = f"change_{plan_code}"
        # We set the answer again in every run, so the list also shows its new name after a change
        state[key] = state[key] if state.get(key) in names else None
        choice = st.selectbox(say("What do you want to change?"), list(names), index=None,
                              format_func=names.get, placeholder=say("Choose from the list"),
                              key=key)
        if choice == DEADLINE:
            ask_new_deadline(task)
        elif choice == COURSE:
            ask_new_course(task)
        elif choice is not None:
            ask_new_time(task, slots[choice])
        if plan_code not in times.tasks_in_google():
            st.caption(say("If you added it to Google Calendar or Apple Calendar yourself, change "
                           "it there too."))


# ---------- Another deadline ----------

def ask_new_deadline(task):
    """The new day, and the hour if the user knows it."""
    plan_code = task["plan_code"]
    today = model.current_time().date()
    day_key, hour_key = f"new_deadline_{plan_code}", f"new_hour_{plan_code}"
    if day_key not in state:  # then the fields are new, so we fill in what we know
        state[day_key] = task["deadline"] if task["deadline"] >= today else None
        hour = task.get("due_time")
        state[hour_key] = time.fromisoformat(hour) if hour else None

    with st.form(f"deadline_{plan_code}", border=False):
        st.date_input(say("What is the new deadline?"), value=None, min_value=today,
                      max_value=today + timedelta(days=config.MAX_DEADLINE_DAYS),
                      format="DD/MM/YYYY", key=day_key)
        st.time_input(say("At what time? You can leave this empty."), value=None, key=hour_key)
        if st.form_submit_button(say("Save"), width="stretch"):
            save_deadline(task, state[day_key], state[hour_key])
    st.caption(say("We also fit the work times to the new deadline."))


def save_deadline(task, day, hour):
    """Runs when the user presses Save. The latest day to start changes with the deadline."""
    plan_code = task["plan_code"]
    now = model.current_time()
    changed = {**task, "deadline": day, "due_time": f"{hour:%H:%M}" if hour else ""}
    problem = controller.deadline_problem(changed, now)
    if problem:
        st.markdown(f":red[{say(problem)}]")
        return

    changed["free_hours"] = times.free_hours(changed)
    changed.update(controller.recommend(  # the expected hours are corrected already, so times 1
        task["expected_hours"], 1, day, task["hours_per_day"], now.date(), changed["free_hours"]))
    try:
        save_change(changed)
    except model.SheetError as error:
        st.error(say(str(error)))
        return

    # The times that the user chose by hand stay, unless they are all over
    to_come = controller.slots_to_come(task["slots"], now)
    times_stay = plan_code in times.chosen_by_hand() and to_come
    if day != task["deadline"] and not times_stay:
        times.plan_again(changed)
    st.toast(say("The new deadline is saved."), icon="✅")
    st.rerun()


def save_change(task):
    """Save the task as it is now. If it is the one with the answer, that screen changes too."""
    model.change_plan(task)
    if state.get("plan_result", {}).get("plan_code") == task["plan_code"]:
        state.plan_result = {**state.plan_result, **task}


# ---------- Another course or kind ----------

def ask_new_course(task):
    """The right kind of task and the right course, if the AI or the user chose a wrong one."""
    types, courses = common.type_names(), common.course_names(common.courses_in_my_language())
    with st.form(f"course_{task['plan_code']}", border=False):
        type_id = st.selectbox(say("What kind of task is it?"), list(types),
                               index=place_in(types, task["type_id"]), format_func=types.get)
        course_id = st.selectbox(say("Which course is the task for?"), list(courses),
                                 index=place_in(courses, task["course_id"]),
                                 format_func=courses.get, placeholder=say("Search for the course"))
        if st.form_submit_button(say("Save"), width="stretch") and type_id and course_id:
            save_course(task, type_id, course_id)


def place_in(names, code):
    """The place of a code in our list, or None. An English course is not in the Hebrew list."""
    return list(names).index(code) if code in names else None


def save_course(task, type_id, course_id):
    """Runs when the user presses Save. The estimate stays, because the assignment is the same."""
    in_moodle = (memory.recall("tasks") or {}).get(task["plan_code"], {}).get("course")
    try:
        save_change({**task, "type_id": type_id, "course_id": course_id})
    except model.SheetError as error:
        st.error(say(str(error)))
        return
    if in_moodle:
        times.remember_course(in_moodle, course_id)
    st.toast(say("The change is saved."), icon="✅")
    st.rerun()


# ---------- Another work time ----------

def ask_new_time(task, slot):
    """Another day or another time for one piece of the work. We only offer times that are free."""
    plan_code = task["plan_code"]
    now = model.current_time()
    last_day = task["deadline"]
    if controller.due_moment(task, now) <= now:  # the task is late, so every day is fine
        last_day = now.date() + timedelta(days=config.MAX_DEADLINE_DAYS)

    # In every run, the two fields show when this piece of the work is now
    state[f"moving_{plan_code}"] = slot
    day_key, time_key = f"new_day_{plan_code}", f"new_time_{plan_code}"
    state[day_key], state[time_key] = slot[0].date(), slot
    st.date_input(say("On which day?"), value=None, min_value=now.date(), max_value=last_day,
                  format="DD/MM/YYYY", key=day_key, on_change=lambda: move(task))
    choice = controller.slots_to_choose(slot, times.events_besides(task, [slot]), now)
    st.pills(say("At what time?"), choice, format_func=lambda slot: f"{slot[0]:%H:%M}",
             key=time_key, required=True, size="large", on_change=lambda: move(task))


def move(task):
    """Runs when the user chooses another day or another time for one piece of the work.

    On another day it keeps its time, or gets the free time that is closest to it. The rest of the
    work stays where it is.
    """
    plan_code = task["plan_code"]
    old_slot = state[f"moving_{plan_code}"]
    day, start = state[f"new_day_{plan_code}"], state[f"new_time_{plan_code}"][0]
    if day is None:
        return  # they emptied the field, so it gets its day back
    hours = controller.slot_hours([old_slot])
    new_slot = controller.best_slot(day, start.time(), hours,
                                    times.events_besides(task, [old_slot]), model.current_time())
    if new_slot is None:
        st.toast(say("There is no free time for {hours} on {date}. Choose another day.",
                     hours=common.count(hours, "hour"), date=common.long_date(day)),
                 icon="📅", duration="long")
        return
    times.replace_slot(plan_code, [old_slot], new_slot)
    memory.remember("by_hand", {**times.chosen_by_hand(), plan_code: True})
    state[f"moving_{plan_code}"] = new_slot  # the next tap can come before the screen is new
    state[f"change_{plan_code}"] = new_slot[0].isoformat()  # the list has it under its new time
