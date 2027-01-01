"""VIEW: what happens to the user's data, and the terms. Google asks for them for its sign-in."""

import streamlit as st

from views import common
from views.common import say

TEXTS = {
    "What we save":
        "When you plan or report a task, we save what you tell us about it: the course, the kind of "
        "task, the dates and the hours, with a random code. We don't ask for names, emails, student "
        "numbers or grades. We are students, and these numbers are for our course project, so they "
        "are also in its [public files](https://github.com/NCcity/startby/tree/main/data).",
    "Your assignment":
        "Google's AI reads it to work out the time, and Google may use it to improve its products. "
        "We don't save it.",
    "If you use our Chrome extension":
        "When you press its button on the page of a homework in Moodle, it brings the homework to "
        "StartBy: its files or its text, its title, its course and its deadline. It works with the "
        "sign-in that you already have, and it doesn't see your password. Google's AI gets the title "
        "and the name of the course too, but we don't save them.\n\n"
        "For the reminders, it keeps a list of your open homework in your browser. If you press "
        "**Remind me of homework in Moodle**, it also looks for new homework whenever you open a "
        "page of your Moodle. To delete the list, remove the extension.",
    "What stays in your browser":
        "This phone or computer remembers your courses, your tasks with their deadlines, your work "
        "times, your free hours and the connection to your calendar. To delete them, delete the data "
        "of this site in your browser.",
    "If you connect a calendar with its link":
        "We only look at when your events start and end, and we save nothing.",
    "If you sign in with Google":
        "You let StartBy do three things:\n"
        "1. See the list of your calendars, and when you are busy in them. We don't see what your "
        "events are about.\n"
        "2. Make one new calendar with the name StartBy.\n"
        "3. Add your work times and deadlines to this new calendar, and change or delete them. "
        "StartBy can't change your other calendars.\n\n"
        "We use this only to find free time and to add your work times and deadlines. The list of "
        "your calendars contains your email address, but we don't save the list or anything else "
        "from your calendars. We don't give it to anybody, and we don't use it for ads or to train an AI. "
        "To end it, press **Disconnect** on the screen **Plan a task**, or remove StartBy in your "
        "[Google account](https://myaccount.google.com/connections). The calendar StartBy stays in "
        "your Google Calendar until you delete it there.",
    "Terms of use":
        "StartBy is a free student project. Its times are only estimates, so check your deadlines "
        "yourself. We can't promise that the app always works or that it keeps your tasks.",
    "Questions?":
        "Write to us on [GitHub](https://github.com/NCcity/startby/issues).",
}

common.banner("saved", say("Privacy and terms"))
with common.card("privacy"):
    for title, text in TEXTS.items():
        st.subheader(say(title))
        st.write(say(text))
