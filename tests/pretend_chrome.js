// A pretend Chrome for the tests of our extension. It has only what background.js uses.

const kept = { tasks: {}, open: [], handedIn: [], told: [] };  // what the extension remembers
const shown = [];  // the notifications that the user sees
let inMoodle;  // what the page of Moodle answers

const event = { addListener() {} };
globalThis.importScripts = () => {};
globalThis.chrome = {
    action: { onClicked: event },
    alarms: { onAlarm: event, create() {} },
    notifications: {
        onClicked: event,
        create: (id, { title, message }) => shown.push({ id, title, message }),
    },
    permissions: { onAdded: event },
    runtime: { onInstalled: event, onStartup: event },
    scripting: { executeScript: async () => [{ result: inMoodle }] },
    storage: {
        local: { get: async () => ({ ...kept }), set: async (news) => Object.assign(kept, news) },
    },
    tabs: { onUpdated: event },
};
