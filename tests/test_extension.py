"""Tests for the Chrome extension: does it fit our app, does it read Moodle, and does it remind?

Most of them run its files with Node.js. Without Node.js, pytest skips them.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

import config

TESTS = Path(__file__).parent
EXTENSION = TESTS.parent / "extension"


def read(name):
    return (EXTENSION / name).read_text(encoding="utf-8")


MANIFEST = json.loads(read("manifest.json"))
PANEL = read("panel.js")

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")


# ---------- Does it fit our app? ----------

def test_it_shows_our_app():
    for script in [PANEL, read("background.js")]:
        assert f'STARTBY = "{config.APP_ADDRESS}/"' in script
    assert MANIFEST["content_scripts"][0]["matches"] == [f"{config.APP_ADDRESS}/*"]


def test_it_accepts_the_same_files_as_our_app():
    types = re.search(r"FILE_TYPES = (\[.*?\])", PANEL)[1]
    assert json.loads(types) == config.FILE_TYPES
    assert f"MAX_FILE_SIZE = {config.MAX_FILE_SIZE};" in PANEL


def test_it_sees_no_page_before_the_user_allows_it():
    """activeTab is the page that is open when the user presses the button, and only that one. For
    the reminders, the user can also allow all pages of their Moodle."""
    assert set(MANIFEST["permissions"]) == {"activeTab", "alarms", "notifications", "scripting",
                                            "sidePanel", "storage", "unlimitedStorage"}
    assert MANIFEST["host_permissions"] == [f"{config.APP_ADDRESS}/*"]


def test_it_keeps_its_key():
    """Chrome knows our extension by its key. With another one, a new version would not replace the
    old one: the user would have both."""
    assert hashlib.sha256(MANIFEST["key"].encode()).hexdigest().startswith("5f0646d2bf35")


@pytest.mark.parametrize("name", ["panel.js", "reminders.js"])
def test_every_text_is_there_in_both_languages(name):
    english, hebrew = [re.findall(r"^        (\w+): ", part, flags=re.MULTILINE)
                       for part in re.findall(r"^    (?:en|he): {(.*?)^    }", read(name),
                                              flags=re.MULTILINE | re.DOTALL)]
    assert english == hebrew and len(english) >= 3


# ---------- Moodle's dates ----------

def run_in_node(code, *values, files=("moodle.js",)):
    """Run files of the extension and then this line of JavaScript, which can use the values. It
    is the time of Israel there."""
    scripts = [(TESTS / name if name.startswith("pretend") else EXTENSION / name).read_text("utf-8")
               for name in files]
    scripts.append(f"const values = {json.dumps(values)};")
    scripts.append(f"console.log(JSON.stringify(await {code}));")
    answer = subprocess.run(["node", "--input-type=module"], input="\n".join(scripts),
                            capture_output=True, encoding="utf-8",
                            env={**os.environ, "TZ": "Asia/Jerusalem"})
    assert answer.returncode == 0, answer.stderr
    return json.loads(answer.stdout)


@needs_node
@pytest.mark.parametrize("text, date", [
    ("Due: Wednesday, 20 January 2027, 11:59 PM", "2027-01-20T23:59"),
    ("Due: Wednesday, January 20, 2027, 11:59 PM", "2027-01-20T23:59"),
    ("Due: Thursday, 28 January 2027, 12:00 PM", "2027-01-28T12:00"),
    ("Due: Saturday, 1 May 2027, 9:05 AM", "2027-05-01T09:05"),
    ("עד: יום רביעי, 20 ינואר 2027, 23:59", "2027-01-20T23:59"),
    ("עד: יום שני, 1 במרץ 2027, 08:30", "2027-03-01T08:30"),
    # Midnight is the end of the day before
    ("Due: Friday, 5 February 2027, 12:00 AM", "2027-02-04T23:59"),
    ("עד: יום שישי, 1 ינואר 2027, 00:00", "2026-12-31T23:59"),
    ("Due: Friday, 5 February 2027, 12:30 AM", "2027-02-05T00:30"),
])
def test_it_reads_a_date(text, date):
    assert run_in_node("asDeadline(readDate(values[0]))", text) == date


@needs_node
@pytest.mark.parametrize("text", ["", "Due: soon", "Due: 20 January", "Due: January 2027, 11:59 PM"])
def test_a_text_without_a_full_date_gives_nothing(text):
    assert run_in_node("readDate(values[0])", text) is None


def deadline_on(*lines):
    """What the extension finds on a page with these dates. A date is a pair: its label and text."""
    return run_in_node("""(() => {
        globalThis.document = { querySelectorAll: () => values.map(([label, text]) => (
            { textContent: label, parentElement: { textContent: label + " " + text } })) };
        return findDeadline() && asDeadline(findDeadline());
    })()""", *lines)


@needs_node
@pytest.mark.parametrize("opening, due", [
    ("Opened:", "Due:"), ("Opens:", "Closes:"), ("נפתח:", "עד:"), ("תאריך פתיחה:", "מועד הגשה:")])
def test_the_deadline_is_not_the_day_when_the_homework_opens(opening, due):
    first, last = (opening, "1 January 2027, 8:00 AM"), (due, "20 January 2027, 11:59 PM")
    assert deadline_on(first, last) == "2027-01-20T23:59"
    assert deadline_on(first) is None


@needs_node
@pytest.mark.parametrize("address, name", [
    ("https://moodle.example/pluginfile.php/13/mod_assign/introattachment/0/100%25%20%231.pdf"
     "?forcedownload=1", "100% #1.pdf"),
    ("https://moodle.example/pluginfile.php?file=%2F13%2Fmod_assign%2Fintro%2F0%2F%D7%AA.pdf", "ת.pdf"),
])
def test_it_reads_the_name_of_a_file_from_its_address(address, name):
    assert run_in_node("nameOfFile(values[0])", address) == name


# ---------- Questions for Moodle ----------

MOODLE = "https://moodle.example"
HOMEWORK = f"{MOODLE}/mod/assign/view.php?id=3"
OPEN_HOMEWORK = "core_calendar_get_action_events_by_timesort"  # what the extension asks Moodle
COURSE_PAGE = "core_courseformat_get_state"


def on_the_page(code, answers, date="Due: 5 May 2027, 14:30", page=HOMEWORK, files=(), title=None):
    """Run this line on the page of a homework in a pretend Moodle, which has these answers. The
    page shows this date and these files. title is the one below the large title, if there is one."""
    return run_in_node("""(() => {
        const parts = {
            "h1": { innerText: "Title on the page" },
            "#intro .no-overflow": { innerText: " Solve it. " },
            'a[href$="/course/view.php?id=2"]': { title: "Course on the page" },
            "#region-main > h2, [role=main] > h2": values[4] && { innerText: values[4] },
        };
        const links = values[3].map((href) => ({ href, textContent: "" }));
        const due = { textContent: "Due:", parentElement: { textContent: values[2] } };
        globalThis.location = new URL(values[1]);
        globalThis.document = {
            head: { innerHTML: `M.cfg = {"wwwroot":"${location.origin}","sesskey":"k"};` },
            documentElement: { lang: "en" }, body: { className: "course-2 cmid-3" },
            querySelector: (name) => parts[name] ?? null,
            querySelectorAll: (name) => name.includes("activity-dates") ? [due] : links,
        };
        globalThis.DOMParser = class {
            parseFromString(text) { return { body: { textContent: text.replace("&amp;", "&") } }; }
        };
        globalThis.fetch = async (address, { body }) => (
            { json: async () => [values[0][JSON.parse(body)[0].methodname]] });
        return %s;
    })()""" % code, answers, page, date, files, title)


def make_events(count, hour=14):
    """Moodle's list with so many open homework. The last one is the homework on the page."""
    last = datetime(2027, 1, 20, hour, tzinfo=ZoneInfo("Asia/Jerusalem"))
    return {"error": False, "data": {"events": [
        {"activityname": f"Exercise {number}", "course": {"fullname": "R&amp;D"},
         "url": f"{MOODLE}/mod/assign/view.php?id={number + 4 - count}",
         "timesort": (last - timedelta(days=count - 1 - number)).timestamp()}
        for number in range(count)]}}


