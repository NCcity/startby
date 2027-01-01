"""The Hebrew version of the app.

TEXTS has every English text of the app and its Hebrew version. The names in {} brackets are
the values that we put in the text. A text that is missing here appears in English.
"""

import config

DAYS = ["ראשון", "שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת"]  # from Sunday
MONTHS = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני",
          "יולי", "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר", "דצמבר"]
LETTERS = "אבגדהוזחטיכלמנסעפצקרשת"  # they mark the tasks in the calendar

# How to say one, two, and any other amount
WORDS = {
    "hour": ("שעה אחת", "שעתיים", "שעות"),
    "day": ("יום אחד", "יומיים", "ימים"),
    "spare day": ("יום פנוי אחד", "יומיים פנויים", "ימים פנויים"),
    "report": ("דיווח אחד", "שני דיווחים", "דיווחים"),
}

TEXTS = {
    # All screens
    "Plan a task": "תכנון מטלה",
    "Report time": "דיווח זמן",
    "Calendar": "יומן",
    "Insights": "תובנות",
    "Test mode": "מצב בדיקה",
    "One moment...": "רגע...",
    "{hours} h": "{hours} שע׳",
    "Your answers are still here.": "התשובות שלכם עדיין כאן.",
    "Did you plan a task on another phone or computer? Enter its plan code.":
        "תכננתם מטלה בטלפון אחר או במחשב אחר? הזינו את קוד התכנון שלה.",
    "For example AB2CD": "לדוגמה AB2CD",
    "Show my tasks": "הצגת המטלות שלי",
    "What do you study?": "מה אתם לומדים?",
    "All degrees": "כל התארים",
    "Which course is the task for?": "לאיזה קורס המטלה?",
    "Search for the course": "חיפוש קורס",
    "Another course": "קורס אחר",
    "My courses this semester": "הקורסים שלי בסמסטר הזה",
    "Which courses do you take now?": "אילו קורסים אתם לומדים עכשיו?",
    "This phone or computer remembers them. Then you choose a course with one tap.":
        "הטלפון או המחשב הזה זוכר אותם. אחר כך בוחרים קורס בלחיצה אחת.",
    "What kind of task is it?": "מה סוג המטלה?",
    "Take a picture of every page, or upload the assignment as a PDF":
        "צלמו כל עמוד של המטלה, או העלו אותה כקובץ PDF",
    "Or paste its text here": "או הדביקו כאן את הטקסט שלה",
    "Google's AI reads the assignment, and Google may use it to improve its products, so keep names "
    "and faces out of the pictures. We don't save it.":
        "הבינה המלאכותית של גוגל קוראת את המטלה, וגוגל עשויה להשתמש בה כדי לשפר את המוצרים שלה. "
        "לכן אל תצלמו שמות או פנים. אנחנו לא שומרים את המטלה.",
    "Reading the assignment, question by question...": "קוראים את המטלה, שאלה אחרי שאלה...",
    "Average student": "סטודנט ממוצע",
    "Deadline: {date}. Plan code: {code}": "הגשה: {date}. קוד תכנון: {code}",
    "When you finish, tell us how long it took: {link}":
        "כשתסיימו, ספרו לנו כמה זמן זה לקח: {link}",
    "Looking for free time in your calendar...": "מחפשים זמן פנוי ביומן שלכם...",
    "**Some of the work does not fit into your free time.** Is there something you can move?":
        "**חלק מהעבודה לא נכנס לזמן הפנוי שלכם.** אפשר להזיז משהו?",
    "**Without a sign-in:** tap a time or the deadline to add it to Google Calendar.":
        "**בלי להיכנס לחשבון:** הקישו על זמן או על מועד ההגשה כדי להוסיף אותו ליומן Google.",
    "Sign in with Google": "כניסה באמצעות Google",
    "You sign in only once on this phone or computer. StartBy then sees when you are busy, but not "
    "what your events are about, and it can add your work times and deadlines to your Google "
    "Calendar.":
        "בטלפון או במחשב הזה נכנסים רק פעם אחת. אחר כך StartBy רואה מתי אתם עסוקים, אבל לא במה, ויכול "
        "להוסיף את זמני העבודה ומועדי ההגשה ליומן Google שלכם.",
    "You are not signed in yet. Try again, and if no window opens, allow this site to open one.":
        "עוד לא נכנסתם. נסו שוב, ואם לא נפתח חלון, אפשרו לאתר הזה לפתוח חלונות.",
    "Deadline: {task}": "הגשה: {task}",
    "Deadline at {time}: {task}": "הגשה בשעה {time}: {task}",
    "Add it all to my Google Calendar": "הוספת הכול ליומן Google שלי",
    "✅ Your work times and deadlines are in your Google Calendar, in the new calendar **StartBy**. "
    "When you choose another day or time here, report your time or delete a task, they change there "
    "too.":
        "✅ זמני העבודה ומועדי ההגשה נמצאים ביומן Google שלכם, ביומן החדש **StartBy**. אם תבחרו כאן "
        "יום אחר או שעה אחרת, תדווחו כמה זמן זה לקח או תמחקו מטלה, הם ישתנו גם שם.",
    "{day}, {start} to {end}": "{day}, {start} עד {end}",
    "When to work": "מתי לעבוד",
    "When do you want to start?": "מתי אתם רוצים להתחיל?",
    "The earlier you start, the better. {date} is the latest day.":
        "כמה שתתחילו מוקדם יותר, כך עדיף. היום האחרון להתחיל הוא {date}.",
    "At what time?": "באיזו שעה?",
    "You are free at these times.": "בשעות האלה אתם פנויים.",
    "You work for {hours}.": "משך העבודה: {hours}.",
    "The planned times are over. If there is still work to do, choose a new day.":
        "הזמנים שתכננו כבר עברו. אם נשארה עבודה, בחרו יום חדש.",
    "Later, the next times appear on the screen **Calendar**.":
        "הזמנים הבאים יופיעו בהמשך במסך **יומן**.",
    "Add them all to Apple Calendar": "הוספת כולם ללוח השנה של Apple",

    # Change a task
    "Change this task": "שינוי המטלה",
    "Kind and course: {task}": "סוג וקורס: {task}",
    "The change is saved.": "השינוי נשמר.",
    "What do you want to change?": "מה אתם רוצים לשנות?",
    "Choose from the list": "בחרו מהרשימה",
    "What is the new deadline?": "מה מועד ההגשה החדש?",
    "At what time? You can leave this empty.": "באיזו שעה? אפשר להשאיר ריק.",
    "We also fit the work times to the new deadline.": "נתאים גם את זמני העבודה למועד החדש.",
    "The new deadline is saved.": "מועד ההגשה החדש נשמר.",
    "On which day?": "באיזה יום?",
    "There is no free time for {hours} on {date}. Choose another day.":
        "אין זמן פנוי של {hours} ב{date}. בחרו יום אחר.",
    "If you added it to Google Calendar or Apple Calendar yourself, change it there too.":
        "אם הוספתם אותה בעצמכם ליומן Google או ללוח השנה של Apple, שנו אותה גם שם.",

    # Task types
    "Programming assignment": "מטלת תכנות",
    "Problem set": "תרגיל בית",
    "Essay or report": "עבודה כתובה או דוח",
    "Presentation": "מצגת",
    "Reading and summary": "קריאה וסיכום",

    # Plan a task: the form
    "When do you have to start?": "מתי חייבים להתחיל?",
    "Give us your assignment. We look at every question by itself, and work out how long it takes "
    "an average student and when you have to start.":
        "תנו לנו את המטלה. נבדוק כל שאלה בפני עצמה, ונחשב כמה זמן היא לוקחת לסטודנט ממוצע ומתי "
        "חייבים להתחיל.",
    "When is the deadline?": "מתי צריך להגיש?",
    "Looking at the assignment...": "מסתכלים על המטלה...",
    "We chose the course and the kind of task for you. Are they right?":
        "בחרנו בשבילכם את הקורס ואת סוג המטלה. הם נכונים?",
    "We found this date in the assignment. Is it right?": "מצאנו את התאריך הזה במטלה. הוא נכון?",
    "The assignment says {date}, but that day is over. Choose another one.":
        "במטלה כתוב {date}, אבל היום הזה כבר עבר. בחרו תאריך אחר.",
    "This date comes from Moodle. Is it right?": "התאריך הזה מגיע מ-Moodle. הוא נכון?",
    "Moodle says {date}, but that day is over. Choose another one.":
        "ב-Moodle כתוב {date}, אבל היום הזה כבר עבר. בחרו תאריך אחר.",
    "How many free hours a day do you have for it?": "כמה שעות פנויות ביום יש לכם בשביל המטלה?",
    "How many hours a day do you have for it, on average?":
        "כמה שעות ביום יש לכם בשביל המטלה, בממוצע?",
    "Choose the deadline, and we fill this in from your calendar.":
        "בחרו את מועד ההגשה, ונמלא את זה לפי היומן שלכם.",
    "Until then, your calendar has {hours} of free time. We count {share} of it for this task.":
        "הזמן הפנוי ביומן שלכם עד אז הוא {hours}. אנחנו מחשבים {share} ממנו בשביל המטלה הזאת.",
    "This is the average. Until then, your calendar has about {hours} of free time a day: {most} on "
    "the freest day and {least} on the busiest one. We count {share} of it for this task. A free day "
    "gets more of the work, and a busy day little or nothing.":
        "זה הממוצע. הזמן הפנוי ביומן שלכם עד אז הוא בערך {hours} ביום: {most} ביום הכי פנוי "
        "ו-{least} ביום הכי עמוס. אנחנו מחשבים {share} ממנו בשביל המטלה הזאת. יום פנוי מקבל יותר "
        "מהעבודה, ויום עמוס מקבל מעט או כלום.",
    "Fill it in from my calendar": "מילוי לפי היומן שלי",
    "Your calendar is connected": "היומן שלכם מחובר",
    "Disconnect": "ניתוק",
    "**Without a sign-in:** connect a calendar with its link.":
        "**בלי להיכנס לחשבון:** חברו יומן דרך הקישור שלו.",
    "1. On a computer, open the [settings of Google Calendar]"
    "(https://calendar.google.com/calendar/r/settings).\n"
    "2. Choose your calendar under **Settings for my calendars**, and then **Integrate "
    "calendar**.\n"
    "3. Scroll down to **Secret address in iCal format**, and press the copy button there. The link "
    "contains the word **private**. A university account may not have it.":
        "1. במחשב, פתחו את [ההגדרות של יומן Google]"
        "(https://calendar.google.com/calendar/r/settings).\n"
        "2. בחרו את היומן שלכם תחת **ההגדרות של היומנים שלי**, ואז **שילוב היומן**.\n"
        "3. גללו למטה אל **כתובת סודית בפורמט iCal**, ולחצו שם על כפתור ההעתקה. בקישור מופיעה "
        "המילה **private**. ייתכן שהוא לא מופיע בחשבון של האוניברסיטה.",
    "1. On your iPhone, open the Calendar app and tap **Calendars**.\n"
    "2. Tap ⓘ next to a calendar in iCloud, and turn on **Public Calendar**.\n"
    "3. Tap **Share Link**, and then **Copy**.":
        "1. באייפון, פתחו את האפליקציה לוח שנה והקישו על **לוחות שנה**.\n"
        "2. הקישו על ⓘ ליד לוח שנה ב-iCloud, והפעילו את **לוח שנה ציבורי**.\n"
        "3. הקישו על **שתף את הקישור**, ואז על **העתק**.",
    "Paste the link here": "הדביקו כאן את הקישור",
    "Connect": "חיבור",
    "Whoever has this link can see your calendar, so don't share it. This phone or computer "
    "remembers it for you. We only look at when your events start and end, and we save nothing.":
        "מי שיש לו את הקישור הזה יכול לראות את היומן שלכם, אז אל תשתפו אותו. הטלפון או המחשב הזה "
        "זוכר אותו בשבילכם. אנחנו בודקים רק מתי האירועים מתחילים ונגמרים, ולא שומרים כלום.",
    "Find my start date": "חישוב תאריך ההתחלה",

    # Plan a task: the answer
    "Start by {date}": "להתחיל עד {date}",
    "That is {days} of work at {hours} a day, with {spare} before the deadline.":
        "זה {days} של עבודה, {hours} ביום, עם {spare} לפני ההגשה.",
    "This is the latest day to start, with {spare} before the deadline. You work the most on the days "
    "when you have the most free time.":
        "זה היום האחרון להתחיל, עם {spare} לפני ההגשה. עובדים הכי הרבה בימים שבהם יש לכם הכי הרבה "
        "זמן פנוי.",
    "**{hours} today**": "**{hours} היום**",
    "**{hours} a day** for {days}": "**{hours} ביום** במשך {days}",
    "Start today": "להתחיל היום",
    "To finish in time you need about {needed}. The latest day to start was {date}.":
        "כדי לסיים בזמן צריך בערך {needed}. היום האחרון להתחיל היה {date}.",
    "This does not fit": "אין מספיק זמן",
    "You would need about {needed}. Make the task smaller, or ask for more time.":
        "זה דורש בערך {needed}. כדאי לצמצם את המטלה או לבקש הארכה.",
    "Expected time": "הזמן הצפוי",
    "There are no reports about tasks like this yet, so the expected time is the same as for an "
    "average student.":
        "עדיין אין דיווחים על מטלות כאלה, אז הזמן הצפוי הוא כמו לסטודנט ממוצע.",
    "Going by similar tasks, we expect it to take about as long as the estimate.":
        "לפי מטלות דומות, זה צפוי לקחת בערך כמו ההערכה.",
    "Going by similar tasks, we expect it to take about {factor} times the estimate.":
        "לפי מטלות דומות, זה צפוי לקחת בערך פי {factor} מההערכה.",
    "This is based on {reports}. Evidence: **{level}**.":
        "זה מבוסס על {reports}. רמת הוודאות: **{level}**.",
    "Low": "נמוכה",
    "Medium": "בינונית",
    "High": "גבוהה",
    "Where the time goes": "לאן הולך הזמן",
    "Tap a question to see its steps.": "לחיצה על שאלה מראה את השלבים שלה.",
    "{minutes} min": "{minutes} דק׳",
    "How hard is it?": "כמה היא קשה?",
    "easy": "קלה",
    "medium": "בינונית",
    "hard": "קשה",
    "Trial and error": "ניסוי וטעייה",
    "We look for free time in your calendar that is close to {hour}:00, with a break of at least "
    "{minutes} minutes before and after everything else.":
        "אנחנו מחפשים ביומן שלכם זמן פנוי שקרוב לשעה {hour}:00, עם הפסקה של לפחות {minutes} דקות "
        "לפני ואחרי כל דבר אחר.",
    "We don't know when you are busy, so we suggest times around {hour}:00. Connect your calendar, "
    "and we look for free time in it.":
        "אנחנו לא יודעים מתי אתם עסוקים, אז אנחנו מציעים זמנים סביב השעה {hour}:00. חברו את היומן "
        "שלכם, ואז נחפש בו זמן פנוי.",
    "When you finish": "כשתסיימו",
    "This phone or computer remembers your task. Open **Report time** and tell us how long it "
    "really took. Every report improves the next recommendation.":
        "הטלפון או המחשב הזה זוכר את המטלה. פתחו את המסך **דיווח זמן** וספרו לנו כמה זמן זה לקח "
        "באמת. כל דיווח משפר את ההמלצה הבאה.",
    "On another phone or computer, this code shows your tasks:":
        "בטלפון אחר או במחשב אחר, הקוד הזה מציג את המטלות שלכם:",
    "Plan another task": "תכנון מטלה נוספת",

    # Report time
    "How long did it really take?": "כמה זמן זה לקח באמת?",
    "Which task did you finish?": "איזו מטלה סיימתם?",
    "Deadline: {date}": "הגשה: {date}",
    "You have no open tasks here. Plan a task first. When you finish it, come back and tell us how "
    "long it took.":
        "אין לכם כאן מטלות פתוחות. קודם מתכננים מטלה. כשתסיימו אותה, חזרו וספרו לנו כמה זמן היא "
        "לקחה.",
    "Tell us about an assignment that you already finished. It takes a minute, and it helps other "
    "students to start in time.":
        "ספרו לנו על מטלה שכבר סיימתם. זה לוקח דקה, ועוזר לסטודנטים אחרים להתחיל בזמן.",
    "Before you started, how many hours did you think it would take?":
        "לפני שהתחלתם, כמה שעות חשבתם שזה ייקח?",
    "How many hours did it really take?": "כמה שעות זה לקח באמת?",
    "Did you submit it on time?": "הגשתם בזמן?",
    "Yes": "כן",
    "No": "לא",
    "Save": "שמירה",
    "Reports are anonymous. We don't ask for names, emails or grades.":
        "הדיווחים אנונימיים. אנחנו לא מבקשים שמות, מיילים או ציונים.",
    "Saved, thank you": "נשמר, תודה",
    "You expected": "חשבתם",
    "Really took": "בפועל",
    "The estimate was about right.": "ההערכה הייתה די מדויקת.",
    "The task took about {ratio} times the estimate.": "המטלה לקחה בערך פי {ratio} מההערכה.",
    "Your report now helps the next student who plans a task like this.":
        "הדיווח שלכם עוזר עכשיו לסטודנטים הבאים שיתכננו מטלה כזאת.",
    "Report another task": "דיווח על מטלה נוספת",

    # Calendar
    "Your calendar": "היומן שלכם",
    "due": "הגשה",
    "The numbers are hours of work.": "המספרים הם שעות עבודה.",
    "Delete": "מחיקה",
    "Delete this task? You can't get it back.": "למחוק את המטלה הזאת? אי אפשר לשחזר אותה.",
    "If you added it to Google Calendar or Apple Calendar, delete it there too.":
        "אם הוספתם אותה ליומן Google או ללוח השנה של Apple, מחקו אותה גם שם.",
    "Yes, delete it": "כן, למחוק",
    "The deadline has passed. If you finished, please report your time.":
        "מועד ההגשה עבר. אם סיימתם, דווחו כמה זמן זה לקח.",
    "There are no open tasks here. When you plan a task, its work days and its deadline appear "
    "in this calendar.":
        "אין כאן מטלות פתוחות. כשתתכננו מטלה, ימי העבודה ומועד ההגשה שלה יופיעו ביומן הזה.",

    # Insights
    "What the reports say": "מה הדיווחים אומרים",
    "We have {reports} so far. The chart appears when there are {needed}. You can add one under "
    "**Report time**.":
        "יש לנו {reports} עד עכשיו. התרשים יופיע כשיהיו {needed}. אפשר להוסיף דיווח במסך "
        "**דיווח זמן**.",
    "Reports": "דיווחים",
    "Average hours": "ממוצע שעות",
    "How do you want to group them?": "איך לקבץ אותם?",
    "By task type": "לפי סוג מטלה",
    "By course": "לפי קורס",
    "Estimated": "הערכה",
    "Actual": "בפועל",
    "Hours": "שעות",
    "{reports} about courses in the other language.": "{reports} על קורסים בשפה השנייה.",
    "With only a few reports, an average can change a lot.":
        "כשיש מעט דיווחים, הממוצע יכול להשתנות הרבה.",

    # The Chrome extension. We also say what its buttons are called in an English Chrome
    "StartBy for Moodle": "StartBy ל-Moodle",
    "Is your homework in Moodle? Get our Chrome extension": "המטלה ב-Moodle? הורידו את התוסף שלנו",
    "Is your homework in Moodle? Then you don't have to upload it. Press our clock next to a "
    "homework, and StartBy opens beside it with everything filled in: the files, the deadline and "
    "the course. It can also remind you of your deadlines.":
        "המטלה שלכם ב-Moodle? אז לא צריך להעלות אותה. לוחצים על השעון שלנו ליד מטלה, ו-StartBy נפתח "
        "לידה כשהכול כבר מלא: הקבצים, מועד ההגשה והקורס. הוא יכול גם להזכיר לכם את מועדי ההגשה.",
    "Download the Chrome extension": "הורדת התוסף ל-Chrome",
    "It is free. It works in Chrome on a computer, but not on a phone. What it sees and what it keeps "
    "is on the page **Privacy and terms**.":
        "התוסף חינמי. הוא עובד ב-Chrome במחשב, אבל לא בטלפון. מה הוא רואה ומה הוא שומר כתוב בדף "
        "**פרטיות ותנאים**.",
    "To open this page on your computer, or to send it to a friend, use this address:":
        "כדי לפתוח את הדף הזה במחשב, או לשלוח אותו לחברים, השתמשו בכתובת הזאת:",
    "How to install it": "איך מתקינים",
    "**1.** In Chrome on your computer, press the button above.":
        "**1.** ב-Chrome במחשב, לחצו על הכפתור למעלה.",
    "**2.** Open a new tab, and go to this address. A website can't open it for you.":
        "**2.** פתחו כרטיסייה חדשה ועברו לכתובת הזאת. אתר לא יכול לפתוח אותה בשבילכם.",
    "**3.** Turn on **Developer mode** in the top corner. Leave it on, because Chrome turns our "
    "extension off without it.":
        "**3.** הפעילו את **מצב פיתוח** (Developer mode) בפינה העליונה. השאירו אותו פועל, כי בלעדיו "
        "Chrome מכבה את התוסף שלנו.",
    "**4.** Press the arrow at the top of Chrome, and drag the file from there onto the page. Let go "
    "of it when Chrome says **Drop to install**.":
        "**4.** לחצו על החץ בחלק העליון של Chrome, וגררו את הקובץ משם אל הדף. שחררו אותו כשכתוב "
        "**יש לשחרר כדי להתקין** (Drop to install).",
    "**5.** Open a homework in Moodle, and press our clock at the top of Chrome. If you don't see it, "
    "press the puzzle piece, and then the pin next to **StartBy for Moodle**.":
        "**5.** פתחו מטלה ב-Moodle, ולחצו על השעון שלנו בחלק העליון של Chrome. אם אתם לא רואים אותו, "
        "לחצו על חלק הפאזל, ואז על הנעץ ליד **StartBy for Moodle**.",
    "Something doesn't work": "משהו לא עובד",
    "**Chrome doesn't take the file:** unpack it. Then press **Load unpacked** on the same page, and "
    "choose the unpacked folder. Don't delete this folder, because Chrome reads the extension from "
    "there.":
        "**Chrome לא מקבל את הקובץ:** חלצו את הקבצים שבתוכו. אחר כך לחצו באותו דף על **טעינת פריט "
        "Unpacked**, או באנגלית **Load unpacked**, ובחרו את התיקייה שנוצרה. אל תמחקו אותה, כי Chrome "
        "קורא ממנה את התוסף.",
    "**Chrome warns you about the file:** few people have downloaded it so far, so Chrome doesn't "
    "know it. You can still choose to keep it.":
        "**Chrome מזהיר מפני הקובץ:** מעט אנשים הורידו אותו עד עכשיו, ולכן Chrome לא מכיר אותו. אפשר "
        "לבחור לשמור אותו בכל זאת.",
    "**You can't turn on Developer mode:** maybe your university or your employer manages this "
    "computer. Try it on your own one.":
        "**אי אפשר להפעיל את מצב הפיתוח:** אולי האוניברסיטה או מקום העבודה מנהלים את המחשב הזה. נסו "
        "במחשב שלכם.",
    "Get a new version": "איך מקבלים גרסה חדשה",
    "Download the file again, and drag it onto the same page. It replaces the old version, and your "
    "reminders stay on.":
        "הורידו את הקובץ שוב, וגררו אותו אל אותו דף. הוא מחליף את הגרסה הישנה, והתזכורות ממשיכות.",

    # Privacy
    "Privacy and terms": "פרטיות ותנאים",
    "What we save": "מה אנחנו שומרים",
    "When you plan or report a task, we save what you tell us about it: the course, the kind of task, "
    "the dates and the hours, with a random code. We don't ask for names, emails, student numbers or "
    "grades. We are students, and these numbers are for our course project, so they are also in its "
    "[public files](https://github.com/NCcity/startby/tree/main/data).":
        "כשמתכננים מטלה או מדווחים עליה, אנחנו שומרים את מה שאתם מספרים לנו עליה: הקורס, סוג המטלה, "
        "התאריכים והשעות, עם קוד אקראי. אנחנו לא מבקשים שמות, מיילים, מספרי סטודנט או ציונים. אנחנו "
        "סטודנטים, והמספרים האלה הם בשביל פרויקט בקורס שלנו, ולכן הם נמצאים גם "
        "[בקבצים הציבוריים](https://github.com/NCcity/startby/tree/main/data) שלו.",
    "Your assignment": "המטלה שלכם",
    "Google's AI reads it to work out the time, and Google may use it to improve its products. We "
    "don't save it.":
        "הבינה המלאכותית של Google קוראת אותה כדי לחשב את הזמן, ו-Google עשויה להשתמש בה כדי לשפר את "
        "המוצרים שלה. אנחנו לא שומרים אותה.",
    "If you use our Chrome extension": "אם משתמשים בתוסף שלנו ל-Chrome",
    "When you press its button on the page of a homework in Moodle, it brings the homework to StartBy: "
    "its files or its text, its title, its course and its deadline. It works with the sign-in that you "
    "already have, and it doesn't see your password. Google's AI gets the title and the name of the "
    "course too, but we don't save them.\n\n"
    "For the reminders, it keeps a list of your open homework in your browser. If you press **Remind "
    "me of homework in Moodle**, it also looks for new homework whenever you open a page of your "
    "Moodle. To delete the list, remove the extension.":
        "כשלוחצים על הכפתור שלו בעמוד של מטלה ב-Moodle, הוא מביא את המטלה ל-StartBy: את הקבצים או "
        "הטקסט שלה, את הכותרת, את הקורס ואת מועד ההגשה. הוא משתמש בהתחברות שכבר יש לכם, ולא רואה את "
        "הסיסמה שלכם. הבינה המלאכותית של Google מקבלת גם את הכותרת ואת שם הקורס, אבל אנחנו לא שומרים "
        "אותם.\n\n"
        "בשביל התזכורות הוא שומר בדפדפן שלכם רשימה של המטלות הפתוחות. אם לוחצים על **תזכירו לי מטלות "
        "מ-Moodle**, הוא גם מחפש מטלות חדשות בכל פעם שאתם פותחים עמוד ב-Moodle שלכם. כדי למחוק את "
        "הרשימה, הסירו את התוסף.",
    "What stays in your browser": "מה נשאר בדפדפן שלכם",
    "This phone or computer remembers your courses, your tasks with their deadlines, your work times, "
    "your free hours and the connection to your calendar. To delete them, delete the data of this site "
    "in your browser.":
        "הטלפון או המחשב הזה זוכר את הקורסים שלכם, את המטלות עם מועדי ההגשה, את זמני העבודה, את השעות "
        "הפנויות ואת החיבור ליומן. כדי למחוק אותם, מחקו בדפדפן את הנתונים של האתר הזה.",
    "If you connect a calendar with its link": "אם מחברים יומן דרך הקישור שלו",
    "We only look at when your events start and end, and we save nothing.":
        "אנחנו בודקים רק מתי האירועים מתחילים ונגמרים, ולא שומרים כלום.",
    "If you sign in with Google": "אם מתחברים עם Google",
    "You let StartBy do three things:\n"
    "1. See the list of your calendars, and when you are busy in them. We don't see what your events "
    "are about.\n"
    "2. Make one new calendar with the name StartBy.\n"
    "3. Add your work times and deadlines to this new calendar, and change or delete them. StartBy "
    "can't change your other calendars.\n\n"
    "We use this only to find free time and to add your work times and deadlines. The list of your "
    "calendars contains your email address, but we don't save the list or anything else from your "
    "calendars. We don't give it to anybody, and we don't use it for ads or to train an AI. To end "
    "it, press **Disconnect** on the screen **Plan a task**, or remove StartBy in your "
    "[Google account](https://myaccount.google.com/connections). The calendar StartBy stays in your "
    "Google Calendar until you delete it there.":
        "אתם מאפשרים ל-StartBy לעשות שלושה דברים:\n"
        "1. לראות את רשימת היומנים שלכם, ומתי אתם עסוקים. אנחנו לא רואים במה עוסקים האירועים.\n"
        "2. ליצור יומן חדש אחד בשם StartBy.\n"
        "3. להוסיף ליומן החדש את זמני העבודה ומועדי ההגשה שלכם, ולשנות או למחוק אותם. StartBy לא "
        "יכול לשנות את היומנים האחרים שלכם.\n\n"
        "אנחנו משתמשים בזה רק כדי למצוא זמן פנוי וכדי להוסיף את זמני העבודה ומועדי ההגשה. ברשימת "
        "היומנים מופיעה כתובת המייל שלכם, אבל אנחנו לא שומרים את הרשימה או כל דבר אחר מהיומנים "
        "שלכם. אנחנו לא מעבירים את זה לאף אחד, ולא משתמשים בזה לפרסומות או לאימון של בינה מלאכותית. "
        "כדי לסיים את החיבור, לחצו על **ניתוק** במסך **תכנון מטלה**, או הסירו את StartBy "
        "[בחשבון Google](https://myaccount.google.com/connections) שלכם. היומן StartBy נשאר ביומן "
        "Google שלכם עד שתמחקו אותו שם.",
    "Terms of use": "תנאי שימוש",
    "StartBy is a free student project. Its times are only estimates, so check your deadlines "
    "yourself. We can't promise that the app always works or that it keeps your tasks.":
        "StartBy הוא פרויקט סטודנטים חינמי. הזמנים שלו הם רק הערכות, אז בדקו את מועדי ההגשה בעצמכם. "
        "אנחנו לא יכולים להבטיח שהאפליקציה תמיד תעבוד או שהיא תשמור את המטלות שלכם.",
    "Questions?": "שאלות?",
    "Write to us on [GitHub](https://github.com/NCcity/startby/issues).":
        "כתבו לנו [ב-GitHub](https://github.com/NCcity/startby/issues).",

    # Messages next to a field
    "Choose a task type from the list.": "בחרו סוג מטלה מהרשימה.",
    "Choose a course from the list.": "בחרו קורס מהרשימה.",
    "Choose a task from the list.": "בחרו מטלה מהרשימה.",
    "Take a picture of the assignment, upload it, or paste its text.":
        "צלמו את המטלה, העלו אותה, או הדביקו את הטקסט שלה.",
    f"Enter a number of hours from {config.MIN_ESTIMATED_HOURS} to {config.MAX_ESTIMATED_HOURS}.":
        f"הזינו מספר שעות בין {config.MIN_ESTIMATED_HOURS} ל-{config.MAX_ESTIMATED_HOURS}.",
    f"Enter a number of hours from {config.MIN_ACTUAL_HOURS} to {config.MAX_ACTUAL_HOURS}.":
        f"הזינו מספר שעות בין {config.MIN_ACTUAL_HOURS} ל-{config.MAX_ACTUAL_HOURS}.",
    f"Enter a number of hours from {config.MIN_HOURS_PER_DAY} to {config.MAX_HOURS_PER_DAY}.":
        f"הזינו מספר שעות בין {config.MIN_HOURS_PER_DAY} ל-{config.MAX_HOURS_PER_DAY}.",
    "Choose a deadline.": "בחרו תאריך הגשה.",
    "This time is already over. Choose a later one.": "השעה הזאת כבר עברה. בחרו שעה מאוחרת יותר.",
    "The deadline has already passed. Choose today or a later day.":
        "התאריך הזה כבר עבר. בחרו את היום או תאריך מאוחר יותר.",
    "We can't find this plan code. Check it and try again.":
        "לא מצאנו את קוד התכנון הזה. בדקו אותו ונסו שוב.",
    "This plan already has a report.": "כבר יש דיווח לתכנון הזה.",
    "Choose Yes or No.": "בחרו כן או לא.",
    "We can't reach our data right now. Please try again in a minute.":
        "אין לנו כרגע גישה לנתונים. נסו שוב בעוד דקה.",
    "The AI can't read the assignment right now. Please try again in a minute.":
        "הבינה המלאכותית לא יכולה לקרוא את המטלה כרגע. נסו שוב בעוד דקה.",
    "The AI can't open this file. It may be broken or have a password. Take pictures of the pages "
    "instead, or paste the text.":
        "הבינה המלאכותית לא יכולה לפתוח את הקובץ הזה. אולי הוא פגום או מוגן בסיסמה. צלמו את העמודים "
        "במקום זה, או הדביקו את הטקסט.",
    "We found no questions in this assignment. Is it the right one, and easy to read?":
        "לא מצאנו שאלות במטלה הזאת. האם זאת המטלה הנכונה, וקל לקרוא אותה?",
    "We can't read your calendar. Check the link, or type the hours yourself.":
        "אי אפשר לקרוא את היומן שלכם. בדקו את הקישור, או הזינו את השעות בעצמכם.",
    "We can't read your calendar right now. Connect it again, or type the hours yourself.":
        "אי אפשר לקרוא את היומן שלכם כרגע. חברו אותו שוב, או הזינו את השעות בעצמכם.",
    "We can't reach Google Calendar right now. Please try again in a minute.":
        "אי אפשר להגיע ליומן Google כרגע. נסו שוב בעוד דקה.",
    "We can't reach Google Calendar right now. This task is still there, so please delete it "
    "yourself.":
        "אי אפשר להגיע ליומן Google כרגע. המטלה הזאת עדיין שם, אז מחקו אותה בעצמכם.",
    "The sign-in with Google has ended. Please sign in again.":
        "החיבור לחשבון Google הסתיים. היכנסו שוב.",
    "StartBy needs every box in Google's window. Please sign in again, and tick them all.":
        "StartBy צריך את כל ההרשאות שבחלון של Google. היכנסו שוב, וסמנו את כולן.",
    "This is not the right link. From Google, copy the **Secret address in iCal format**: it contains "
    "the word **private**. From Apple, copy the **Share Link**.":
        "זה לא הקישור הנכון. מ-Google צריך להעתיק את הקישור שתחת **כתובת סודית בפורמט iCal**, "
        "שמופיעה בו המילה **private**. מ-Apple צריך להעתיק את הקישור דרך **שתף את הקישור**.",
    "We can't open one of the pictures. Please take it again.":
        "אי אפשר לפתוח אחת מהתמונות. צלמו אותה שוב.",
}
