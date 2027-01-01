// Runs in the Moodle page, but only after the user pressed the button of the extension. It works
// with the sign-in that the user already has there, and it changes nothing in Moodle.

/** What the homework on this page has for StartBy, or null if the page shows no homework. */
function readHomework() {
    if (!/\/mod\/\w+\/view\.php$/.test(location.pathname)) return null;
    return { files: findFiles(), deadline: findDeadline() };
}


// ---------- The files ----------

/** The files that the teacher added: a list with the name and the address of each one. */
function findFiles() {
    const files = new Map();  // by address, so no file is there twice
    if (isPageAboutFile(location)) {
        files.set(fileBehind(location), document.querySelector("h1").textContent.trim());
    }
    const parts = document.querySelectorAll(`
        #region-main a[href*="/pluginfile.php"],
        #intro img[src*="/pluginfile.php"],
        #intro a[href*="/mod/resource/view.php"]`);
    for (const part of parts) {
        const address = new URL(part.href || part.src);
        const isFromStudent = /assignsubmission_|assignfeedback_/.test(address);
        if (address.origin !== location.origin || isFromStudent) continue;
        if (isPageAboutFile(address)) files.set(fileBehind(address), part.textContent.trim());
        else files.set(address.href, nameOfFile(address));
    }
    return Array.from(files, ([address, name]) => ({ address, name }));
}

/** Teachers can also give a file its own page in Moodle. */
function isPageAboutFile(address) {
    return address.pathname.endsWith("/mod/resource/view.php");
}

/** With redirect=1, Moodle answers with the file and not with the page about it. */
function fileBehind(page) {
    const address = new URL(page);
    address.searchParams.set("redirect", "1");
    return address.href;
}

/** The name of a file is the last part of its address. */
function nameOfFile(address) {
    const { pathname, searchParams } = new URL(address);
    const path = searchParams.get("file") ?? decodeURIComponent(pathname);
    return path.split("/").pop();
}

/** Get one file from Moodle: its name and its content as text, because Chrome can only pass on text. */
async function download(address) {
    const answer = await fetch(address);
    const file = await answer.blob();
    const isPage = file.type.startsWith("text/html");  // such as the page that asks for a sign-in
    if (!answer.ok || isPage) return null;
    return { name: nameOfFile(answer.url), size: file.size, content: await asText(file) };
}

function asText(file) {
    return new Promise((done) => {
        const reader = new FileReader();
        reader.onload = () => done(reader.result);
        reader.readAsDataURL(file);
    });
}


// ---------- The deadline ----------

/** The deadline in Moodle's list of dates, such as { day: "2027-01-20", hour: "23:59" }, or null.
 *
 * Above every homework, Moodle writes when it opens and when it is due. We can't know the exact
 * words, because every university can choose its own. So we leave out the day when it opens, and
 * of the others the last one is the deadline.
 */
function findDeadline() {
    const labels = [...document.querySelectorAll('[data-region="activity-dates"] strong')];
    const isOpening = /open|available|start|פתח|פתיח|זמין|התחל/i;
    return labels
        .filter((label) => !isOpening.test(label.textContent))
        .map((label) => readDate(label.parentElement.textContent))
        .findLast(Boolean) ?? null;
}

/** Read a date the way Moodle writes it: Wednesday, 20 January 2027, 11:59 PM. */
function readDate(text) {
    const months = [/January|ינואר/, /February|פברואר/, /March|מרץ|מרס/, /April|אפריל/, /May|מאי/,
                    /June|יוני/, /July|יולי/, /August|אוגוסט/, /September|ספטמבר/,
                    /October|אוקטובר/, /November|נובמבר/, /December|דצמבר/];
    const month = months.findIndex((name) => name.test(text));  // January is 0
    const year = text.match(/20\d\d/);
    const time = text.match(/(\d{1,2}):(\d\d)/);
    if (month === -1 || !year || !time) return null;

    const day = text.replace(time[0], "").replace(year[0], "").match(/\d{1,2}/);
    if (!day) return null;

    let hour = Number(time[1]);
    if (/AM|לפנה/.test(text) && hour === 12) hour = 0;
    if (/PM|אחה/.test(text) && hour < 12) hour += 12;

    // Midnight is the end of the day before
    const isMidnight = hour === 0 && time[2] === "00";
    const date = new Date(Date.UTC(year[0], month, isMidnight ? day[0] - 1 : day[0]));
    return {
        day: date.toISOString().slice(0, 10),
        hour: isMidnight ? "24:00" : `${String(hour).padStart(2, "0")}:${time[2]}`,
    };
}