@needs_node
def test_it_finds_the_homework_that_is_open():
    found = on_the_page("openHomework()", {OPEN_HOMEWORK: make_events(2)})
    assert found["root"] == MOODLE
    assert found["open"][1] == {"address": HOMEWORK, "title": "Exercise 1", "course": "R&D",
                                "due": 1_800_446_400_000}
    assert found["until"] > found["open"][1]["due"]  # the list is complete
    found = on_the_page("openHomework()", {OPEN_HOMEWORK: make_events(50)})
    assert found["until"] == found["open"][-1]["due"]  # there can be more after this one


@needs_node
@pytest.mark.parametrize("answer", [{"error": True}, None])
def test_if_moodle_does_not_answer_we_know_nothing_about_the_other_homework(answer):
    assert on_the_page("openHomework()", {OPEN_HOMEWORK: answer}) is None


@needs_node
def test_it_reads_the_homework_on_the_page():
    found = on_the_page("readHomework()", {OPEN_HOMEWORK: make_events(3)})
    assert found == {"address": HOMEWORK, "title": "Exercise 2", "course": "R&D", "text": "Solve it.",
                     "deadline": "2027-01-20T14:00", "isFolder": False, "files": [], "nearby": []}
    found = on_the_page("readHomework()", {OPEN_HOMEWORK: make_events(3, hour=0)})
    assert found["deadline"] == "2027-01-19T23:59"  # midnight is the end of the day before
    # After handing it in, it is not in the list any more
    found = on_the_page("readHomework()", {OPEN_HOMEWORK: make_events(0)})
    assert [found[name] for name in ["title", "course", "deadline"]] == [
        "Title on the page", "Course on the page", "2027-05-05T14:30"]
    assert on_the_page("readHomework()", {}, date="")["deadline"] == ""
    # In some looks of Moodle, the large title is the course
    assert on_the_page("readHomework()", {}, title="Exercise 2")["title"] == "Exercise 2"


