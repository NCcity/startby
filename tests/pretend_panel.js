// The page of our panel, for the tests of panel.js. It comes after pretend_chrome.js. The panel is
// in the window with the number 1.

const parts = {};  // what the page shows: message, files, plan, remind and startby
const pressed = {};  // what background.js wrote down for each window
let reloads = 0;  // how often the panel started again
let tellPanel;  // the function that Chrome calls after every change of pressed

function makePart() {
    const inside = [];
    return { inside, append: (...more) => inside.push(...more), replaceChildren() {} };
}

globalThis.document = {
    documentElement: {},
    createElement: makePart,
    getElementById: (id) => parts[id] ??= makePart(),
};
globalThis.location = { reload: () => { reloads += 1; } };
chrome.permissions.contains = async () => true;
chrome.scripting.executeScript = async ({ args }) => [
    // moodle.js gives us either the homework on the page, or one of its files
    { result: args?.length ? { name: args[0], content: "data:," } : inMoodle },
];
chrome.storage.session = {
    get: async () => pressed,
    remove: async (number) => { delete pressed[number]; },
    onChanged: { addListener(listener) { tellPanel = listener; } },
};
chrome.windows = { getCurrent: async () => ({ id: 1 }) };
kept.homework = "nobody took this one";
