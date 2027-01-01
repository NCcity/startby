# StartBy

StartBy tells a student how long an assignment will really take, and the latest day to start.
An AI looks at every question of the assignment, and the app works out how long an average student
needs for it. Then the app corrects the total using anonymous reports from other students, and puts
the work days in a calendar.

Our final project for the course Computational Thinking and Programming.

**The live app:** <https://startby-app.streamlit.app>, or [in Hebrew](https://startby-app.streamlit.app/?lang=he)

If nobody opens the app for 12 hours, it goes to sleep. Click **Yes, get this app back up!** to
wake it.

To test it, go through our five [test scenarios](docs/test_scenarios.md). They need no account.

## The files

| File | Part | What it does |
|---|---|---|
| `model.py` | Model | Reads and adds rows in the Google Sheet, reads the list of courses, asks the AI, reads a calendar through its link, packs our Chrome extension |
| `google_account.py` | Model | The sign-in with Google: reads when the user is busy, and puts the work times in their Google Calendar |
| `controller.py` | Controller | Adds up and corrects the estimate, counts free hours, finds the start date and the time slots, fills the calendars, checks what users type |
| `views/` | View | The four screens: `plan.py`, `report.py`, `my_calendar.py` and `insights.py`, and the pages `extension.py` and `privacy.py`. `common.py` holds the parts they share, `times.py` the work times of the tasks, `change.py` the option to change a task, `sign_in.py` the button for the sign-in, `memory.py` what the browser remembers, `hebrew.py` the Hebrew texts and `style.css` the look |
| `pictures/` | View | The drawings of our clock, and the pictures of Chrome for the page `extension.py` |
| `extension/` | | Our Chrome extension, which shows the app next to a homework in Moodle and reminds the student of it |
| `app.py` | | Starts the app and handles the navigation |
| `config.py` | | All the numbers and names, in one place |
| `tests/` | | Checks for the controller, the model and the screens |
| `data/` | | The degrees and courses, and the tables as CSV files for the notebook |
| `notebook/` | | Our analysis of the reports |
| `docs/` | | The algorithm, our logs, two sample assignments and the submission material |

## How it calculates

The code is in `controller.py`, in this order. All the numbers are in `config.py`.

1. **The estimate.** Google's AI gets the assignment, as pictures, a PDF or text. First it looks for
   the deadline, the course and the kind of task. The app fills them in, and the user can correct
   them. Then the AI goes through every question by itself, the way an average college student
   would, and gives each step its minutes: understanding what is asked, reading, looking things up,
   working it out, writing it down and checking it. Trial and error gets its own minutes: being
   stuck, trying a wrong way and correcting mistakes. The estimate is the sum of all these minutes.
   The number of questions or pages does not count, only the work in them. The instructions for the
   AI are `DETAILS_ROLE` and `AI_ROLE` in `config.py`.
2. **The correction.** Every report has a ratio: the real hours divided by the estimated hours. We
   use the reports of the same task type. First the reports from other courses move the starting
   factor. Then the reports from the same course correct it, so they count the most. With only a
   few reports the factor changes slowly.
3. **The start date.** The user types how many hours a day they have for the task. The expected
   hours divided by these hours, rounded up, give the work days. We count them back from the
   deadline and keep one spare day.
4. **A connected calendar.** The user can sign in with Google, or connect a calendar with its
   private link. Then every day gets its own hours. The app looks at every day until the deadline,
   from 8:00 to 22:00, and counts the half hours without an event. The half hour before an event
   and the one after it don't count, because everybody needs a break. It suggests 20% of the
   average free time a day for this task, and the user can change it. A day with twice as much free
   time then gets twice as much work. We round down to half hours, and a day with time for less
   than one hour of work gets none. For the start date we count back from the last work day until
   the hours are enough.
5. **The time slots.** The start date is the latest day to start, but it is better to start early.
   So the work begins today, and the user can choose another day until the start date. Every work
   day gets a time slot, as long as the hours of that day. The app looks for the free time that is
   closest to 17:00, between the user's events and their other tasks, with a break of half an hour
   before and after each of them. It splits the hours if no free time is long enough. If the
   deadline is too close, it looks for more hours a day, up to 12. For the first day the app also
   shows the other free times, one for every hour, and the user can choose one of them. If the app
   looks for time again later, such as after the sign-in, the work still begins on that day, as
   close to the chosen time as possible.
