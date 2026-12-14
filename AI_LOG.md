# AI Log

One entry per meaningful use of AI. The tool was Claude (Anthropic) every time. Lines marked **Mine** are for the project owner to complete in their own words before submitting. The log is only useful if it says what *you* decided.

---

## 1. Researching the 2026 rules

- **Date:** 2026-12-12
- **Asked for:** The scoring rules for REBUILT, the 2026 game, from official sources.
- **What it produced:** Point values (FUEL, auto and teleop tower, fouls), ranking point rules, the match timeline and the bonus thresholds, taken from FIRST's cheat sheet and Game Manual team updates.
- **Kept:** All the point values and the timeline.
- **Changed:** It noticed that California became a district state in 2026, so the default thresholds are the district ones. It also saw some event pages showing different bonus thresholds than the manual's table, so thresholds became editable instead of fixed.
- **Rejected:** Nothing.
- **Mine:** _How did you check these numbers yourself?_

## 2. Designing and writing the project

- **Date:** 2026-12-12
- **Asked for:** A points tracker web page for a California FRC competition, as a full GitHub repo matching the layout of a reference repo.
- **What it produced:** The Python scoring engine, the standard-library server, the web page, the tests, and the first versions of the docs.
- **Kept:** The overall structure. The page asks the Python server to do all scoring so the rules exist in one place.
- **Changed:** After looking at screenshots it fixed a bug where the "Auto FUEL is tied" prompt appeared on a blank match (see TESTING.md, bug 1).
- **Rejected:** Scoring in JavaScript in the browser, because there would be two copies of the rules to keep in sync (see DESIGN.md, approach 1).
- **Mine:** _Which parts have you read line by line? Which did you change?_

## 3. Testing against real matches

- **Date:** 2026-12-12
- **Asked for:** Tests proving the scoring is right.
- **What it produced:** 52 tests, including three that replay real 2026 qualification matches from FIRST's public results and check the exact final scores.
- **Kept:** All of them.
- **Corrected:** Its first version of a standings test had the wrong expected ranking (it forgot Team 3 only played the winning match). The code was right, the test was wrong, and it was fixed (TESTING.md, bug 2).
- **Mine:** _Can you explain why a test built from real match data is stronger than one built from numbers you made up?_

## 4. Undo button, team suggestions and a rubric check

- **Date:** 2026-12-13
- **Asked for:** Make tracking easier, then check the project against the class rubric.
- **What it produced:** An Undo button (remembers the last 60 changes), team-number suggestions, and the TESTING.md, CONTRIBUTING.md and expanded DESIGN.md. It also loosened the `uv_build` version range in `pyproject.toml` so newer versions of uv can build the project.
- **Kept:** All of it.
- **Rejected:** Nothing yet.
- **Mine:** _What did you change after reading the rubric?_

---

## Before I submit

- [ ] I ran `uv run pytest` and `uv run frc-tracker --demo` myself
- [ ] I read `scoring.py` and can explain how HUB activation works
- [ ] I can explain why the server does the scoring (DESIGN.md)
- [ ] I filled in every **Mine** line above, in my own words
- [ ] I changed or rejected at least one thing the AI gave me, and wrote down why
