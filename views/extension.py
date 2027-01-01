"""VIEW: how to get our Chrome extension for Moodle: a button to download it, and every step."""

import streamlit as st

import config
import model
from views import common
from views.common import say

state = st.session_state


def show_picture(name, width="stretch"):
    """A picture of Chrome, with its buttons in the user's language."""
    language = "he" if state.hebrew else "en"
    st.image(common.PICTURES / "extension" / f"{name}_{language}.png", width=width)


common.banner("extension", say("StartBy for Moodle"))

with common.card("download"):
    st.write(say("Is your homework in Moodle? Then you don't have to upload it. Press our clock next "
                 "to a homework, and StartBy opens beside it with everything filled in: the files, "
                 "the deadline and the course. It can also remind you of your deadlines."))
    st.download_button(say("Download the Chrome extension"), model.pack_extension(),
                       "startby-extension.zip", "application/zip", on_click="ignore",
                       type="primary", width="stretch", size="large")
    st.caption(say("It is free. It works in Chrome on a computer, but not on a phone. What it sees and "
                   "what it keeps is on the page **Privacy and terms**."))
    st.write(say("To open this page on your computer, or to send it to a friend, use this address:"))
    st.code(config.APP_ADDRESS + "/extension" + ("?lang=he" if state.hebrew else ""), language=None,
            wrap_lines=True)

with common.card("steps"):
    st.subheader(say("How to install it"))
    st.write(say("**1.** In Chrome on your computer, press the button above."))
    st.write(say("**2.** Open a new tab, and go to this address. A website can't open it for you."))
    st.code("chrome://extensions", language=None)
    st.write(say("**3.** Turn on **Developer mode** in the top corner. Leave it on, because Chrome "
                 "turns our extension off without it."))
    show_picture("developer_mode", width=470)
    st.write(say("**4.** Press the arrow at the top of Chrome, and drag the file from there onto the "
                 "page. Let go of it when Chrome says **Drop to install**."))
    show_picture("drop", width=470)
    st.write(say("**5.** Open a homework in Moodle, and press our clock at the top of Chrome. If you "
                 "don't see it, press the puzzle piece, and then the pin next to **StartBy for "
                 "Moodle**."))
    show_picture("panel")

    with st.expander(say("Something doesn't work"), icon="🔧"):
        st.write(say("**Chrome doesn't take the file:** unpack it. Then press **Load unpacked** on "
                     "the same page, and choose the unpacked folder. Don't delete this folder, "
                     "because Chrome reads the extension from there."))
        st.write(say("**Chrome warns you about the file:** few people have downloaded it so far, so "
                     "Chrome doesn't know it. You can still choose to keep it."))
        st.write(say("**You can't turn on Developer mode:** maybe your university or your employer "
                     "manages this computer. Try it on your own one."))
    with st.expander(say("Get a new version"), icon="✨"):
        st.write(say("Download the file again, and drag it onto the same page. It replaces the old "
                     "version, and your reminders stay on."))
