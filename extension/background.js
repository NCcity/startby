// Runs in the background, also while the panel is closed. It opens the panel and the reminders.

importScripts("reminders.js");

const STARTBY = "https://startby-app.streamlit.app/";
const MINUTES = 30;  // so often we look if there is something to remind of
const DAY_STARTS = 8, DAY_ENDS = 22;  // at night, we wait with the reminders


// ---------- The panel ----------

/** The user pressed our button, so the panel shows the homework on this page. */
chrome.action.onClicked.addListener((tab) => {
    chrome.sidePanel.open({ windowId: tab.windowId });  // first, because Chrome only allows it now
    tellPanel(tab.windowId, { tabId: tab.id });
    readMoodle(tab.id);
});

/** What the panel in this window has to show: the homework in a tab, or a screen of StartBy. */
function tellPanel(windowId, press) {
    return chrome.storage.session.set({ [windowId]: press });
}


// ---------- What we know from Moodle ----------

/** With the permission for reminders, we look at every page in Moodle that the user opens. */
chrome.tabs.onUpdated.addListener(async (tabId, change, tab) => {
    const isOurs = tab.url?.startsWith(STARTBY);
    if (change.status !== "complete" || !tab.url || isOurs) return;  // no permission, no address
    if (await readMoodle(tabId)) remind();
});

/** The user has just given us this permission, so we look at the page that they have open. */
chrome.permissions.onAdded.addListener(async () => {
    const [tab] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
    if (await readMoodle(tab.id)) remind();
});

/** Remember which homework is open now. What was open before and is not any more is handed in. */
async function readMoodle(tabId) {
    let found;
    try {
        await chrome.scripting.executeScript({ target: { tabId }, files: ["moodle.js"] });
        [{ result: found }] = await chrome.scripting.executeScript(
            { target: { tabId }, func: () => openHomework() });
    } catch {
        found = null;  // we can't look into this page, or the user has left it
    }
    if (!found) return false;

    const { open = [], handedIn = [] } = await chrome.storage.local.get(["open", "handedIn"]);
    const isHere = ({ address }) => address.startsWith(found.root + "/mod/");  // not another Moodle
    const isOpen = (address) => found.open.some((homework) => homework.address === address);
    const done = open.filter((homework) =>
        isHere(homework) && homework.due > Date.now() && homework.due < found.until);
    await chrome.storage.local.set({
        open: [...open.filter((homework) => !isHere(homework)), ...found.open],
        handedIn: [...handedIn, ...done.map(({ address }) => address)]
            .filter((address) => !isOpen(address)),
        language: found.language.startsWith("he") ? "he" : "en",
    });
    return true;
}


// ---------- The reminders ----------

const startClock = () => chrome.alarms.create("remind", { periodInMinutes: MINUTES });
chrome.runtime.onInstalled.addListener(startClock);
chrome.runtime.onStartup.addListener(startClock);

chrome.alarms.onAlarm.addListener(() => {
    const hour = new Date().getHours();
    if (hour >= DAY_STARTS && hour < DAY_ENDS) remind();
});

/** Show the reminders that the user did not get yet. */
async function remind() {
    const known = { tasks: {}, open: [], handedIn: [], told: [], language: "en" };
    const { told, ...all } = await chrome.storage.local.get(known);
    const reminders = findReminders(Date.now(), all).filter(({ id }) => !told.includes(id));
    const planned = Object.values(all.tasks).map((task) => `plan ${task.homework}`);
    await chrome.storage.local.set(
        { told: [...new Set([...told, ...planned, ...reminders.map(({ id }) => id)])] });
    for (const { id, title, message } of asNotifications(reminders, all.language)) {
        chrome.notifications.create(
            id, { type: "basic", iconUrl: "icons/128.png", title, message, requireInteraction: true });
    }
}

/** A press on a reminder opens its homework in Moodle, or its screen of StartBy in the panel. */
chrome.notifications.onClicked.addListener((id) => {
    const [kind, page] = id.split(" ");
    const isInMoodle = page.startsWith("http");
    chrome.notifications.clear(id);
    chrome.windows.getLastFocused({ windowTypes: ["normal"] }, async (lastWindow) => {
        if (!lastWindow) {  // Chrome can still run when all its windows are closed
            return chrome.windows.create({ url: isInMoodle ? page : STARTBY + page });
        }
        const windowId = lastWindow.id;
        if (kind === "plan" || !isInMoodle) chrome.sidePanel.open({ windowId });
        chrome.windows.update(windowId, { focused: true });
        if (!isInMoodle) return tellPanel(windowId, { screen: page });
        const tab = await chrome.tabs.create({ windowId, url: page });
        if (kind === "plan") tellPanel(windowId, { tabId: tab.id });
    });
});
