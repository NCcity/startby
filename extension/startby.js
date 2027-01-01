// Runs in StartBy, in the panel and in a normal tab. It brings the homework from Moodle into the
// form, and it tells the reminders which tasks the user has.

const MINUTES = 10;  // after this time, the user has given up, and we forget the homework
const FORM = '.stApp[data-test-script-state="notRunning"]';  // nothing while StartBy is working
const CHECKS = 5;  // so often in a row, StartBy has to be ready. Before that, it can lose the files


// ---------- The homework from Moodle ----------

/** Wait until StartBy is ready and shows this field. It may have to wake up first. */
function findField(name) {
    return new Promise((done) => {
        let checks = 0;
        const timer = setInterval(() => {
            const field = document.querySelector(`${FORM} ${name}`);
            checks = field ? checks + 1 : 0;
            if (checks < CHECKS) return;
            clearInterval(timer);
            done(field);
        }, 200);
    });
}

async function giveHomework() {
    const { homework } = await chrome.storage.local.get("homework");
    if (!homework) return;
    if (Date.now() - homework.savedAt > MINUTES * 60 * 1000) {
        await chrome.storage.local.remove("homework");
        return;
    }

    const isText = !homework.files.length;
    const field = await findField(isText ? "textarea" : 'input[type="file"]');
    await chrome.storage.local.remove("homework");  // so nobody gets it twice
    if (isText) giveText(field, homework.text);
    else await giveFiles(field, homework.files);
}

/** Put the files in the field where the user would drop them. */
async function giveFiles(field, files) {
    const all = new DataTransfer();
    for (const { name, content } of files) {
        const file = await (await fetch(content)).blob();
        all.items.add(new File([file], name, { type: file.type }));
    }
    field.files = all.files;
    field.dispatchEvent(new Event("change", { bubbles: true }));
}

/** Put the text in the field where the user would paste it. StartBy takes it when they leave it. */
function giveText(field, text) {
    field.value = text;
    field.dispatchEvent(new Event("input", { bubbles: true }));
    field.dispatchEvent(new Event("focusout", { bubbles: true }));
}


// ---------- The tasks for the reminders ----------

let copied;

/** StartBy keeps the tasks in the browser, see remember_task in views/times.py. */
function copyTasks() {
    const { tasks = {} } = JSON.parse(localStorage.getItem("startby") ?? "{}");
    if (JSON.stringify(tasks) === copied) return;
    copied = JSON.stringify(tasks);
    chrome.storage.local.set({ tasks });
}


giveHomework();
copyTasks();
setInterval(copyTasks, 2000);
