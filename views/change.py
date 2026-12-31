"""A part of two screens: change the deadline of a task, or one of its work times."""

from datetime import time, timedelta

import streamlit as st

import config
import controller
import model
from views import common, memory, times
from views.common import say

DEADLINE = "deadline"  # the first thing that the user can change. The others are the work times

state = st.session_state


def change_task(task):
    """The place where the user changes the deadline, or any work time that is still to come."""
    plan_code = task["plan_code"]
    slots = {start.isoformat(): (start, end)
             for start, end in controller.slots_to_come(task["slots"], model.current_time())}
    names = {DEADLINE: say("Deadline: {date}", date=common.deadline_of(task)),
             **{start: times.name_of_slot(slot) for start, slot in slots.items()}}

    # With a key, this part stays open when something above it changes
    with st.expander(say("Change the deadline or a work time"), icon="✏️",
                     key=f"changes_{plan_code}"):
        key = f"change_{plan_code}"
        # We set the answer again in every run, so the list also shows its new name after a change
        state[key] = state[key] if state.get(key) in names else None
        choice = st.selectbox(say("What do you want to change?"), list(names), index=None,
                              format_func=names.get, placeholder=say("Choose from the list"),
                              key=key)
        if choice == DEADLINE:
            ask_new_deadline(task)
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
        model.change_deadline(changed)
    except model.SheetError as error:
        st.error(say(str(error)))
        return

    if state.get("plan_result", {}).get("plan_code") == plan_code:
        state.plan_result = {**state.plan_result, **changed}  # the answer on the other screen
    # The times that the user chose by hand stay, unless they are all over
    to_come = controller.slots_to_come(task["slots"], now)
    times_stay = plan_code in times.chosen_by_hand() and to_come
    if day != task["deadline"] and not times_stay:
        times.plan_again(changed)
    st.toast(say("The new deadline is saved."), icon="✅")
    st.rerun()


# ---------- Another work time ----------

def free_times(task, slot, day):
    """The free times on this day for one piece of the work."""
    return controller.slots_to_choose(slot, day, times.events_besides(task, [slot]),
                                      model.current_time())


def ask_new_time(task, slot):
    """Another day or another time for one piece of the work. We only offer times that are free."""
    now = model.current_time()
    last_day = task["deadline"]
    if controller.due_moment(task, now) <= now:  # the task is late, so every day is fine
        last_day = now.date() + timedelta(days=config.MAX_DEADLINE_DAYS)
    key = f"{task['plan_code']}_{slot[0]:%m%d%H%M}"  # every work time has its own fields
    day_key, time_key = f"new_day_{key}", f"new_time_{key}"
    day = st.date_input(say("On which day?"), value=slot[0].date(), min_value=now.date(),
                        max_value=last_day, format="DD/MM/YYYY", key=day_key)

    choice = free_times(task, slot, day)
    if not choice:
        st.write(say("There is no free time for {hours} on this day. Choose another day.",
                     hours=common.count(controller.slot_hours([slot]), "hour")))
        return
    state[time_key] = slot if slot in choice else None
    st.pills(say("At what time?"), choice, format_func=lambda slot: f"{slot[0]:%H:%M}",
             key=time_key, size="large",
             on_change=lambda: move(task, slot, choice, state[time_key], state[day_key]))


def move(task, old_slot, choice, new_slot, day):
    """Runs when the user taps on another time. The rest of the work stays where it is."""
    if new_slot is None:
        return  # they tapped on the time that we have now
    if new_slot[0].date() != day:
        # They have just typed another day, so this is still a time of the day before
        new_slot = controller.on_day(new_slot, day)
        if new_slot not in free_times(task, old_slot, day):
            return  # now they see the free times of the new day
    plan_code = task["plan_code"]
    # After two quick taps, the time of the first one is there already. It is one of the choice
    times.replace_slot(plan_code, [old_slot, *choice], new_slot)
    memory.remember("by_hand", {**times.chosen_by_hand(), plan_code: True})
    state[f"change_{plan_code}"] = new_slot[0].isoformat()  # the list has it under its new time
