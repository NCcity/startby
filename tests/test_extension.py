"""Tests for the Chrome extension: does it fit our app, and does it read Moodle's dates?

The tests of the dates run the file moodle.js with Node.js. Without Node.js, pytest skips them.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import config

EXTENSION = Path(__file__).parent.parent / "extension"
MANIFEST = json.loads((EXTENSION / "manifest.json").read_text())
POPUP = (EXTENSION / "popup.js").read_text()

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")


# ---------- Does it fit our app? ----------

def test_it_opens_our_app():
    assert f'STARTBY = "{config.APP_ADDRESS}/"' in POPUP
    assert MANIFEST["content_scripts"][0]["matches"] == [f"{config.APP_ADDRESS}/*"]


def test_it_accepts_the_same_files_as_our_app():
    types = re.search(r"FILE_TYPES = (\[.*?\])", POPUP)[1]
    assert json.loads(types) == config.FILE_TYPES
    assert f"MAX_FILE_SIZE = {config.MAX_FILE_SIZE};" in POPUP


def test_it_sees_no_page_before_the_user_presses_its_button():
    """activeTab is the page that is open when the user presses the button, and only that one."""
    assert set(MANIFEST["permissions"]) == {"activeTab", "scripting", "storage", "unlimitedStorage"}
    assert "host_permissions" not in MANIFEST


def test_every_text_is_there_in_both_languages():
    english, hebrew = [re.findall(r"^        (\w+): ", part, flags=re.MULTILINE)
                       for part in re.findall(r"^    (?:en|he): {(.*?)^    }", POPUP,
                                              flags=re.MULTILINE | re.DOTALL)]
    assert english == hebrew and "noHomework" in english


# ---------- Moodle's dates ----------

def run_in_node(script, *values):
    """Run moodle.js and then this line of JavaScript. The line can use the values."""
    code = (EXTENSION / "moodle.js").read_text()
    code += f"\nconst values = {json.dumps(values)};\nconsole.log(JSON.stringify({script}));"
    answer = subprocess.run(["node", "-"], input=code, capture_output=True, encoding="utf-8")
    assert answer.returncode == 0, answer.stderr
    return json.loads(answer.stdout)


@needs_node
@pytest.mark.parametrize("text, day, hour", [
    ("Due: Wednesday, 20 January 2027, 11:59 PM", "2027-01-20", "23:59"),
    ("Due: Wednesday, January 20, 2027, 11:59 PM", "2027-01-20", "23:59"),
    ("Due: Thursday, 28 January 2027, 12:00 PM", "2027-01-28", "12:00"),
    ("Due: Saturday, 1 May 2027, 9:05 AM", "2027-05-01", "09:05"),
    ("עד: יום רביעי, 20 ינואר 2027, 23:59", "2027-01-20", "23:59"),
    ("עד: יום שני, 1 במרץ 2027, 08:30", "2027-03-01", "08:30"),
    # Midnight is the end of the day before
    ("Due: Friday, 5 February 2027, 12:00 AM", "2027-02-04", "24:00"),
    ("עד: יום שישי, 1 ינואר 2027, 00:00", "2026-12-31", "24:00"),
    ("Due: Friday, 5 February 2027, 12:30 AM", "2027-02-05", "00:30"),
])
def test_it_reads_a_date(text, day, hour):
    assert run_in_node("readDate(values[0])", text) == {"day": day, "hour": hour}


@needs_node
@pytest.mark.parametrize("text", ["", "Due: soon", "Due: 20 January", "Due: January 2027, 11:59 PM"])
def test_a_text_without_a_full_date_gives_nothing(text):
    assert run_in_node("readDate(values[0])", text) is None


def deadline_on(*lines):
    """What the extension finds on a page with these dates. A date is a pair: its label and text."""
    return run_in_node("""(() => {
        globalThis.document = { querySelectorAll: () => values.map(([label, text]) => (
            { textContent: label, parentElement: { textContent: label + " " + text } })) };
        return findDeadline();
    })()""", *lines)


@needs_node
@pytest.mark.parametrize("opening, due", [
    ("Opened:", "Due:"), ("Opens:", "Closes:"), ("נפתח:", "עד:"), ("תאריך פתיחה:", "מועד הגשה:")])
def test_the_deadline_is_not_the_day_when_the_homework_opens(opening, due):
    first, last = (opening, "1 January 2027, 8:00 AM"), (due, "20 January 2027, 11:59 PM")
    assert deadline_on(first, last)["day"] == "2027-01-20"
    assert deadline_on(first) is None


@needs_node
@pytest.mark.parametrize("address, name", [
    ("https://moodle.example/pluginfile.php/13/mod_assign/introattachment/0/100%25%20%231.pdf"
     "?forcedownload=1", "100% #1.pdf"),
    ("https://moodle.example/pluginfile.php?file=%2F13%2Fmod_assign%2Fintro%2F0%2F%D7%AA.pdf", "ת.pdf"),
])
def test_it_reads_the_name_of_a_file_from_its_address(address, name):
    assert run_in_node("nameOfFile(values[0])", address) == name
