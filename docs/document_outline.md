# Outline of the accompanying document

One PDF of at most 8 pages, without the screenshots in the appendix. The first page lists every
member's full name and email address. After that come exactly these nine sections, in this order.
[TEAM] marks what only the team can write.

1. **The problem.** Students get a deadline, but nobody tells them how long the work will take, so
   they guess and often start too late. A study from 1994 as evidence. What students do today. Half a
   page at most.
2. **Computational thinking.**
   - Decomposition: six sub-problems, each with the screen or the function that solves it.
   - Abstraction: a task is one row. Left out: who the student is, the assignment itself, and what is
     in their calendar.
   - Algorithm: the version from before the code ([algorithm_v0.md](algorithm_v0.md)), the final
     version in the order of `controller.py`, and what changed. [TEAM] Why the warning comes above 12
     hours a day and not above 6.
3. **MVC breakdown.**
   - Model: a drawing of `plans`, `reports`, `task_types`, `deleted` and `courses` with their fields,
     types and relations.
   - View: the screens Plan a task, Report time, Calendar and Insights, with screenshots.
   - Controller: what `validate_plan`, `validate_report`, `correction_factor`, `recommend` and
     `time_slots` check and calculate, and what happens without a click.
4. **Data and Python.** [TEAM] What the notebook does for each of our five questions, what we learned,
   and one chart with one or two sentences. How `data/factors.csv` brings the results back into
   `correction_factor`. If the correction does not help, we say so.
5. **Build process and our own changes.** The tools and why we chose them. The change log
   ([change_log.md](change_log.md)). [TEAM] At least five changes of our own. [TEAM] The walkthrough of
   `correction_factor` and `start_date` in our own words.
6. **Testing.** The five scenarios from [test_scenarios.md](test_scenarios.md). [TEAM] Whether each one
   passed, and what we fixed.
7. **Use of AI.** Claude Code for building and for the first drafts, Google Gemini inside the app.
   [TEAM] What we did without AI. The main prompts are in the appendix.
8. **Team contribution.** [TEAM] A short paragraph on each member, signed by all three.
9. **Links.** The app, with a note that one click wakes it if it is asleep, the notebook, the video and
   the pitch deck.

Appendix: the main prompts, the algorithm before building, and the screenshots.
