# Contributing

## Who built what

| Person | Component | Main PRs / commits | Hardest problem they solved |
|---|---|---|---|
| _Your name_ | _e.g. Scoring engine and tests_ | _Link the PR or commit_ | _Write this in your own words_ |

Add one row per team member. If you worked alone, keep a single row and list every component you own (scoring engine, server, web page, tests, docs).

> Fill in the table before you tag v1.0. It should match the git history. Where the history and this table disagree, the history counts.

## Working on the project

- **Run it:** `uv run frc-tracker --demo`, then open http://localhost:8000
- **Test it:** `uv run pytest` must pass before you open a PR
- **Branches:** one branch per feature, named like `feature/short-name`
- **PRs:** describe what changed and why, link the issue with `Closes #<number>`, and reply to every review comment
- **Game rules:** point values live only in `src/frc_tracker/rules.py`. Change the rule there, add or update a test in `tests/test_scoring.py`, and cite the Game Manual section in the PR.
- **Main stays runnable:** don't merge a PR with failing tests.