@needs_node
@pytest.mark.parametrize("kind, count, is_folder", [
    ("assign", 2, False), ("folder", 2, True), ("folder", 1, False)])
def test_a_folder_has_files_for_more_than_one_homework(kind, count, is_folder):
    files = [f"{MOODLE}/pluginfile.php/5/mod_{kind}/content/0/{n}.pdf" for n in range(count)]
    found = on_the_page("readHomework()", {}, page=f"{MOODLE}/mod/{kind}/view.php?id=3", files=files)
    assert [file["name"] for file in found["files"]] == ["0.pdf", "1.pdf"][:count]
    assert found["isFolder"] is is_folder


@needs_node
def test_it_finds_the_files_in_the_same_part_of_the_course():
    parts = [("assign", 3, 1, "Exercise 2"), ("resource", 7, 1, "Exercise 2 &amp; 3"),
             ("resource", 8, 1, "Lecture"), ("resource", 9, 2, "Exercise 2"), ("forum", 10, 1, "News")]
    course = {"cm": [{"url": f"{MOODLE}/mod/{kind}/view.php?id={number}", "sectionid": section,
                      "name": name} for kind, number, section, name in parts]}
    found = on_the_page("readHomework()", {
        OPEN_HOMEWORK: make_events(3), COURSE_PAGE: {"error": False, "data": json.dumps(course)}})
    assert found["nearby"] == [
        {"address": f"{MOODLE}/mod/resource/view.php?id=7&redirect=1", "name": "Exercise 2 & 3",
         "isLikely": True},
        {"address": f"{MOODLE}/mod/resource/view.php?id=8&redirect=1", "name": "Lecture",
         "isLikely": False}]


@needs_node
@pytest.mark.parametrize("title, name, is_same", [
    ("Exercise 1", "Exercise 1 (part a)", True), ("Hand in: exercise 1", "Exercise 1", True),
    ("תרגיל 3", "תרגיל בית 3", True), ("Exercise 1", "Exercise 10", False),
    ("Exercise 1", "Lecture 1", False), ("Exercise 1", "...", False),
])
def test_it_ticks_the_file_with_the_same_name(title, name, is_same):
    assert run_in_node("isSameName(values[0], values[1])", title, name) is is_same


# ---------- Reminders ----------

NOW = "2027-01-04T10:00:00+02:00"  # a Monday


def make_task(due, **others):
    """A task the way StartBy keeps it in the browser. See remember_task in views/times.py."""
    return {"name": "🧮 Problem set, Calculus I", "deadline": "some day", "due": due, **others}


def reminders(tasks=None, due=None, handed_in=()):
    """The reminders at 10:00 on Monday, January 4: pairs with their id and their page.

    due is the deadline of one open homework in Moodle.
    """
    code = """findReminders(new Date(values[0]).getTime(), {
        tasks: values[1], handedIn: values[3], language: "en",
        open: values[2] ? [{ address: values[4], due: Date.parse(values[2]) }] : [],
    }).map(({ id, page }) => [id, page])"""
    return run_in_node(code, NOW, tasks or {}, due, handed_in, HOMEWORK, files=["reminders.js"])


