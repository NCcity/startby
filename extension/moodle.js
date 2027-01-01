// Runs in a page of Moodle. It works with the sign-in that the user already has there, and it
// changes nothing in Moodle.

/** Everything that the panel has to know about this page. */
async function readPage() {
    return {
        site: location.origin,
        language: document.documentElement.lang,
        isMoodle: moodleSettings() !== null,
        homework: await readHomework(),
    };
}

/** What the homework on this page has for StartBy, or null if the page shows no homework.
 *
 * Moodle's list of open homework has the exact title, course and deadline. If the homework is not
 * there, such as after handing it in, we take them from the page.
 */
async function readHomework() {
    if (!/\/mod\/\w+\/view\.php$/.test(location.pathname)) return null;
    const address = `${location.origin}${location.pathname}?id=${numberOf("cmid")}`;
    const list = await openHomework();
    const { title, course, due } = list?.open.find((homework) => homework.address === address)
        ?? { title: findTitle(), course: findCourse(), due: findDeadline() };
    const files = findFiles();
    return {
        address,
        title,
        course,
        deadline: due ? asDeadline(due) : "",
        text: textOf(document.querySelector("#intro .no-overflow")),  // the words of the teacher
        isFolder: files.length > 1 && !address.includes("/mod/assign/"),  // it has files for many
        files,
        nearby: files.length ? [] : await findFilesNearby(address, title),
    };
}

function textOf(part) {
    return part?.innerText.trim() ?? "";
}

/** Moodle writes the numbers of the homework and its course in the page: cmid-3 and course-2. */
function numberOf(name) {
    return document.body.className.match(new RegExp(`\\b${name}-(\\d+)`))?.[1];
}

/** The name of this page. In some looks of Moodle, the large title is the course, and the name of
 * the page comes below it. */
function findTitle() {
    const below = document.querySelector("#region-main > h2, [role=main] > h2");
    return textOf(below ?? document.querySelector("h1"));
}

/** The name of the course. The link to it shows a short name, and has the full one in its title. */
function findCourse() {
    const link = document.querySelector(`a[href$="/course/view.php?id=${numberOf("course")}"]`);
    return link?.title || textOf(link);
}


// ---------- Questions for Moodle ----------

/** The settings that every page of Moodle has for its own scripts, or null on another website. */
function moodleSettings() {
    const settings = document.head.innerHTML.match(/M\.cfg = ({.*?});/);
    return settings ? JSON.parse(settings[1]) : null;
}

/** Ask Moodle the way its own pages do. The answer is null if it does not know this question, if
 * the user is not signed in, or if this is another website. */
async function askMoodle(question, values) {
    try {
        const { wwwroot, sesskey } = moodleSettings();
        const answer = await fetch(`${wwwroot}/lib/ajax/service.php?sesskey=${sesskey}`, {
            method: "POST",
            body: JSON.stringify([{ index: 0, methodname: question, args: values }]),
        });
        const [{ error, data }] = await answer.json();
        return error ? null : data;
    } catch {
        return null;
    }
}

/** All homework that the user still has to hand in, or null if we can't know it.
 *
 * Moodle's own dashboard asks the same question. Moodle leaves out what is already handed in. The
 * list is complete until the moment in the field until, because Moodle gives at most 50 at once.
 */
async function openHomework() {
    const most = 50;
    const answer = await askMoodle("core_calendar_get_action_events_by_timesort",
                                   { timesortfrom: Math.floor(Date.now() / 1000), limitnum: most });
    if (!answer) return null;
    const open = answer.events.map((event) => ({
        address: event.url,
        title: plain(event.activityname ?? event.name),
        course: plain(event.course?.fullname ?? ""),
        due: lastMinute(event.timesort * 1000),
    }));
    return {
        root: moodleSettings().wwwroot,
        language: document.documentElement.lang,
        open,
        until: open.length < most ? Number.MAX_SAFE_INTEGER : open.at(-1).due,
    };
}

/** Moodle sends names the way a page needs them, such as R&amp;D for R&D. */
function plain(text) {
    return new DOMParser().parseFromString(text, "text/html").body.textContent;
}


// ---------- The files ----------

/** The files that the teacher added: a list with the name and the address of each one. */
function findFiles() {
    const files = new Map();  // by address, so no file is there twice
    if (isPageAboutFile(location)) {
        files.set(fileBehind(location), findTitle());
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

/** The files in the same part of the course, because some teachers put the homework there. */
async function findFilesNearby(homework, title) {
    const answer = await askMoodle("core_courseformat_get_state", { courseid: numberOf("course") });
    const parts = answer ? JSON.parse(answer).cm : [];
    const section = parts.find(({ url }) => url === homework)?.sectionid;
    return parts
        .filter(({ url, sectionid }) => sectionid === section && url && isPageAboutFile(new URL(url)))
        .map(({ url, name }) => ({
            address: fileBehind(url), name: plain(name), isLikely: isSameName(plain(name), title),
        }));
}

/** Is every word of one name in the other one? Then Exercise 1 and Exercise 1 (part a) are the
 * same, but Exercise 1 and Exercise 10 are not. */
function isSameName(...names) {
    const [few, many] = names
        .map((name) => name.toLowerCase().match(/[\p{L}\d]+/gu) ?? [])
        .sort((one, other) => one.length - other.length);
    return few.length > 0 && few.every((word) => many.includes(word));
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

/** Get one file from Moodle: its name and its content as text, because Chrome can only pass on text.
 *
 * A file with more megabytes than the largest one that we want comes without its content.
 */
async function download(address, largest) {
    const answer = await fetch(address);
    const isPage = /text\/html/.test(answer.headers.get("content-type"));  // such as a sign-in page
    if (!answer.ok || isPage) return null;
    const name = nameOfFile(answer.url);
    const isTooBig = answer.headers.get("content-length") > largest * 1024 * 1024;
    return { name, content: isTooBig ? null : await asText(await answer.blob()) };
}

function asText(file) {
    return new Promise((done) => {
        const reader = new FileReader();
        reader.onload = () => done(reader.result);
        reader.readAsDataURL(file);
    });
}


// ---------- The deadline ----------

/** The deadline that the page shows, as a number like the ones of Date.now(), or null.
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

    return lastMinute(new Date(year[0], month, day[0], hour, time[2]).getTime());
}

/** Midnight is the end of the day before, so we call it 23:59 to make this clear. */
function lastMinute(due) {
    const isMidnight = new Date(due).getHours() === 0 && new Date(due).getMinutes() === 0;
    return isMidnight ? due - 60 * 1000 : due;
}

/** The way StartBy wants a deadline: 2027-01-20T23:59. In Sweden, people write dates like this. */
function asDeadline(due) {
    return new Date(due).toLocaleString("sv").slice(0, 16).replace(" ", "T");
}