6. **Changes.** The user can give a task another deadline, also with its hour, and move every time
   slot to another day or time. On another day it keeps its time if that is free, and otherwise it
   gets the free time that is closest to it. After another deadline, the app calculates the start
   date again, and looks for new time slots for the work that is still to come. If the user chose a
   time slot by hand, they all stay, as long as they end before the new deadline. If the deadline
   has an hour, new time slots end at least half an hour before it. The user can also correct the
   course and the kind of a task. That does not change its hours, but the report about it then counts
   for the right course and kind.
7. **From here to the user's calendar.** After the sign-in with Google, one button puts all the
   time slots and the deadline in a new calendar with the name StartBy. If the user then chooses
   another day or time, reports their time or deletes the task, they change there too. Without the
   sign-in, every time slot and the deadline have their own button, because a link to Google
   Calendar can hold only one event. For Apple Calendar one file holds them all. The deadline is an
   event for the whole day, and it does not count as busy time.

The 20%, the hours of the day, 17:00 and the break are our own choices. In a normal week, 20% gives
about 2 hours a day. In an
[American survey](https://nsse.indiana.edu/research/annual-results/2022/access/s1.fig2.html),
students studied about 15 hours a week for all their courses together.

If no AI answers, the app says so and keeps what the user typed. It never makes up an estimate.

We tell the AI how fast an average student works. The speeds for reading and writing come from the
[Workload Estimator](https://cat.wfu.edu/resources/workload/estimationdetails/) of Wake Forest
University. For writing, it has a table from 45 minutes to 5 hours for 250 words, and we chose one
hour, its number for a student's own thoughts with a little drafting. That table rests on only one
study.

For short explanations, graphs and exercises that repeat we found no such table, so these speeds are
our own. We compared the estimates of three real exercises with the times that one student gave us,
and changed the speeds until they were closer:

| Exercise | The student | Our estimate |
|---|---|---|
| Calculus | 3 hours | 3.9 hours |
| Statistics | 3.5 hours | 2.4 hours |
| Microeconomics | expected 1.4 hours, and 2 at most | 1.7 hours |

These are the times of one student, so they are not much to go by. The AI also gives a somewhat
different answer every time. The reports of more students have to show if the speeds are right.

## What we save

Only numbers and choices from a list: no names, no emails, no grades, and nothing of the
assignment. The assignment goes to Google's AI, and Google may use it to improve its products. The
app says so below the text field. We make every picture smaller before we send it, and leave out
what a phone hides in it, such as the place.

Nobody has to sign in. The user's own browser remembers their courses of this semester, the code of
their tasks and the time slots. So the courses are one tap away, and the screens **Report time** and
**Calendar** show the user's own tasks. On another phone or computer, a plan code brings the tasks
there, and the app looks for new time slots. Safari on an iPhone may forget them after a week
without a visit, and then a plan code helps too.

The user can delete a task on the screen **Calendar**. The app only ever adds rows to the sheet, so
the task's row stays in `plans`, and its code goes to the tab `deleted`. To bring a task back,
delete its row in that tab. A deleted task never has a report, so it doesn't change the results.

It is the same with another deadline, another course or another kind of task: the row in `plans`
stays as it was, and the new values go to the tab `changes`. If a task has more than one row there,
the last one counts.

To connect a calendar, the user can sign in with Google. They allow StartBy to see when they are
busy, and to make a calendar of its own. The app can't see what their events are about, and it can't
change their other calendars. Google then gives us a permission, called a refresh token. It stays in
the user's own browser, so they sign in only once on every phone or computer, and it works only
together with the secret of our app. Safari on an iPhone may forget it after a week without a visit.

The other way is to paste the private link of a calendar, which Google Calendar and Apple Calendar
offer in their settings. Whoever has this link can see the whole calendar, so it stays in the
user's own browser. The app uses it to read when the events start and end. It never writes the link
or the events in our sheet or in its log.

Anyone who has a plan code can open its calendar. The codes are public in `data/plans.csv`, but a
calendar shows only task types, courses, dates and hours, and never who made it.

To try the app, use one of our invented assignments:
[English](docs/sample_assignment_en.pdf) or [Hebrew](docs/sample_assignment_he.pdf).

## The Chrome extension for Moodle

On the page of a homework in Moodle, the student presses our clock. StartBy opens in a panel next to
the page, and Moodle gives it everything: the files, the exact deadline, the title and the name of
the course. The AI finds the course in our list and the kind of task, and the answer comes by itself.
Only the first time, the student also types how many free hours a day they have. It needs no
permission from the university, because it works with the sign-in that the student already has in
Moodle, and it changes nothing there.

The extension also shows reminders, and each of them only once:

| The reminder | When it comes | A press on it opens |
|---|---|---|
| How long did it take? | The homework is handed in, or its deadline is over | The screen **Report time** |
| The deadline is close | From the morning of the day before | The homework in Moodle |
| When do you have to start? | A homework in Moodle is due within two weeks and has no plan | The homework with our panel |

**To install it,** open <https://startby-app.streamlit.app/extension> in Chrome on a computer. This page
of the app has a button that downloads the extension, and it shows every step with a picture, in
English and in Hebrew. The home screen has a link to it. In short:

1. Download the file `startby-extension.zip`. You don't have to unpack it.
2. Open `chrome://extensions` and turn on **Developer mode** in the top corner. Leave it on, because
   Chrome turns our extension off without it.
3. Drag the file onto this page, for example from the arrow with the downloads at the top of Chrome.

To get a new version, do the same again. It replaces the old one, because both have the same `key` in
`manifest.json`. So never change the key. The app packs the file from the folder `extension/` at that
moment, so it always has the newest version. After a change, give `manifest.json` a new `version`, to
see on the page `chrome://extensions` which one you have.

To try out a change of your own, click **Load unpacked** on the page `chrome://extensions` and choose
the folder `extension`. After every other change, press the round arrow of StartBy for Moodle there.

**How it works:**

| File | Where it runs | What it does |
|---|---|---|
| `manifest.json` | | Tells Chrome the name of the extension and what it may do |
| `panel.js` | In the panel | Reads the homework on the page, gets its files and shows StartBy with it |
| `moodle.js` | In the Moodle page | Finds the files of the teacher, the course and the deadline, and asks Moodle which homework is open |
| `startby.js` | In StartBy | Waits until the app is ready and puts the files in its field for files. Tells the reminders which tasks the student has |
| `background.js` | In the background | Opens the panel, remembers which homework is open and shows the reminders |
| `reminders.js` | In the background | Decides which reminders fit now, and writes them |

- **What it may see.** The extension can look at a page only after the student presses the clock
  there. With the button **Remind me of homework in Moodle**, the student can also allow it to look
  at every page of their Moodle. Then it knows about new homework as soon as they open Moodle.
- **Open homework.** Moodle's own dashboard has a list of the homework that is still to do, and the
  extension asks for the same list. There it finds the exact title, course and deadline. If a
  homework is not in the list, such as one without a deadline, it reads them on the page. If a
  homework is gone from the list before its deadline, it is handed in. The extension only asks while
  the student uses Moodle, so it never keeps them signed in.
- **Files and deadline.** It keeps the files only until StartBy has them. The rest travels in the
  link, such as `?deadline=2027-01-20T23:59`, and `views/plan.py` fills it in. That includes what the
  teacher wrote next to the files, because it can say to solve only some of the questions. If Moodle
  says midnight, we write 23:59 of the day before, because that is the last day to work on it.
- **The course.** StartBy remembers which course in our list belongs to a course in Moodle. If the
  student corrects it once, the next homework of this course is right.

**What it can't do:**

- StartBy reads only PDFs and pictures. If the homework is a Word file, the student saves it as a PDF.
- If there is no file on the page of a homework, it shows the files in the same part of the course,
  and the student ticks the right one. In a folder with several files, they also tick the one that
  they want to plan. If the file is somewhere else, they add it in StartBy.
- Reminders come only while Chrome runs. From 22:00 to 8:00 they wait, unless the student opens
  Moodle.
- It doesn't work on a phone, because Chrome has no extensions there.
- Moodle can look a little different at every university. We tried the extension with Moodle 4.5 and
  5.0, in English and in Hebrew.

## The link for classmates

The screen **Report time** is only for tasks that were planned in the app. To collect more reports,
we send classmates another link: <https://startby-app.streamlit.app/report?finished=1>. There they
report an assignment that they already finished. The AI reads the assignment and estimates it, and
the student tells us how long they had expected and how long it really took. These rows have
`is_retro` in `plans`.

## The courses

`data/courses.csv` has 831 courses in 31 bachelor's degrees at Reichman University. They come from
the newest yearbooks and course lists we found on runi.ac.il, from 2024-25 to 2026-27.

- Business administration and psychology in Hebrew, and entrepreneurship in English, are from
  2024-25.
- Artificial intelligence, and sustainability with entrepreneurship or with business
  administration, have only their first year.
- Entrepreneurship and sustainability in English is missing. We found no list of its courses.
- A course that is taught in both languages is two courses here, one in English and one in Hebrew.

An English screen shows only the 10 English degrees and their 316 courses, and a Hebrew screen only
the 21 Hebrew degrees and their 515 courses. Some courses of the Hebrew degrees have an English
name, such as Machine Learning.

To add a course, add a row with its degree, its language (`en` or `he`), a new `course_id` and its
name. Never change a `course_id`, because the saved plans use it.

## The analysis

[Open the notebook in Colab](https://colab.research.google.com/github/NCcity/startby/blob/main/notebook/analysis.ipynb)
and choose **Runtime > Run all**. It reads the CSV files in `data/` from GitHub, so it needs no
uploads and no keys. To keep your work, open the **File** menu and save a copy to GitHub, with this
repository, the branch `main` and the file path `notebook/analysis.ipynb`.

**To add new reports to the CSV files:**

1. Open the Google Sheet and choose **File > Make a copy**. Work in the copy, so that nothing can
   happen to the app's data.
2. In the copy, open the tab `plans` and delete the column `calendar_code`. It shows which tasks
   belong to the same student, and the analysis doesn't need it.
   If the last row of a task in the tab `changes` has another `course_id` or `type_id`, copy them to
   its row in `plans`, because the student has corrected them.
3. In the same tab, choose **File > Download > Comma-separated values (.csv)**. Do this in the tab
   `reports` too, and rename the two files to `plans.csv` and `reports.csv`. Don't save them with
   Excel, because it can change the codes and the dates.
4. On GitHub, open the folder `data` and choose **Add file > Upload files**. Add both files and
   click **Commit changes**. The notebook can take five minutes to see them.

**To send our results to the app,** add a file `data/factors.csv` in the same way. It has one row
for each task type, and these columns:

| Column | What it holds |
|---|---|
| `type_id` | The task type, such as `T2` |
| `mean_ratio` | The average ratio after cleaning |
| `n` | How many reports are behind it. The app skips a type with fewer than 3 |
| `cutoff` | `submitted_at` of the newest report we used, with its time zone (`+02:00`). The app adds only newer reports |

The ratio is `actual_hours` divided by `estimated_hours`. After the upload, make one plan in test
mode to check that the app still works.

## Run it on your computer

You need Python 3.11 or newer. In a terminal, in this folder:

    python -m pip install -r requirements.txt
    python -m pytest
    python -m streamlit run app.py

The last line opens the app in your browser. It needs the Google Sheet and the AI, so do the steps
below first.

## Test mode

Add `?test=1` to the end of the app's link. New rows are then marked `test`, and the results use
both real and test rows. Without it, only real rows count. This way you can try everything without
changing the real results.

## Connect the Google Sheet

One team member does this once, with a **personal** Google account. A university account may
block it. It is free, and it does not need a payment card or the free trial.

1. Open <https://sheets.new> and name the sheet `StartBy data`. Leave it empty. The app adds the
   tabs and headings by itself.
2. Open <https://console.cloud.google.com/projectcreate>, name the project `StartBy` and click
   **Create**. Wait until it is ready, then choose it in the project list at the top of the page.
3. Open <https://console.cloud.google.com/apis/library/sheets.googleapis.com>, check that
   `StartBy` is selected at the top, and click **Enable**.
4. Open <https://console.cloud.google.com/iam-admin/serviceaccounts> and click
   **Create service account**. Name it `startby-app`, click **Create and continue**, leave the
   other parts empty and click **Done**.
5. Click the new account's email address. Open the **Keys** tab, choose **Add key**, then
   **Create new key**, then **JSON**, then **Create**. A file downloads. This is the key.
6. Copy the service account's email address, which ends in `iam.gserviceaccount.com`. In your
   sheet, click **Share**, paste the address, choose **Editor**, turn off **Notify people** and
   click **Share**. Leave general access on **Restricted**.
7. Copy `.streamlit/secrets.toml.example`, name the copy `secrets.toml`, and paste in the sheet's
   link and everything from the key file.

If we add a field to a table, the app adds the new heading to the sheet by itself.

Google accepts only 60 requests a minute from our app. So the app reads all the tabs with one
request, and remembers them for a minute or until it adds a row. If Google still asks it to wait,
because a whole class uses the app at once, it waits a few seconds and tries again.

**If step 5 says that key creation is disabled:** Google gives new accounts their own
"organization", which blocks keys by default. If the organization is your own (its name is
usually your username followed by `-org`), you can allow keys for this one project:

1. Open <https://console.cloud.google.com/iam-admin/iam> and choose the organization, not the
   project, in the list at the top. Click **Grant access**, enter your own Gmail address, choose
   the role **Organization Policy Administrator** and click **Save**.
2. Open <https://console.cloud.google.com/iam-admin/orgpolicies/list> and choose the `StartBy`
   project at the top. Search for `disableServiceAccountKeyCreation` and open the result.
3. Click **Manage policy**, choose **Override parent's policy**, click **Add a rule**, set
   Enforcement to **Off** and click **Set policy**. If the search shows two results, do this for
   both.
4. Wait up to 15 minutes and repeat step 5. After the file downloads, you can turn the block on
   again.

**Keep the key secret.** Anyone who has it can change the sheet. Don't send it in a chat or an
email, and never put it on GitHub. Git already ignores `secrets.toml` and every `.json` file
except the one of our Chrome extension. If the key leaks, delete it in the **Keys** tab and create
a new one.

To check the connection, run this. It should print the five task types:

    python -c "import model; print(model.load_task_types())"

## Connect the AI

1. Open <https://aistudio.google.com/api-keys> with a personal Google account and click
   **Create API key**. Create a new project for it, for example `StartBy AI`.
2. Check that the project shows the free tier. **Tier 1** means that a billing account is
   connected to the project, and then Google can charge for it.
3. Add the key to `secrets.toml` and to the app's Secrets box, as in
   `.streamlit/secrets.toml.example`. Keep it secret, like the other key.

The free tier has a limit for each minute and each day, and sometimes Google is overloaded. Then the
app asks the next AI in the list `AI_MODELS` in `config.py`. The app's log says which AIs did not
answer, and why. To see it, open the app while you are signed in to Streamlit and click **Manage
app** in the bottom corner. If none of them answers, test mode shows the reason too. A file that is
broken or has a password gets its own message, because no AI can open it.

## Put the app online

One team member did this once, after connecting the sheet.

1. Open <https://share.streamlit.io>, sign in with GitHub and click **Create app**. When it asks
   if you already have an app, choose **Yup, I have an app**.
2. Choose this repository, the branch `main` and the file `app.py`.
3. Open **Advanced settings**, paste everything from your own `secrets.toml` into **Secrets** and
   click **Save**. Then start the deployment.

After that, every change we push to `main` reaches the live app by itself.

To restart the app, open it while you are signed in to Streamlit. Click **Manage app** in the
bottom corner, then the three dots, then **Reboot app**. Nothing is lost, because the entries are
stored in the Google Sheet and not in the app.

## Add the sign-in with Google

This part is optional. Without it, the app has no button for the sign-in, and everything else works.
It is free. Do it after the app is online, because Google only accepts the address of the live app.

1. Open <https://console.cloud.google.com/apis/library/calendar-json.googleapis.com>, check that
   `StartBy` is selected at the top, and click **Enable**.
2. Open <https://console.cloud.google.com/auth/overview> and click **Get started**. Name the app
   `StartBy`, choose **External**, and enter your email address where Google asks for one.
3. Open **Branding**. The home page is the address of our app. The privacy policy and the terms of
   service are both on its page `/privacy`. Under **Authorized domains**, add
   `startby-app.streamlit.app`.
4. Open **Data access**, click **Add or remove scopes**, and add the three addresses in
   `GOOGLE_SCOPES` in `config.py`.
5. Open **Audience** and click **Publish app**. Before that, only test users can sign in, and only
   for seven days.
6. Open **Clients**, click **Create client** and choose **Web application**. Add
   `https://startby-app.streamlit.app` under **Authorized JavaScript origins** and also under
   **Authorized redirect URIs**, without a `/` at the end.
7. Add the client ID and the client secret to the end of the app's Secrets box, as in
   `.streamlit/secrets.toml.example`. Keep the secret to yourself, like the keys.

Google may say that the app needs a verification. That is only for showing our name and logo in its
window. Without it, the window shows the address of the app, and the sign-in works.
