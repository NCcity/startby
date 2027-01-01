// The panel next to the page. It reads the homework in Moodle and shows StartBy with it, so the
// user stays on the page.

const STARTBY = "https://startby-app.streamlit.app/";
const FILE_TYPES = ["pdf", "jpg", "jpeg", "png", "webp"];  // what StartBy can read, as in config.py
const MAX_FILE_SIZE = 20;  // in megabytes, as in config.py
const MAX_LETTERS = 500;  // so much of the teacher's text goes into the link

const TEXTS = {
    en: {
        wait: "Reading the homework in Moodle...",
        noHomework: "Open the page of one homework in Moodle, and press our clock again. These are "
            + "your tasks:",
        isPlanned: "You already planned this homework. You find it here:",
        choose: "We are not sure which of these files is the homework. Tick it, or nothing if it "
            + "is not here:",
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
        choose: "אנחנו לא בטוחים איזה מהקבצים האלה הוא המטלה. סמנו אותו, או השאירו ריק אם הוא "
            + "לא כאן:",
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


// ---------- StartBy ----------

function useLanguage(code) {
    language = (code ?? navigator.language).startsWith("he") ? "he" : "en";
    texts = TEXTS[language];
    document.documentElement.lang = language;
    document.documentElement.dir = language === "he" ? "rtl" : "ltr";
}

/** Show a screen of StartBy. The values go into the link, and StartBy fills them in. */
function openStartBy(screen, values = {}) {
    const link = new URL(STARTBY + screen);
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
    let page;
    try {
        await isThere(tabId);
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
    } else if (homework.isFolder) {
        chooseFiles(tabId, homework, homework.files);
    } else if (Object.values(tasks).some((task) => task.homework === homework.address)) {
        tell(texts.isPlanned);
        openStartBy("calendar");
    } else if (homework.nearby.length) {
        chooseFiles(tabId, homework, homework.nearby);
    } else {
        bringToStartBy(tabId, homework);
    }
}

/** Wait until the page is there, because a click on a reminder has only just opened it. We don't
 * wait for all its pictures: one of them may never come. */
async function isThere(tabId) {
    while ((await chrome.tabs.get(tabId)).pendingUrl) {
        await new Promise((done) => setTimeout(done, 200));
    }
}

/** We can't be sure which of these files is the homework, so we ask. */
function chooseFiles(tabId, homework, files) {
    tell(texts.choose);
    const boxes = files.map(({ name, isLikely }) => {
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
        homework.files = files.filter((file, number) => boxes[number].checked);
        // In a folder, every file can be another homework, so it has the name of its file
        if (homework.isFolder && homework.files.length) homework.title = homework.files[0].name;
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
    const text = homework.files.length ? "" : homework.text;  // then the text is the homework
    if (files.length || text) {
        await chrome.storage.local.set({ homework: { files, text, savedAt: Date.now() } });
    } else if (!problems.length) {
        problems.push(texts.noFiles);
    }
    tell(problems.join("\n"));
    openStartBy("", {
        homework: homework.address,
        title: homework.title,
        course: homework.course,
        deadline: homework.deadline,
        // Next to a file, the teacher can write something such as "solve only questions 1 to 3"
        text: homework.files.length ? homework.text.slice(0, MAX_LETTERS) : "",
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


// ---------- Start ----------

// background.js writes down what the user pressed in each window: our button on a page, or a
// reminder. After a new press we start again, so nothing is left of the homework before.
const ourWindow = String((await chrome.windows.getCurrent()).id);
chrome.storage.session.onChanged.addListener((changes) => {
    if (changes[ourWindow]?.newValue) location.reload();
});
const { [ourWindow]: press } = await chrome.storage.session.get(ourWindow);
await chrome.storage.session.remove(ourWindow);  // so it does not come again when we open later
await chrome.storage.local.remove("homework");  // maybe nobody took the last one

useLanguage((await chrome.storage.local.get("language")).language);
if (press?.tabId) showHomework(press.tabId);
else openStartBy(press?.screen ?? "calendar");  // without a press, Chrome's own menu opened us
