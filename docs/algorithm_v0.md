# Algorithm, version 0

Written on December 30, 2026, before any code existed.

The logic comes from a team member's answers to questions about worked examples.
Claude asked the questions and wrote the answers up as pseudocode at the team
member's request.

```
INPUT: task type
       the student's guess, in hours
       deadline
       free hours per day

STEP 1: correction number
    for every finished report of the same task type:
        ratio = real hours ÷ guessed hours
    correction number = average of the ratios
    (trust the reports fully, even if there is only one)

STEP 2: corrected hours
    corrected hours = student's guess × correction number

STEP 3: start date
    work days = corrected hours ÷ free hours per day, rounded up
    last work day = deadline - 1 day              (one spare day)
    start date = last work day - (work days - 1)
    (the last work day is itself a work day, so we subtract one less)

IF the start date has already passed:
    still recommend doing the work
    days left = days from today to the last work day, counting both
    hours per day needed = corrected hours ÷ days left
    IF hours per day needed is more than 6:
        alert the student, show the number,
        and ask how they want to proceed

OUTPUT: the start date, or the hours per day needed if it has passed
        encouragement to start even earlier than the start date,
        although the work may then be done long before the deadline
```

## Checked by hand

| Example | Result |
|---|---|
| Reports: 2 → 4 hours, 5 → 10 hours, 3 → 6 hours. New guess: 4 hours | correction number 2, corrected hours 8 |
| One report that took 3 times the guess. New guess: 4 hours | corrected hours 12 |
| 6 hours of work, 2 free hours a day, deadline January 14 | 3 work days, start on January 11 |
| 7 hours of work, 2 free hours a day, deadline January 14 | 4 work days, start on January 10 |
| 6 hours of work, deadline January 14, today is January 12 | 2 days left, 3 hours a day |
| 30 hours of work, deadline January 14, today is January 12 | 2 days left, 15 hours a day, so the app alerts |
