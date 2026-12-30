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
    "question": ("שאלה אחת", "שתי שאלות", "שאלות"),
    "page": ("עמוד אחד", "שני עמודים", "עמודים"),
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
    "Your plan code": "קוד התכנון שלכם",
    "For example AB2CD": "לדוגמה AB2CD",
    "What kind of task is it?": "מה סוג המטלה?",
    "What subject is it?": "מה המקצוע?",

    # Task types and subjects
    "Programming assignment": "מטלת תכנות",
    "Problem set": "תרגיל בית",
    "Essay or report": "עבודה כתובה או דוח",
    "Presentation": "מצגת",
    "Reading and summary": "קריאה וסיכום",
    "Math": "מתמטיקה",
    "Statistics": "סטטיסטיקה",
    "Microeconomics": "מיקרו כלכלה",
    "Macroeconomics": "מאקרו כלכלה",
    "Programming": "תכנות",
    "Accounting": "חשבונאות",
    "Other": "אחר",

    # Plan a task: the form
    "When do you have to start?": "מתי חייבים להתחיל?",
    "Enter your task. We correct the estimate using what other students reported.":
        "הזינו את המטלה. נתקן את ההערכה לפי מה שסטודנטים אחרים דיווחו.",
    "How do you want to estimate the time?": "איך להעריך את הזמן?",
    "My own estimate": "הערכה שלי",
    "From a PDF": "לפי קובץ PDF",
    "Upload the assignment": "העלו את המטלה",
    "Also ask Google's AI": "לשאול גם את הבינה המלאכותית של גוגל",
    "The AI gets the text of the file, and Google may use it to improve its products. "
    "We save only numbers, never the file.":
        "הבינה המלאכותית מקבלת את הטקסט של הקובץ, וגוגל עשויה להשתמש בו כדי לשפר את המוצרים "
        "שלה. אנחנו שומרים רק מספרים, אף פעם לא את הקובץ.",
    "We save only numbers, never the file.": "אנחנו שומרים רק מספרים, אף פעם לא את הקובץ.",
    "We can't open this file. Try another one, or use your own estimate.":
        "אי אפשר לפתוח את הקובץ הזה. נסו קובץ אחר, או השתמשו בהערכה שלכם.",
    "We counted {questions} on {pages}. Change the number if it is not right.":
        "ספרנו {questions}. בקובץ יש {pages}. אם מספר השאלות לא נכון, שנו אותו.",
    "This PDF has no text that we can read. Please count the questions yourself.":
        "אין בקובץ הזה טקסט שאפשר לקרוא. ספרו את השאלות בעצמכם.",
    "How many questions do you have to solve?": "כמה שאלות צריך לפתור?",
    "How many hours do you think it will take?": "כמה שעות זה ייקח, לדעתכם?",
    "When is the deadline?": "מתי צריך להגיש?",
    "How many free hours a day do you have for it?": "כמה שעות פנויות ביום יש לכם בשביל המטלה?",
    "Find my start date": "חישוב תאריך ההתחלה",

    # Plan a task: the answer
    "Start by :primary[{date}]": "להתחיל עד :primary[{date}]",
    "That is {days} of work at {hours} a day, with {spare} before the deadline.":
        "זה {days} של עבודה, {hours} ביום, עם {spare} לפני ההגשה.",
    "**{hours} today**": "**{hours} היום**",
    "**{hours} a day** for {days}": "**{hours} ביום** במשך {days}",
    "Start :primary[today]": "להתחיל :primary[היום]",
    "To finish in time you need about {needed}. The latest day to start was {date}.":
        "כדי לסיים בזמן צריך בערך {needed}. היום האחרון להתחיל היה {date}.",
    "This does not fit": "אין מספיק זמן",
    "You would need about {needed}. Make the task smaller, or ask for more time.":
        "זה דורש בערך {needed}. כדאי לצמצם את המטלה או לבקש הארכה.",
    "Estimate from the PDF": "הערכה לפי הקובץ",
    "Your estimate": "ההערכה שלכם",
    "Expected time": "הזמן הצפוי",
    "We counted {questions} on {pages}. That gives about {hours}.":
        "ספרנו {questions}. בקובץ יש {pages}. זה נותן בערך {hours}.",
    "The AI expects about {hours}, so we combined the two.":
        "לפי הבינה המלאכותית זה ייקח בערך {hours}, אז שילבנו בין שתי ההערכות.",
    "The AI did not answer, so we used only our counting.":
        "הבינה המלאכותית לא ענתה, אז השתמשנו רק בספירה שלנו.",
    "There are no reports about tasks like this yet, so the expected time is the same as the "
    "estimate.":
        "עדיין אין דיווחים על מטלות כאלה, אז הזמן הצפוי שווה להערכה.",
    "Going by similar tasks, we expect it to take about as long as the estimate.":
        "לפי מטלות דומות, זה צפוי לקחת בערך כמו ההערכה.",
    "Going by similar tasks, we expect it to take about {factor} times the estimate.":
        "לפי מטלות דומות, זה צפוי לקחת בערך פי {factor} מההערכה.",
    "This is based on {reports}. Evidence: **{level}**.":
        "זה מבוסס על {reports}. רמת הוודאות: **{level}**.",
    "Low": "נמוכה",
    "Medium": "בינונית",
    "High": "גבוהה",
    "Keep your plan code": "שמרו את קוד התכנון",
    "When you finish, enter this code under **Report time** and tell us how long it really took. "
    "Every report improves the next recommendation.":
        "כשתסיימו, הזינו את הקוד הזה במסך **דיווח זמן** וספרו לנו כמה זמן זה לקח באמת. "
        "כל דיווח משפר את ההמלצה הבאה.",
    "Your task is now in your **Calendar**. This code opens it on any device.":
        "המטלה נמצאת עכשיו ב**יומן** שלכם. הקוד הזה פותח אותו בכל מכשיר.",
    "Plan another task": "תכנון מטלה נוספת",

    # Report time
    "How long did it really take?": "כמה זמן זה לקח באמת?",
    "What do you want to report?": "על מה לדווח?",
    "I have a plan code": "יש לי קוד תכנון",
    "I already finished a task": "כבר סיימתי מטלה",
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
    "Estimated": "הערכה",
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
    "The deadline has passed. If you finished, please report your time.":
        "מועד ההגשה עבר. אם סיימתם, דווחו כמה זמן זה לקח.",
    "Work {hours} on {day}.": "לעבוד {hours} ב{day}.",
    "Work {hours} a day, from {first_day} to {last_day}.":
        "לעבוד {hours} ביום, מ{first_day} עד {last_day}.",
    "Deadline: {date}. Plan code: {code}": "הגשה: {date}. קוד תכנון: {code}",
    "There are no open tasks here. When you plan a task, its work days and its deadline appear "
    "in this calendar.":
        "אין כאן מטלות פתוחות. כשתתכננו מטלה, ימי העבודה ומועד ההגשה שלה יופיעו ביומן הזה.",
    "Do you have a plan code from before? It opens your calendar.":
        "יש לכם קוד תכנון מפעם קודמת? הוא פותח את היומן שלכם.",
    "Open my calendar": "פתיחת היומן",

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
    "By subject": "לפי מקצוע",
    "Actual": "בפועל",
    "Hours": "שעות",
    "With only a few reports, an average can change a lot.":
        "כשיש מעט דיווחים, הממוצע יכול להשתנות הרבה.",

    # Messages next to a field
    "Choose a task type from the list.": "בחרו סוג מטלה מהרשימה.",
    "Choose a subject from the list.": "בחרו מקצוע מהרשימה.",
    f"Enter a number of hours from {config.MIN_ESTIMATED_HOURS} to {config.MAX_ESTIMATED_HOURS}.":
        f"הזינו מספר שעות בין {config.MIN_ESTIMATED_HOURS} ל-{config.MAX_ESTIMATED_HOURS}.",
    f"Enter a number of hours from {config.MIN_ACTUAL_HOURS} to {config.MAX_ACTUAL_HOURS}.":
        f"הזינו מספר שעות בין {config.MIN_ACTUAL_HOURS} ל-{config.MAX_ACTUAL_HOURS}.",
    f"Enter a number of hours from {config.MIN_HOURS_PER_DAY} to {config.MAX_HOURS_PER_DAY}.":
        f"הזינו מספר שעות בין {config.MIN_HOURS_PER_DAY} ל-{config.MAX_HOURS_PER_DAY}.",
    f"Enter a number of questions from {config.MIN_QUESTIONS} to {config.MAX_QUESTIONS}.":
        f"הזינו מספר שאלות בין {config.MIN_QUESTIONS} ל-{config.MAX_QUESTIONS}.",
    "Choose a deadline.": "בחרו תאריך הגשה.",
    "The deadline has already passed. Choose today or a later day.":
        "התאריך הזה כבר עבר. בחרו את היום או תאריך מאוחר יותר.",
    "We can't find this plan code. Check it and try again.":
        "לא מצאנו את קוד התכנון הזה. בדקו אותו ונסו שוב.",
    "This plan already has a report.": "כבר יש דיווח לתכנון הזה.",
    "Choose Yes or No.": "בחרו כן או לא.",
    "We can't reach our data right now. Please try again in a minute.":
        "אין לנו כרגע גישה לנתונים. נסו שוב בעוד דקה.",
}
