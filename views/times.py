"""When the user is busy, and when they work on their tasks."""

from datetime import date, datetime, time
from urllib.parse import urlencode

import streamlit as st

import config
import controller
import model
from views import common, memory, sign_in
from views.common import say

SEARCHING = "Looking for free time in your calendar..."  # while we wait for the user's calendar
CALENDAR_ICON = ":material/calendar_add_on:"

state = st.session_state


# ---------- The user's own calendars ----------

def my_links():
    """The links of the calendars that the user connected without a sign-in."""
    return memory.recall("calendar_links") or []


def is_connected():
    """Did the user sign in with Google, or connect a calendar with its link?"""
    return bool(sign_in.permission() or my_links())


def ask_to_sign_in():
    """The sign-in with Google. After it, we know when the user is busy.

    So the tasks get new times that fit. The times that are in Google Calendar already stay, and
    so do the ones that the user chose by hand.
    """
    if sign_in.show_button():
        memory.remember("times", {plan_code: times for plan_code, times in my_times().items()
                                  if plan_code in {*tasks_in_google(), *chosen_by_hand()}})
        replace_free_hours()
        st.rerun()


def replace_free_hours():
    """The number of free hours in the form may change now, even if the user typed it."""
    state.filled_hours = state.get("plan_hours_per_day")


def my_events():
    """When the user is busy, going by their own calendars. None if we don't know it."""
    if not is_connected():
        return None
    try:
        with st.spinner(say(SEARCHING)):
            events = [event for link in my_links() for event in model.busy_times(link)]
            return events + sign_in.busy_times()
    except model.CalendarError:
        return None


def busy_times():
    """The events in the user's calendars, and the time slots of their tasks.

    Google Calendar has these time slots too, but maybe still at their old times. So we leave out
    what we put there.
    """
    in_google = [slot for times in tasks_in_google().values() for slot in times]
    events = [event for event in my_events() or [] if as_texts(event) not in in_google]
    return events + [slot for slots in my_slots().values() for slot in slots]


def events_besides(task, slots):
    """When there is no time for these time slots of a task: the user is busy with something else,
    or it is after the hour of the deadline."""
    events = [event for event in busy_times() if event not in slots]
    return events + controller.after_deadline(task, model.current_time())


def free_hours(task):
    """The user's free hours on every day until the deadline of a task, or None if we don't know
    them. A new task has no plan code and no time slots yet."""
    if my_events() is None:
        return None
    events = events_besides(task, my_slots().get(task.get("plan_code"), []))
    return controller.free_hours_by_day(events, task["deadline"], model.current_time())


# ---------- The time slots of the user's tasks ----------

def my_times():
    """The time slots of the user's tasks the way the browser keeps them, as texts.

    It is a dictionary with a list for each plan code.
    """
    return memory.recall("times") or {}


def my_slots():
    """The same dictionary, with real times. A time slot is a pair: its start and its end."""
    return {plan_code: [(datetime.fromisoformat(start), datetime.fromisoformat(end))
                        for start, end in times]
            for plan_code, times in my_times().items()}


def as_texts(slot):
    """A time slot the way the browser keeps it: the texts of its start and its end."""
    start, end = slot
    return [start.isoformat(), end.isoformat()]


def first_days():
    """The days on which the user wants to start: a dictionary with the day for each plan code."""
    return memory.recall("first_days") or {}


def first_times():
    """The times at which the user wants to start on these days, such as 10:00:00."""
    return memory.recall("first_times") or {}


def chosen_by_hand():
    """The tasks with a work time that the user chose in place of ours: a dictionary with True for
    each plan code. We don't look for other times for them by ourselves."""
    return memory.recall("by_hand") or {}


