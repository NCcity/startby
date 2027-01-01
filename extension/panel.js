// The panel next to the page. It reads the homework in Moodle and shows StartBy with it, so the
// user stays on the page.

const STARTBY = "https://startby-app.streamlit.app/";
const FILE_TYPES = ["pdf", "jpg", "jpeg", "png", "webp"];  // what StartBy can read, as in config.py
const MAX_FILE_SIZE = 20;  // in megabytes, as in config.py

const TEXTS = {
    en: {
        wait: "Reading the homework in Moodle...",
        noHomework: "Open the page of one homework in Moodle, and press our clock again. These are "
            + "your tasks:",
        isPlanned: "You already planned this homework. You find it here:",
        choose: "There is no file on the page of this homework, but there are these in the same "
            + "part of the course. Tick the homework, or nothing if it is not here:",
        plan: "Plan it",
        noFiles: "There is no PDF and no picture on this page. Please add the homework yourself:",
        wrongType: "StartBy can only read PDFs and pictures. If you need this file, save it as a "
            + "PDF and add it yourself: ",
        tooBig: "This file is bigger than 20 MB: ",
        noAnswer: "Moodle did not give us this file. Please add it yourself: ",
        remind: "🔔 Remind me of homework in Moodle",
        remindersOn: "Reminders are on. When you open Moodle, we look at which homework is open.",
    },
    he: {
        wait: "קוראים את המטלה ב-Moodle...",
        noHomework: "פתחו ב-Moodle את העמוד של מטלה אחת, ולחצו שוב על השעון שלנו. אלה המטלות שלכם:",
        isPlanned: "כבר תכננתם את המטלה הזאת. היא נמצאת כאן:",
        choose: "אין קובץ בעמוד של המטלה, אבל יש את הקבצים האלה באותו חלק של הקורס. סמנו את "
            + "המטלה, או השאירו ריק אם היא לא כאן:",
        plan: "לתכנן",
        noFiles: "אין בעמוד הזה PDF או תמונה. הוסיפו את המטלה בעצמכם:",
        wrongType: "StartBy יודע לקרוא רק PDF ותמונות. אם צריך את הקובץ הזה, שמרו אותו כ-PDF "
            + "והוסיפו אותו בעצמכם: ",
        tooBig: "הקובץ הזה גדול מ-20 מגה-בייט: ",
        noAnswer: "לא קיבלנו את הקובץ הזה מ-Moodle. הוסיפו אותו בעצמכם: ",
        remind: "🔔 תזכירו לי מטלות מ-Moodle",
        remindersOn: "התזכורות פועלות. כשתפתחו את Moodle, נבדוק אילו מטלות פתוחות.",
    },
};

const [message, filesPart, planButton, remindButton, startby] =
    ["message", "files", "plan", "remind", "startby"].map((id) => document.getElementById(id));
let texts, language;
let lastPress;  // the last one that we showed


// ---------- What the user pressed ----------

/** background.js writes down what the user pressed: our button on a page, or a reminder. */
async function show(press) {
    if (press.at === lastPress) return;
    lastPress = press.at;
    chrome.storage.session.remove("press");  // so it does not come again when the panel opens later

    useLanguage((await chrome.storage.local.get("language")).language);
    if (press.tabId) await showHomework(press.tabId);
    else openStartBy(press.screen);
}

function useLanguage(code) {
    language = (code ?? navigator.language).startsWith("he") ? "he" : "en";
    texts = TEXTS[language];
    document.documentElement.lang = language;
    document.documentElement.dir = language === "he" ? "rtl" : "ltr";
}

/** Show a screen of StartBy. The values go into the link, and StartBy fills them in. */
function openStartBy(screen, values = {}) {
    const link = new URL(screen, STARTBY);
    const all = { embed: "true", lang: language, ...values };
    for (const [name, value] of Object.entries(all)) link.searchParams.set(name, value);
    startby.src = link.href;
}


// ---------- The homework on the page ----------

/** Run one function of moodle.js in the page, and return its answer. */
async function inPage(tabId, func, ...args) {
    const [{ result }] = await chrome.scripting.executeScript({ target: { tabId }, func, args });
    return result;
}

