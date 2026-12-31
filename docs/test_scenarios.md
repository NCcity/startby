# Test scenarios

Five scenarios in the form "the user does this, and should see that". Anybody can run them. They
need no account.

- The links below open the app in **test mode**, and a small label at the top says so. What you
  enter there is saved as a test, and it never changes the results of real users.
- If the app is asleep, click **Yes, get this app back up!** and wait a minute.
- The AI needs some time to read the assignment, and it gives slightly different minutes every
  time. So the scenarios don't name exact minutes.

**The assignment for the scenarios.** We invented it. Copy this text:

```
Problem set: demand and supply

At a campus kiosk, the demand for coffee is Q = 120 - 10P and the supply is Q = 20P. P is the price in shekels, and Q is the number of cups a day.

1. Find the price and the quantity in equilibrium.
2. The costs of the kiosk rise, and the supply becomes Q = 20P - 30. Find the new equilibrium, and draw both of them in one graph.
3. Explain in two or three sentences who pays most of the higher costs, the students or the kiosk.
```

## 1. A normal plan

The user:

1. opens <https://startby-app.streamlit.app/?test=1>
2. pastes the assignment into **Or paste its text here**
3. types `Microeconomics I:`, with the colon, into **Which course is the task for?** and chooses the
   only course that is left
4. chooses **Problem set** as the kind of task
5. chooses the day that is 10 days from today as the deadline
6. enters 3 as the free hours a day, and presses **Find my start date**

They should see:

- **Start by** and the day before the deadline. The work takes less than 3 hours, so one day is
  enough, and the app keeps one spare day.
- **Average student** and **Expected time**, both in hours
- the three questions with their minutes, under **Where the time goes**
- a plan code of five letters and digits, under **When you finish**. Scenario 2 needs it.

## 2. A report with a plan code

The user:

1. opens <https://startby-app.streamlit.app/report?test=1> in another browser or in a private window
2. enters the plan code from scenario 1, and presses **Show my tasks**
3. enters 2 as the hours that it really took, chooses **Yes** for on time, and presses **Save**
4. presses **Report another task**
5. plans the same assignment again, as in scenario 1

They should see:

- after step 2, the problem set in microeconomics with its deadline
- after step 3, **Saved, thank you**, with the estimate next to the 2 hours
- after step 4, that the task is not in the list any more
- after step 5, that the answer is based on one report more than before

## 3. A task that was finished without a plan

The user:

1. opens <https://startby-app.streamlit.app/report?finished=1&test=1>, our link for classmates in
   test mode
2. pastes the assignment, and chooses the course and the kind of task as in scenario 1
3. enters 1 as the hours that they had expected, and 2 as the hours that it really took
4. chooses **No** for on time, and presses **Save**

They should see **Saved, thank you** with three numbers: 1 hour under **You expected**, the estimate
under **Average student**, and 2 hours under **Really took**.

## 4. A late start

The user does the same as in scenario 1, but chooses today as the deadline.

They should see **Start today**, how many hours they need today, and that the latest day to start was
yesterday.

## 5. Wrong input

The user:

1. opens <https://startby-app.streamlit.app/?test=1> and presses **Find my start date** without
   filling in anything
2. enters 15 as the free hours a day, and presses the button again

They should see:

- after step 1, five messages: "Take a picture of the assignment, upload it, or paste its text.",
  "Choose a course from the list.", "Choose a task type from the list.", "Choose a deadline." and
  "Enter a number of hours from 0.5 to 12."
- after step 2, that the last message is still there, because nobody works 15 hours a day on one task
- no plan code, because the app saved nothing

## Our results

We fill in this table when we run the scenarios.

| Scenario | Date | Passed? | What we fixed |
|---|---|---|---|
| 1. A normal plan | | | |
| 2. A report with a plan code | | | |
| 3. A task that was finished without a plan | | | |
| 4. A late start | | | |
| 5. Wrong input | | | |