@needs_node
@pytest.mark.parametrize("due, kind", [
    ("2027-01-04T09:00:00+02:00", "report"),  # it is over
    ("2027-01-04T18:00:00+02:00", "soon"),
    ("2027-01-06T00:00:00+02:00", "soon"),  # the end of tomorrow
    ("2027-01-06T08:00:00+02:00", None),
])
def test_a_planned_task_gets_a_reminder_before_and_after_its_deadline(due, kind):
    found = reminders({"AB2CD": make_task(due)})
    assert [id.split()[0] for id, page in found] == ([kind] if kind else [])
    assert [page for id, page in found] == ({"report": ["report?code=AB2CD"], "soon": ["calendar"]}
                                            .get(kind, []))


@needs_node
def test_right_after_the_user_hands_it_in_we_ask_how_long_it_took():
    tasks = {"AB2CD": make_task("2027-01-20T14:00:00+02:00", homework=HOMEWORK, title="Exercise",
                                course="Calculus")}
    assert reminders(tasks) == []
    assert reminders(tasks, handed_in=[HOMEWORK]) == [["report AB2CD", "report?code=AB2CD"]]


@needs_node
@pytest.mark.parametrize("due, kind", [
    ("2027-01-05T23:59:00+02:00", "soon"), ("2027-01-17T23:59:00+02:00", "plan"),
    ("2027-01-25T23:59:00+02:00", None), ("2027-01-03T23:59:00+02:00", None),
])
def test_homework_in_moodle_that_is_not_planned_gets_a_reminder(due, kind):
    found = reminders(due=due)
    assert [(id.split()[0], page) for id, page in found] == ([(kind, HOMEWORK)] if kind else [])


@needs_node
def test_a_planned_homework_is_not_there_twice():
    due = "2027-01-05T12:00:00+02:00"
    found = reminders({"AB2CD": make_task(due, homework=HOMEWORK)}, due)
    assert len(found) == 1 and found[0][1] == HOMEWORK


@needs_node
@pytest.mark.parametrize("language, due, text", [
    ("en", "2027-01-20T23:59:00", "Wednesday, January 20, 23:59"),
    ("he", "2027-01-20T14:30:00", "יום רביעי, 20 בינואר, 14:30"),
])
def test_it_writes_a_deadline(language, due, text):
    code = "longDate(new Date(values[0]).getTime(), values[1])"
    assert run_in_node(code, due, language, files=["reminders.js"]) == text


@needs_node
@pytest.mark.parametrize("course, name", [("Calculus", "Exercise 1, Calculus"), ("", "Exercise 1")])
def test_it_names_a_homework_and_its_course(course, name):
    code = "inCourse({ title: 'Exercise 1', course: values[0] })"
    assert run_in_node(code, course, files=["reminders.js"]) == name


@needs_node
def test_reminders_of_the_same_kind_share_a_notification():
    found = [{"kind": "plan", "id": f"plan {number}", "text": f"Exercise {number}",
              "page": f"https://moodle.example/mod/assign/view.php?id={number}"} for number in range(5)]
    found.append({"kind": "report", "id": "report AB2CD", "text": "Essay", "page": "report?code=AB2CD"})
    report, plan = run_in_node("asNotifications(values[0], 'en')", found, files=["reminders.js"])
    assert report["id"] == "report report?code=AB2CD" and report["title"] == "How long did it take?"
    assert plan["id"] == "plan https://moodle.example/my/"
    assert plan["message"] == ("Exercise 0\nExercise 1\nExercise 2\n+2\n"
                               "Press here, and StartBy tells you.")


def in_background(code, *values):
    """Run this code with background.js in a pretend Chrome."""
    return run_in_node(f"(async () => {{ {code} }})()", *values,
                       files=["pretend_chrome.js", "reminders.js", "background.js"])


@needs_node
def test_homework_that_is_not_open_any_more_is_handed_in():
    code = """
        const hour = 60 * 60 * 1000, now = Date.now();
        const homework = (address, hours) => ({ address, due: now + hours * hour });
        const list = (until, ...open) => {
            inMoodle = { root: "https://a", language: "he", open, until: now + until * hour };
        };
        list(99, ...[9, 20, 30].map((hours, number) => homework(`https://a/mod/${number + 1}`, hours)));
        await readMoodle(1);
        kept.open.push(homework("https://a/mod/over", -1), homework("https://a/2027/mod/1", 9));
        const answers = [[...kept.handedIn]];
        list(25, homework("https://a/mod/2", 20));  // 1 is gone, and 3 is too far in the list
        await readMoodle(1);
        answers.push([...kept.handedIn], kept.open.map(({ address }) => address), kept.language);
        list(99, homework("https://a/mod/1", 9));  // the user has taken it back
        await readMoodle(1);
        answers.push([...kept.handedIn]);
        inMoodle = null;  // this page is not Moodle
        answers.push(await readMoodle(1), kept.open.length);
        return answers;"""
    assert in_background(code) == [
        [], ["https://a/mod/1"], ["https://a/2027/mod/1", "https://a/mod/2"], "he",
        ["https://a/mod/2"], False, 2]


