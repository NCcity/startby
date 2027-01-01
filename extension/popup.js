// The small window that opens when the user presses the button of the extension. It shows what it
// found in Moodle, and then opens StartBy with it.

const STARTBY = "https://startby-app.streamlit.app/";
const FILE_TYPES = ["pdf", "jpg", "jpeg", "png", "webp"];  // what StartBy can read, as in config.py
const MAX_FILE_SIZE = 20;  // in megabytes, as in config.py

const TEXTS = {
    en: {
        noHomework: "Open the page of one homework in Moodle, and press this button again.",
        noFiles: "There is no PDF and no picture on this page. StartBy opens with the deadline, and "
            + "you add the homework there yourself.",
        nothing: "We found no PDF, no picture and no deadline on this page.",
        deadline: "Deadline: ",
        noDeadline: "We found no deadline here. You can choose it in StartBy.",
        plan: "Plan it in StartBy",
        wait: "One moment...",
        wrongType: "StartBy can only read PDFs and pictures. Save this file as a PDF, and add it in "
            + "StartBy yourself: ",
        tooBig: "This file is bigger than 20 MB: ",
        noAnswer: "Moodle did not give us this file. Open it in Moodle first, and then try again: ",
    },
    he: {
        noHomework: "פתחו ב-Moodle את העמוד של מטלה אחת, ולחצו שוב על הכפתור הזה.",
        noFiles: "אין בעמוד הזה PDF או תמונה. StartBy ייפתח עם מועד ההגשה, ואת המטלה תוסיפו שם "
            + "בעצמכם.",
        nothing: "לא מצאנו בעמוד הזה PDF, תמונה או מועד הגשה.",
        deadline: "מועד ההגשה: ",
        noDeadline: "לא מצאנו כאן מועד הגשה. אפשר לבחור אותו ב-StartBy.",
        plan: "לתכנן ב-StartBy",
        wait: "רק רגע...",
        wrongType: "StartBy יודע לקרוא רק PDF ותמונות. שמרו את הקובץ הזה כ-PDF, והוסיפו אותו "
            + "ב-StartBy בעצמכם: ",
        tooBig: "הקובץ הזה גדול מ-20 מגה-בייט: ",
        noAnswer: "לא קיבלנו את הקובץ הזה מ-Moodle. פתחו אותו קודם ב-Moodle, ונסו שוב: ",
    },
};

const [filesPart, deadlinePart, message, button] =
    ["files", "deadline", "message", "plan"].map((id) => document.getElementById(id));
const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });

/** Run one function in the page that the user has open, and return its answer. */
async function inPage(func, ...args) {
    const [{ result }] = await chrome.scripting.executeScript(
        { target: { tabId: tab.id }, func, args });
    return result;
}


// ---------- What we found ----------

let language, homework;
try {
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["moodle.js"] });
    language = await inPage(() => document.documentElement.lang);
    homework = await inPage(() => readHomework());
} catch {
    homework = null;  // Chrome lets no extension into this page, such as its own settings
}
const isHebrew = (language || navigator.language).startsWith("he");
const texts = isHebrew ? TEXTS.he : TEXTS.en;
document.documentElement.lang = isHebrew ? "he" : "en";
document.documentElement.dir = isHebrew ? "rtl" : "ltr";

if (!homework) {
    message.textContent = texts.noHomework;
} else if (!homework.files.length && !homework.deadline) {
    message.textContent = texts.nothing;
} else {
    homework.files.forEach(showFile);
    deadlinePart.textContent = homework.deadline
        ? texts.deadline + longDate(homework.deadline) : texts.noDeadline;
    if (!homework.files.length) message.textContent = texts.noFiles;
    button.textContent = texts.plan;
    button.hidden = false;
    button.onclick = plan;
}

/** One line with a box that the user can untick. */
function showFile(file) {
    file.box = Object.assign(document.createElement("input"), { type: "checkbox", checked: true });
    const name = Object.assign(document.createElement("bdi"), { textContent: file.name });
    const line = document.createElement("label");
    line.append(file.box, name);
    filesPart.append(line);
    const isPageAboutFile = file.address.includes("/view.php");  // we learn its type later
    if (!isPageAboutFile && !canRead(file.name)) refuse(file, texts.wrongType);
}

function canRead(name) {
    return FILE_TYPES.includes(name.split(".").pop().toLowerCase());
}

/** StartBy can't use this file, so its box is empty, and we say why. */
function refuse(file, reason) {
    file.box.checked = false;
    file.box.disabled = true;
    message.textContent = reason + file.name;
}

function longDate({ day, hour }) {
    const look = { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" };
    return `${new Date(day).toLocaleDateString(isHebrew ? "he" : "en", look)}, ${hour}`;
}


// ---------- To StartBy ----------

/** Get the files from Moodle, leave them for startby.js, and open StartBy. */
async function plan() {
    button.disabled = true;
    button.textContent = texts.wait;
    message.textContent = "";

    const files = [];
    for (const file of homework.files.filter((file) => file.box.checked)) {
        const answer = await inPage((address) => download(address), file.address).catch(() => null);
        if (!answer) refuse(file, texts.noAnswer);
        else if (!canRead(answer.name)) refuse(file, texts.wrongType);
        else if (answer.size > MAX_FILE_SIZE * 1024 * 1024) refuse(file, texts.tooBig);
        else files.push(answer);
    }
    button.disabled = false;
    button.textContent = texts.plan;
    if (message.textContent) return;  // the user reads what is wrong, and can go on without it

    await chrome.storage.local.set({ homework: { files, savedAt: Date.now() } });
    const link = new URL(STARTBY);
    if (homework.deadline) link.searchParams.set("deadline", homework.deadline.day);
    if (isHebrew) link.searchParams.set("lang", "he");
    await chrome.tabs.create({ url: link.href });
    window.close();
}
