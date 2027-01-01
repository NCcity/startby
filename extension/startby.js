// Runs in StartBy. If the user comes from Moodle, it puts the files of the homework in the same
// field where the user would drop them. StartBy gets the deadline from the link, see views/plan.py.

const MINUTES = 10;  // after this time, the user has given up, and we forget the files
const FIELD = '.stApp[data-test-script-state="notRunning"] input[type="file"]';
const CHECKS = 5;  // so often in a row, StartBy has to be ready. Before that, it can lose the files

/** Wait until StartBy is ready and shows its field for files. It may have to wake up first. */
function findField() {
    return new Promise((done) => {
        let checks = 0;
        const timer = setInterval(() => {
            const field = document.querySelector(FIELD);  // nothing while StartBy is working
            checks = field ? checks + 1 : 0;
            if (checks < CHECKS) return;
            clearInterval(timer);
            done(field);
        }, 200);
    });
}

async function giveFiles() {
    const { homework } = await chrome.storage.local.get("homework");
    if (!homework) return;
    if (Date.now() - homework.savedAt > MINUTES * 60 * 1000) {
        await chrome.storage.local.remove("homework");
        return;
    }

    const field = await findField();
    await chrome.storage.local.remove("homework");  // so nobody gets them twice
    const files = new DataTransfer();
    for (const { name, content } of homework.files) {
        const file = await (await fetch(content)).blob();
        files.items.add(new File([file], name, { type: file.type }));
    }
    field.files = files.files;
    field.dispatchEvent(new Event("change", { bubbles: true }));
}

giveFiles();
