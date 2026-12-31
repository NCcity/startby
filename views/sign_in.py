"""The sign-in with Google. The app also works without it.

Google asks the user in its own window. Then this phone or computer remembers the permission, so
they sign in only once. StartBy sees when they are busy, and it can put their work times in a
calendar of its own in their Google Calendar.
"""

import streamlit as st

import config
import google_account
import model
from views import common, memory
from views.common import say

state = st.session_state

# The button. Google's own script opens the window, and gives us a code if the user agrees.
BUTTON = f"<button>{(common.PICTURES / 'google.svg').read_text()}<span></span></button>"
STYLE = """
button {
    display: flex;
    justify-content: center;
    align-items: center;
    gap: 0.6rem;
    width: 100%;
    min-height: 3rem;
    border: 1px solid #747775;
    border-radius: 1rem;
    background: white;
    color: #1f1f1f;
    font: 500 1rem Roboto, Arial, sans-serif;
    cursor: pointer;
}
button:hover {
    background: #f2f2f2;
}
"""
SCRIPT = """
export default function({ data, parentElement, setStateValue, setTriggerValue }) {
    if (!document.querySelector("#google-script")) {
        const script = document.createElement("script");
        script.id = "google-script";
        script.src = "https://accounts.google.com/gsi/client";
        document.head.append(script);
    }
    const button = parentElement.querySelector("button");
    const label = button.querySelector("span");
    label.textContent = data.label;
    button.value = data.used_code;
    button.disabled = false;

    // A phone may cut the connection to our app while Google's window is open. So we repeat the
    // code until Python has used it, or until the button is gone because the user is signed in.
    const send = (code) => {
        if (button.value === code || !button.isConnected) return;
        label.textContent = data.waiting;
        button.disabled = true;
        setStateValue("code", code);
        setTimeout(send, 3000, code);
    };
    const failed = () => setTriggerValue("failed", true);

    button.onclick = () => {
        if (!window.google?.accounts) return failed();
        google.accounts.oauth2.initCodeClient({
            client_id: data.client_id,
            scope: data.scopes,
            ux_mode: "popup",
            callback: (answer) => answer.code ? send(answer.code) : failed(),
            error_callback: failed,
        }).requestCode();
    };
}
"""
google_button = st.components.v2.component("google_button", html=BUTTON, css=STYLE, js=SCRIPT)


# ---------- The permission ----------

def is_possible():
    """Does our app have a client at Google? Without it, there is no button."""
    return google_account.our_client() is not None


def permission():
    """The permission of this user, or None if they did not sign in."""
    return memory.recall("google") if is_possible() else None


def show_button():
    """The button for the sign-in. The answer is True right after the user signed in."""
    answer = google_button(
        key="google",
        data={
            "label": say("Sign in with Google"),
            "waiting": say("One moment..."),
            "used_code": state.get("used_code", ""),
            "client_id": google_account.our_client()["client_id"],
            "scopes": " ".join(config.GOOGLE_SCOPES),
        },
        on_code_change=lambda: None,
        on_failed_change=lambda: None,
    )
    st.caption(say("You sign in only once on this phone or computer. StartBy then sees when you are "
                   "busy, but not what your events are about, and it can add your work times and "
                   "deadlines to your Google Calendar."))
    if answer.failed:
        st.error(say("You are not signed in yet. Try again, and if no window opens, allow this "
                     "site to open one."))
    if not answer.code or answer.code == state.get("used_code"):
        return False
    try:
        with st.spinner(say("One moment...")):
            memory.remember("google", google_account.sign_in(answer.code))
    except model.CalendarError as error:
        remember_problem(error)
    state.used_code = answer.code
    if permission() is None:
        st.rerun()  # so the button hears that we used the code, and the user sees the problem
    return True


def sign_out():
    """End the permission at Google, and forget it here too."""
    google_account.sign_out(permission())
    memory.remember("google", None)


# ---------- If something goes wrong ----------

def remember_problem(error):
    """Keep the message for the user. If the permission has ended, the button comes back."""
    state.google_problem = str(error)
    if isinstance(error, google_account.SignInEnded):
        memory.remember("google", None)


def show_problem():
    """Show the last message, but only once."""
    if "google_problem" in state:
        st.error(say(state.pop("google_problem")))


# ---------- The user's Google Calendar ----------

def busy_times():
    """When the user is busy, going by their Google Calendar. Without the sign-in, an empty list."""
    if permission() is None:
        return []
    try:
        return google_account.busy_times(permission())
    except model.CalendarError as error:
        remember_problem(error)
        raise


def send_events(plan_code, events, notes=""):
    """Put these events of a task in Google Calendar, in place of its old ones.

    The answer says if it worked. If not, show_problem tells the user why.
    """
    if permission() is None:
        return False
    try:
        with st.spinner(say("One moment...")), google_account.one_at_a_time(permission()):
            # If the user has already clicked again, Streamlit stops this run at permission()
            google_account.replace_events(permission(), plan_code, events, notes)
        return True
    except model.CalendarError as error:
        remember_problem(error)
        return False