def find_slots(task):
    """Look for time to work on a task: from today on, or from the day and time of the user.

    We look in the user's calendar and between their other tasks. We remember the time slots, so
    they stay the same if the calendar changes. If some are over, only the rest gets new ones.
    """
    now = model.current_time()
    plan_code = task["plan_code"]
    old_slots = my_slots().get(plan_code, [])
    # If all of them are over, there is still work to do, but we don't know how much. So we plan
    # it all again.
    to_replace = controller.slots_to_come(old_slots, now) or old_slots
    done = [slot for slot in old_slots if slot not in to_replace]
    rest = {**task, "expected_hours": task["expected_hours"] - controller.slot_hours(done)}

    first_day = first_days().get(plan_code, now.date().isoformat())
    first_time = first_times().get(plan_code, time(config.WORK_STARTS).isoformat())
    slots = controller.time_slots(rest, date.fromisoformat(first_day),
                                  events_besides(task, to_replace),
                                  knows_calendar=my_events() is not None, now=now,
                                  first_time=time.fromisoformat(first_time))
    remember_slots(plan_code, done + slots)
    memory.remember("by_hand", without(plan_code, chosen_by_hand()))


def plan_again(task):
    """The deadline has changed, so the work that is still to come may need other times.

    We look from the start of its next time slot on, or from today on if that is too late now.
    """
    plan_code = task["plan_code"]
    to_come = controller.slots_to_come(my_slots().get(plan_code, []), model.current_time())
    if to_come:
        start_from(plan_code, to_come[0][0])
    find_slots(task)


def remember_slots(plan_code, slots):
    """Keep the time slots of a task in the browser."""
    memory.remember("times", {**my_times(), plan_code: [as_texts(slot) for slot in slots]})


def replace_slot(plan_code, old_slots, new_slot):
    """Put a new time slot in place of an old one. The others stay as they are.

    If none of the old ones is there, we have just planned the work again, so we change nothing.
    """
    slots = my_slots()[plan_code]
    others = [slot for slot in slots if slot not in old_slots]
    if len(others) < len(slots):
        remember_slots(plan_code, sorted([*others, new_slot]))


def remember_task(task):
    """Keep what our Chrome extension needs to remind the user of this task."""
    tasks = memory.recall("tasks") or {}
    plan_code = task["plan_code"]
    about = {
        **(task.get("moodle") or tasks.get(plan_code, {})),  # only a new task has it with it
        "name": common.task_name(task),
        "deadline": common.deadline_of(task),
        "due": controller.due_moment(task, model.current_time()).isoformat(),
    }
    if about != tasks.get(plan_code):
        memory.remember("tasks", {**tasks, plan_code: about})


def moodle_courses():
    """Our course for each course in Moodle that we know: a dictionary by its name in Moodle."""
    return memory.recall("moodle_courses") or {}


def remember_course(in_moodle, course_id):
    """Remember our course for a course in Moodle, so the next homework there gets it too."""
    memory.remember("moodle_courses", {**moodle_courses(), in_moodle: course_id})


def slots_of(task):
    """The time slots of a task.

    We look for new ones if this phone or computer has none yet, or if the user chose an earlier
    deadline, maybe on another one.
    """
    remember_task(task)
    slots = my_slots().get(task["plan_code"])
    if not slots or controller.ends_too_late(slots, task, model.current_time()):
        plan_again(task)
    return my_slots()[task["plan_code"]]


def my_tasks(plans, reports):
    """The user's open tasks, each with its time slots."""
    forget_closed_tasks(reports)
    tasks = controller.open_tasks(common.my_calendars(), plans, reports)
    for task in tasks:
        task["slots"] = slots_of(task)
    return tasks


def forget_closed_tasks(reports):
    """Maybe the user finished or deleted some tasks on another phone or computer."""
    closed = {*reports["plan_code"], *model.deleted_plans()}
    for plan_code in closed & {*my_times(), *tasks_in_google()}:
        forget_task(plan_code)


def forget_task(plan_code):
    """The user finished or deleted a task. So its time is free again, and no screen shows it."""
    if plan_code in tasks_in_google() and not sign_in.send_events(plan_code, []):
        state.google_problem = ("We can't reach Google Calendar right now. This task is still "
                                "there, so please delete it yourself.")
    for name in ["in_google", "times", "first_days", "first_times", "by_hand", "tasks"]:
        memory.remember(name, without(plan_code, memory.recall(name) or {}))
    if state.get("plan_result", {}).get("plan_code") == plan_code:
        del state.plan_result


