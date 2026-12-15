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
- **Mine:** I did not look up every point value in the Game Manual myself. I checked them by running the tests that replay real 2026 matches. The scores matched FIRST's official results, so I trust the rules in the code.

## 2. Designing and writing the project

- **Date:** 2026-12-12
- **Asked for:** A points tracker web page for a California FRC competition, as a full GitHub repo matching the layout of a reference repo.
- **What it produced:** The Python scoring engine, the standard-library server, the web page, the tests, and the first versions of the docs.
- **Kept:** The overall structure. The page asks the Python server to do all scoring so the rules exist in one place.
- **Changed:** After looking at screenshots it fixed a bug where the "Auto FUEL is tied" prompt appeared on a blank match (see TESTING.md, bug 1).
- **Rejected:** Scoring in JavaScript in the browser, because there would be two copies of the rules to keep in sync (see DESIGN.md, approach 1).
- **Mine:** I ran the app and the tests on my own computer and looked at how the page works. The one thing I changed was the run and test commands. My school PC blocked the `frc-tracker` command, so I use `python -m frc_tracker` and `python -m pytest` now.

## 3. Testing against real matches

- **Date:** 2026-12-12
- **Asked for:** Tests proving the scoring is right.
- **What it produced:** 52 tests, including three that replay real 2026 qualification matches from FIRST's public results and check the exact final scores.
- **Kept:** All of them.
- **Corrected:** Its first version of a standings test had the wrong expected ranking (it forgot Team 3 only played the winning match). The code was right, the test was wrong, and it was fixed (TESTING.md, bug 2).
- **Mine:** Real match scores come from the official results, so if my code gets the same score, the rules are probably right. If I make up the numbers, the test only proves the code matches what I expected, and I could be wrong about the rules.

## 4. Undo button, team suggestions and a rubric check

- **Date:** 2026-12-13
- **Asked for:** Make tracking easier, then check the project against the class rubric.
- **What it produced:** An Undo button (remembers the last 60 changes), team-number suggestions, and the TESTING.md, CONTRIBUTING.md and expanded DESIGN.md. It also loosened the `uv_build` version range in `pyproject.toml` so newer versions of uv can build the project.
- **Kept:** All of it.
- **Rejected:** Nothing yet.
- **Mine:** After the rubric check I added TESTING.md, CONTRIBUTING.md and a longer DESIGN.md. I also filled in my name, my PRs and my hardest problem in CONTRIBUTING.md, and changed the run commands so they work on my PC.

## Problems found while building, and how they were fixed

Each entry below is a real problem from this project: what went wrong, how it was found, and how it was fixed.

### 5. "Auto FUEL is tied" banner showed on a blank match

- **Date:** 2026-12-12
- **Problem:** The tie-break prompt appeared on a brand-new match where nothing had been entered (0 to 0 auto FUEL).
- **How it was found:** Looking at screenshots of the live-match page. A blank match should not ask about a tie.
- **Fix:** `renderResult` in `app.js` now shows the banner only when auto FUEL is greater than 0 and the alliances are tied. Logged as TESTING.md bug 1.

### 6. A standings test expected the wrong ranking

- **Date:** 2026-12-12
- **Problem:** `test_standings.py` failed. The test said Team 1 should rank first.
- **How it was found:** The failing test was worked through by hand. Team 3 had an average of 3.0 ranking points per match because it only played the winning match, so it correctly ranked above Team 1.
- **Fix:** The code was right and the test was wrong, so the test's expected order was corrected. Logged as TESTING.md bug 2.

### 7. Importing the package started a web server

- **Date:** 2026-12-12
- **Problem:** A command that only imported `frc_tracker.__main__` started the server and hung.
- **How it was found:** The command never returned, and the code showed that `__main__` ran the server at import time.
- **Fix:** `__init__.py` was reduced to a docstring and version. The start-up code moved into `cli.py` with a `main()` function, and the `frc-tracker` script entry point now points to `frc_tracker.cli:main`.

### 8. The `frc-tracker` command was blocked on a school PC

- **Date:** 2026-12-13
- **Problem:** `uv run frc-tracker --demo` failed with "Application Control policy has blocked this file (os error 4551)".
- **How it was found:** The error message pasted from PowerShell. Windows policy was blocking the small launcher program that uv generates for the script.
- **Fix:** Run the app through Python itself: `uv run python -m frc_tracker --demo` and `uv run python -m pytest`. README.md, TESTING.md and CONTRIBUTING.md now show that form.

### 9. Windows setup errors (uv, folder, git identity)

- **Date:** 2026-12-13
- **Problem:** `uv` was not recognized, `uv sync` said "No pyproject.toml found", and `git commit` said "Author identity unknown".
- **How it was found:** Each came from the error text in PowerShell. uv had been installed but its folder was not on PATH. The terminal was open in `C:\Users\danie` instead of the project folder. Git had no name or email set.
- **Fix:** Added `C:\Users\danie\.local\bin` to PATH for the session, opened PowerShell in the project folder, and ran `git config --global user.name` and `user.email`.

### 10. uv build version range and lock file

- **Date:** 2026-12-13
- **Problem:** `pyproject.toml` pinned `uv_build` to a range that did not include the newest uv, and `uv.lock` could not be created in the AI's offline workspace.
- **How it was found:** The installed uv was 0.13.15, which was newer than the original range allowed.
- **Fix:** Widened the range to `uv_build>=0.9,<0.14`, and the project owner ran `uv sync` on their own computer to create `uv.lock`.

---

## Before I submit

- [ ] I ran `uv run pytest` and `uv run frc-tracker --demo` myself
- [ ] I read `scoring.py` and can explain how HUB activation works
- [ ] I can explain why the server does the scoring (DESIGN.md)
- [ ] I filled in every **Mine** line above, in my own words
- [ ] I changed or rejected at least one thing the AI gave me, and wrote down why
