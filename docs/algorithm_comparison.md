# Phase 0: our algorithm compared with the build prompt

Compares `algorithm_v0.md` with section 4 of the build prompt.

## The same in both

- Each report gives a ratio: real hours ÷ guessed hours, using reports of the same task type.
- Corrected hours = the student's guess × the correction number.
- Work days are rounded up, one spare day is kept, and the last work day counts as a work day.
- When the start date has passed, the app shows the hours per day needed from now on.

## Different

| Topic | Our version 0 | Build prompt | Why it matters |
|---|---|---|---|
| Few reports | Plain average, trusted fully | Adds 5 imaginary reports that say "the guess was right" | One report of 3 times the guess turns 4 hours into 12 in ours, and into about 5.3 in the prompt's. With 30 such reports it is 12 and about 10.9. |
| No reports yet | Not covered: there is nothing to average | Uses the student's own guess | Every task type starts with no reports, so the app needs a rule here. |
| Deadline is today | Not covered: the last work day was yesterday, so days left is 0 | Days left is never less than 1 | Avoids dividing by zero. |
| Alert limit | More than 6 hours a day | More than 12 hours a day | Ours warns sooner. |
| What the alert says | Asks how the student wants to proceed | Says it does not fit, and suggests reducing the scope or asking for more time | These fit together: the suggestions can be the choices. |
| Early start | Encourages starting before the start date | Shows only the latest start date | Ours adds a feature the prompt does not have. |
| Evidence | Not covered | Shows the number of reports and Low, Medium or High | Tells the student how much to trust the result. |
| Notebook results | Not covered | Uses `factors.csv` when it exists | Brings the data analysis back into the app. |

## Risks in the prompt's version

1. **Extreme reports.** A guess of 0.5 hours with 200 real hours passes validation. As the only report of its type, it makes the correction number 67.5.
2. **A jump when `factors.csv` is added.** Three reports averaging 2.0 give 1.375 without the file and 2.0 with it, because the notebook's average is not pulled towards 1.
3. **A small task due today** counts as a late start, even when it fits in the student's free hours. The wording on the screen should stay calm.
4. **Every day is treated as free**, including weekends and exam days.
5. **Guesses remembered afterwards** (past tasks) may be less accurate than guesses made before starting.

## Suggested for version 1

Version 1 follows the build prompt. These ideas from our version 0 can become some of the
team's own changes afterwards: the alert at 6 hours a day, the encouragement to start early,
and limiting the effect of extreme reports.
