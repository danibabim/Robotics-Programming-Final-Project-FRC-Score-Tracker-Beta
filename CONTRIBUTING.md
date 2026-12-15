# Contributing

## Who built what

| Person | Component | Main PRs / commits | Hardest problem they solved |
|---|---|---|---|
| Daniyel | Scoring engine, server, web page, tests and docs | PR #2 (code), PR #3 (docs) | The hardest part was getting uv and git working on my school-issued PC. uv wasn't recognized until I fixed my PATH, and the `frc-tracker` command was blocked by Windows, so I switched to `python -m frc_tracker`. I also had to install git and set my name and email before I could commit and push. |

Add one row per team member. If you worked alone, keep a single row and list every component you own (scoring engine, server, web page, tests, docs).

> Fill in the table before you tag v1.0. It should match the git history. Where the history and this table disagree, the history counts.

## Working on the project

- **Run it:** `uv run python -m frc_tracker --demo`, then open http://localhost:8000
- **Test it:** `uv run python -m pytest` must pass before you open a PR
- **Branches:** one branch per feature, named like `feature/short-name`
- **PRs:** describe what changed and why, link the issue with `Closes #<number>`, and reply to every review comment
- **Game rules:** point values live only in `src/frc_tracker/rules.py`. Change the rule there, add or update a test in `tests/test_scoring.py`, and cite the Game Manual section in the PR.
- **Main stays runnable:** don't merge a PR with failing tests.