@needs_node
def test_every_reminder_comes_only_once():
    code = """
        const due = Date.now() + 10 * 24 * 60 * 60 * 1000;
        const open = ["1", "2"].map((id) => ({ address: `https://a/${id}`, due }));
        kept.open = open.slice(0, 1);
        kept.language = "en";
        await remind();
        await remind();
        kept.open = open;
        await remind();
        kept.tasks = { AB2CD: { homework: "https://a/3", due: new Date(due).toISOString() } };
        await remind();
        kept.tasks = {};  // the user has reported it, and it is still open in Moodle
        kept.open = [{ address: "https://a/3", due }];
        await remind();
        return shown.map(({ id }) => id);"""
    assert in_background(code) == ["plan https://a/1", "plan https://a/2"]


# ---------- The panel ----------

def in_panel(code, *values):
    """Run this code with panel.js in a pretend Chrome."""
    return run_in_node(f"(async () => {{ {code} }})()", *values,
                       files=["pretend_chrome.js", "pretend_panel.js", "panel.js"])


@needs_node
def test_a_press_counts_only_in_its_own_window():
    code = """
        const press = { newValue: { tabId: 7 } };
        const answers = [parts.startby.src, "homework" in kept];
        for (const changes of [{ 2: press }, { 1: {} }, { 1: press }]) {
            tellPanel(changes);
            answers.push(reloads);
        }
        return answers;"""
    # Without a press it shows the calendar. Then it starts again, so nothing is left from before
    assert in_panel(code) == [f"{config.APP_ADDRESS}/calendar?embed=true&lang=en", False, 0, 0, 1]


@needs_node
def test_the_panel_does_not_wait_for_every_picture_on_the_page():
    code = """
        const tabs = [{ status: "loading", pendingUrl: "https://moodle.example" }, { status: "loading" }];
        chrome.tabs.get = async () => tabs.shift();
        await isThere(7);
        return tabs.length;"""
    assert in_panel(code) == 0


def make_homework(**others):
    """What moodle.js tells the panel about a homework."""
    return {"address": HOMEWORK, "title": "Exercise 1", "course": "R&D", "deadline": "", "text": "",
            "isFolder": False, "files": [], "nearby": [], **others}


@needs_node
@pytest.mark.parametrize("files, in_link, in_storage", [
    ([{"address": "1.pdf", "name": "1.pdf"}], "x" * 500, ""), ([], "", "x" * 600)])
def test_the_words_of_the_teacher_come_to_startby_too(files, in_link, in_storage):
    """Next to a file they travel in the link, which has no room for more. Without a file, they are
    the homework, and startby.js puts them in the form."""
    code = """
        await bringToStartBy(7, values[0]);
        return [new URL(parts.startby.src).searchParams.get("text"), kept.homework.text];"""
    assert in_panel(code, make_homework(files=files, text="x" * 600)) == [in_link, in_storage]


@needs_node
def test_from_a_folder_the_user_chooses_the_homework():
    files = [{"address": name, "name": name} for name in ["1.pdf", "2.pdf", "3.pdf"]]
    folder = make_homework(title="All exercises", isFolder=True, files=files)
    code = """
        kept.tasks = { AB2CD: { homework: values[0].address } };  // another file has a plan already
        chrome.tabs.get = async () => ({});
        inMoodle = { homework: values[0], language: "en", isMoodle: true, site: "https://a" };
        await showHomework(7);
        const boxes = parts.files.inside.map((label) => label.inside[0]);
        boxes[1].checked = true;
        parts.plan.onclick();
        await new Promise((done) => setTimeout(done, 50));
        const link = new URL(parts.startby.src).searchParams;
        return [boxes.length, kept.homework.files.map(({ name }) => name), link.get("title")];"""
    assert in_panel(code, folder) == [3, ["2.pdf"], "2.pdf"]