def without(plan_code, tasks):
    """The same dictionary, but only with the other tasks."""
    return {code: task for code, task in tasks.items() if code != plan_code}


# ---------- When to start ----------

def ask_first_day(task):
    """The question when to start: any day from today to the latest day.

    With another answer, the task gets new time slots. We also ask if all of them are over.
    """
    now = model.current_time()
    slots = controller.slots_to_come(task["slots"], now)
    are_over = task["slots"] and not slots
    if task["start_by"] <= now.date() and not are_over:
        return  # the work has to start today, so there is nothing to choose

    key = f"first_day_{task['plan_code']}"
    state[key] = slots[0][0].date() if slots else None  # the day on which the times start now
    st.date_input(say("When do you want to start?"), value=None, min_value=now.date(),
                  max_value=max(task["start_by"], state[key] or now.date()), format="DD/MM/YYYY",
                  key=key, on_change=lambda: change_first_day(task))
    if are_over:
        st.caption(say("The planned times are over. If there is still work to do, choose a new "
                       "day."))
    else:
        st.caption(say("The earlier you start, the better. {date} is the latest day.",
                       date=common.long_date(task["start_by"])))


def change_first_day(task):
    """Runs when the user chooses another day."""
    plan_code = task["plan_code"]
    first_day = state[f"first_day_{plan_code}"]
    if first_day is None:
        return  # they emptied the field, so it gets its day back
    memory.remember("first_days", {**first_days(), plan_code: first_day.isoformat()})
    find_slots(task)


def ask_first_time(task):
    """The free times on the first day, so the user can choose one. The other days stay the same."""
    now = model.current_time()
    slots = controller.slots_to_come(task["slots"], now)
    if not slots:
        return
    first = slots[0]
    choice = controller.slots_to_choose(first, events_besides(task, [first]), now)
    if len(choice) == 1:
        return  # there is no other free time on this day

    key = f"first_time_{task['plan_code']}"
    state[key] = first
    st.pills(say("At what time?"), choice, format_func=lambda slot: f"{slot[0]:%H:%M}", key=key,
             required=True, on_change=lambda: change_first_time(task, choice), size="large")
    hours = common.count(controller.slot_hours([first]), "hour")
    note = say("You work for {hours}.", hours=hours)
    if my_events() is not None:
        note = f"{say('You are free at these times.')} {note}"
    st.caption(note)


def change_first_time(task, choice):
    """Runs when the user chooses another time on the first day.

    The choice also has the time from before, so we take out whichever of them we have now. After
    two quick taps, that is already the time of the first tap.
    """
    plan_code = task["plan_code"]
    new_slot = state[f"first_time_{plan_code}"]
    replace_slot(plan_code, choice, new_slot)
    start_from(plan_code, new_slot[0])


def start_from(plan_code, start):
    """If we look for new time slots later, such as after the sign-in, we start from here again."""
    memory.remember("first_days", {**first_days(), plan_code: start.date().isoformat()})
    memory.remember("first_times", {**first_times(), plan_code: start.time().isoformat()})


def warn_if_it_does_not_fit(task):
    """A message if we did not find enough free time for a task."""
    if not controller.has_time_for_all(task):
        st.write(say("**Some of the work does not fit into your free time.** Is there something "
                     "you can move?"))


# ---------- From here to Google Calendar and Apple Calendar ----------

def events_of(task):
    """What we put in the user's calendar: the time slots of a task to come, and its deadline."""
    name = common.task_name(task)
    deadline = say("Deadline: {task}", task=name)
    if task.get("due_time"):
        deadline = say("Deadline at {time}: {task}", time=task["due_time"], task=name)
    return controller.calendar_events(task, name, deadline, now=model.current_time())


def notes_of(task):
    """What an event in the user's calendar says about its task."""
    report_link = common.address(code=task["plan_code"])
    return "\n".join([
        say("Deadline: {date}. Plan code: {code}",
            date=common.deadline_of(task), code=task["plan_code"]),
        say("When you finish, tell us how long it took: {link}",
            link=f"{config.APP_ADDRESS}/report?{urlencode(report_link)}"),
    ])


