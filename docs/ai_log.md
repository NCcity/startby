# AI log

| Date | Tool | What we asked | What was produced |
|---|---|---|---|
| 2026-12-30 | Claude Code (Claude Opus 5.6) | Build the StartBy app by following the assignment brief, the idea document and the build prompt | Phase 0 started: the three documents were read. `docs/algorithm_v0.md` was missing, so work stopped and the team was asked to write it. No code was written. Claude also raised two questions about the rules in section 4 of the build prompt. |
| 2026-12-30 | Claude Code (Claude Opus 5.6) | Help with writing the algorithm, then "do it for me" | Claude asked questions with worked examples and a team member answered them. Claude corrected two start dates that were one day too early. At the team member's request, Claude then wrote the answers up as pseudocode in `docs/algorithm_v0.md`, and compared it with the build prompt in `docs/algorithm_comparison.md`. No code was written. |
| 2026-12-30 | Claude Code (Claude Opus 5.6) | Build Phase 1 only: settings, controller and tests | `config.py`, `controller.py`, `tests/test_controller.py`, `requirements.txt`, `pytest.ini` and `.gitignore`. All 37 tests pass, including the nine hand-checked cases from the build prompt. Claude also put 16 deliberate mistakes into a copy of the controller, one at a time, and the tests caught each one. |