async function showHomework(tabId) {
    tell(texts.wait);
    filesPart.replaceChildren();
    planButton.hidden = remindButton.hidden = true;
    startby.removeAttribute("src");

    let page;
    try {
        await isLoaded(tabId);
        await chrome.scripting.executeScript({ target: { tabId }, files: ["moodle.js"] });
        page = await inPage(tabId, () => readPage());
    } catch {
        page = null;  // Chrome lets no extension into this page, such as its own settings
    }
    if (page) useLanguage(page.language);
    if (page?.isMoodle) offerReminders(page.site);

    const homework = page?.homework;
    const { tasks = {} } = await chrome.storage.local.get("tasks");
    if (!homework) {
        tell(texts.noHomework);
        openStartBy("calendar");
    } else if (Object.values(tasks).some((task) => task.homework === homework.address)) {
        tell(texts.isPlanned);
        openStartBy("calendar");
    } else if (homework.nearby.length) {
        chooseFiles(tabId, homework);
    } else {
        bringToStartBy(tabId, homework);
    }
}

/** Wait until the page is there. A click on a reminder has only just opened it. */
async function isLoaded(tabId) {
    while ((await chrome.tabs.get(tabId)).status !== "complete") {
        await new Promise((done) => setTimeout(done, 200));
    }
}

/** We can't be sure which of the files next to the homework is the right one, so we ask. */
function chooseFiles(tabId, homework) {
    tell(texts.choose);
    const boxes = homework.nearby.map(({ name, isLikely }) => {
        const box = Object.assign(document.createElement("input"), { type: "checkbox" });
        box.checked = isLikely;
        const label = document.createElement("label");
        label.append(box, Object.assign(document.createElement("bdi"), { textContent: name }));
        filesPart.append(label);
        return box;
    });
    planButton.textContent = texts.plan;
    planButton.hidden = false;
    planButton.onclick = () => {
        homework.files = homework.nearby.filter((file, number) => boxes[number].checked);
        filesPart.replaceChildren();
        planButton.hidden = true;
        bringToStartBy(tabId, homework);
    };
}


// ---------- To StartBy ----------

/** Get the files from Moodle, leave them for startby.js, and open StartBy with the homework. */
async function bringToStartBy(tabId, homework) {
    const files = [], problems = [];
    for (const { name, address } of homework.files) {
        const file = await inPage(tabId, (...args) => download(...args), address, MAX_FILE_SIZE)
            .catch(() => null);
        if (!file) problems.push(texts.noAnswer + name);
        else if (!canRead(file.name)) problems.push(texts.wrongType + file.name);
        else if (!file.content) problems.push(texts.tooBig + file.name);
        else files.push(file);
    }
    const text = homework.files.length ? "" : homework.text;  // with a file, it says little
    if (files.length || text) {
        await chrome.storage.local.set({ homework: { files, text, savedAt: Date.now() } });
    } else {
        await chrome.storage.local.remove("homework");  // maybe the last one is still there
        if (!problems.length) problems.push(texts.noFiles);
    }
    tell(problems.join("\n"));
    openStartBy("", {
        homework: homework.address,
        title: homework.title,
        course: homework.course,
        deadline: homework.deadline?.day ?? "",
    });
}

function canRead(name) {
    return FILE_TYPES.includes(name.split(".").pop().toLowerCase());
}

function tell(text) {
    message.textContent = text;
}


// ---------- Reminders ----------

/** With the user's permission, we may look at their open homework whenever they open Moodle. */
async function offerReminders(site) {
    const permission = { origins: [`${site}/*`] };
    remindButton.textContent = texts.remind;
    remindButton.hidden = await chrome.permissions.contains(permission);
    remindButton.onclick = async () => {
        remindButton.hidden = await chrome.permissions.request(permission);
        if (remindButton.hidden) tell(texts.remindersOn);
    };
}


chrome.storage.session.onChanged.addListener(({ press }) => {
    if (press?.newValue) show(press.newValue);
});
const { press } = await chrome.storage.session.get("press");
show(press ?? { screen: "calendar", at: 0 });  // without a press, Chrome's own menu opened the panel