def name_of_slot(slot):
    """A time slot on our screens, such as Monday, January 4, 17:00 to 18:30."""
    start, end = slot
    return say("{day}, {start} to {end}", day=common.long_date(start.date()),
               start=f"{start:%H:%M}", end=f"{end:%H:%M}")


def name_of_event(task, event):
    """An event of a task on our screens: one of its time slots or its deadline."""
    if event["all_day"]:
        return say("Deadline: {date}", date=common.deadline_of(task))
    return name_of_slot((event["start"], event["end"]))


def tasks_in_google():
    """What we put in the user's Google Calendar: a dictionary with a list for each plan code."""
    return memory.recall("in_google") or {}


def should_be_in_google(task):
    """The list for one task: its time slots and its deadline, as texts."""
    deadline = f"{task['deadline']} {task.get('due_time', '')}".strip()  # 2027-01-10 14:00
    return [*my_times()[task["plan_code"]], deadline]


def put_in_google(task):
    """Make Google Calendar show a task the way it is now, in place of its old events.

    If that fails, the task counts as one that is not there. Then its button comes back, and the
    user can try again.
    """
    plan_code = task["plan_code"]
    others = without(plan_code, tasks_in_google())
    # Another click can stop us in the middle. Then the next run sees this mark, and does it again
    is_there = tasks_in_google().get(plan_code, [])
    memory.remember("in_google", {**others, plan_code: [*is_there, "changing"]})
    if sign_in.send_events(plan_code, events_of(task), notes_of(task)):
        others[plan_code] = should_be_in_google(task)
    memory.remember("in_google", others)


def update_google(tasks):
    """If a task in Google Calendar has changed, such as its first day, change it there too."""
    for task in tasks:
        is_there = tasks_in_google().get(task["plan_code"])
        if is_there and is_there != should_be_in_google(task):
            put_in_google(task)


def google_part(tasks):
    """The sign-in with Google. After it, a button that puts all these tasks in Google Calendar."""
    if not sign_in.is_possible():
        return
    if sign_in.permission():
        update_google(tasks)
    sign_in.show_problem()
    if sign_in.permission() is None:  # they did not sign in, or it has just ended
        ask_to_sign_in()
        return

    now = model.current_time()
    tasks = [task for task in tasks if controller.slots_to_come(task["slots"], now)]
    missing = [task for task in tasks if task["plan_code"] not in tasks_in_google()]
    if missing:
        if st.button(say("Add it all to my Google Calendar"), icon=CALENDAR_ICON,
                     type="primary", width="stretch", size="large"):
            for task in missing:
                put_in_google(task)
            st.rerun()
    elif tasks:
        st.write(say("✅ Your work times and deadlines are in your Google Calendar, in the new "
                     "calendar **StartBy**. When you choose another day or time here, report your "
                     "time or delete a task, they change there too."))


def show_events(task):
    """The time slots of a task and its deadline.

    Without the sign-in, each one is a button that opens Google Calendar, because a link to it can
    hold only one event. The file for Apple Calendar holds them all.
    """
    events = events_of(task)
    work = [event for event in events if not event["all_day"]]
    deadline = [event for event in events if event["all_day"]]  # empty if it is over
    if not work:
        return
    if sign_in.permission():
        st.write("\n".join(f"- {name_of_event(task, event)}" for event in events))
        return

    st.write(say("**Without a sign-in:** tap a time or the deadline to add it to Google Calendar."))
    for event in work[:config.SLOTS_SHOWN] + deadline:
        st.link_button(name_of_event(task, event),
                       controller.google_calendar_link(event, notes_of(task)),
                       icon=CALENDAR_ICON, width="stretch")
    if len(work) > config.SLOTS_SHOWN:
        st.caption(say("Later, the next times appear on the screen **Calendar**."))
    st.download_button(say("Add them all to Apple Calendar"),
                       controller.calendar_file(task, events, notes_of(task)),
                       file_name=f"startby-{task['plan_code']}.ics", mime="text/calendar",
                       icon=CALENDAR_ICON, key=f"file_{task['plan_code']}", on_click="ignore",
                       width="stretch")
