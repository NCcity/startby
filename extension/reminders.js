// Decides which reminders the user gets, and writes them. background.js gives them to Chrome.

const PLAN_DAYS = 14;  // so many days before its deadline, a homework should have a plan

const LINES = 3;  // a notification has no room for more homework

const TEXTS = {  // for each kind of reminder its title, and what the user can do
    en: {
        report: ["How long did it take?", "Press here and tell StartBy."],
        soon: ["The deadline is close", "Press here to open it."],
        plan: ["When do you have to start?", "Press here, and StartBy tells you."],
    },
    he: {
        report: ["כמה זמן זה לקח?", "לחצו כאן וספרו ל-StartBy."],
        soon: ["מועד ההגשה קרוב", "לחצו כאן כדי לפתוח."],
        plan: ["מתי צריך להתחיל?", "לחצו כאן, ו-StartBy יגיד לכם."],
    },
};

/** Every reminder that fits now. Each one has its own id, so the user gets it only once.
 *
 * tasks are the ones in StartBy, by their plan code. open is the homework in Moodle that the user
 * still has to hand in, and handedIn has the addresses of what they handed in. The page of a
 * reminder is a homework in Moodle or a screen of StartBy.
 */
function findReminders(now, { tasks, open, handedIn, language }) {
    const reminders = [];
    const remind = (kind, id, text, page) => reminders.push({ kind, id: `${kind} ${id}`, text, page });

    for (const [code, task] of Object.entries(tasks)) {
        const name = task.title ? inCourse(task) : task.name;
        const due = new Date(task.due).getTime();
        if (due <= now) remind("report", `${code} over`, name, `report?code=${code}`);
        else if (handedIn.includes(task.homework)) remind("report", code, name, `report?code=${code}`);
        else if (isSoon(due, now)) {
            remind("soon", `${code} ${due}`, `${name}: ${task.deadline}`, task.homework ?? "calendar");
        }
    }

    const planned = Object.values(tasks).map((task) => task.homework);
    for (const { address, title, course, due } of open) {
        if (planned.includes(address) || due <= now) continue;
        const text = `${inCourse({ title, course })}: ${longDate(due, language)}`;
        if (isSoon(due, now)) remind("soon", `${address} ${due}`, text, address);
        else if (due - now < PLAN_DAYS * 24 * 60 * 60 * 1000) remind("plan", address, text, address);
    }
    return reminders;
}

/** The name of a homework in Moodle, such as Problem set 1, Calculus. Some have no course. */
function inCourse({ title, course }) {
    return [title, course].filter(Boolean).join(", ");
}

/** From the morning of the day before, a deadline is close. Midnight is the end of a day. */
function isSoon(due, now) {
    const day = new Date(due - 1);
    return now >= new Date(day.getFullYear(), day.getMonth(), day.getDate() - 1).getTime();
}

/** A moment such as Wednesday, January 20, 23:59. */
function longDate(due, language) {
    const day = { weekday: "long", day: "numeric", month: "long" };
    const hour = { hour: "2-digit", minute: "2-digit" };
    return `${new Date(due).toLocaleDateString(language, day)}, `
        + new Date(due).toLocaleTimeString("en-GB", hour);
}

/** What Chrome shows: one notification for all reminders of the same kind. */
function asNotifications(reminders, language) {
    const notifications = [];
    for (const [kind, [title, todo]] of Object.entries(TEXTS[language])) {
        const same = reminders.filter((reminder) => reminder.kind === kind);
        if (!same.length) continue;
        const lines = same.slice(0, LINES).map(({ text }) => text);
        if (same.length > LINES) lines.push(`+${same.length - LINES}`);
        const [{ page }] = same;  // for more than one homework, Moodle's own list of them
        const id = `${kind} ${same.length > 1 ? page.replace(/\/mod\/.*/, "/my/") : page}`;
        notifications.push({ id, title, message: [...lines, todo].join("\n") });
    }
    return notifications;
}
