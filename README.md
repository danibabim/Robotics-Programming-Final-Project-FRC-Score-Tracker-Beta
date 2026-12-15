# FRC Score Tracker

A live match scorer, event log and rankings table for **REBUILT**, the 2026 FIRST Robotics Competition game. Built for high school teams at California events: tap in FUEL and tower climbs during a match, watch both alliance scores and ranking points update instantly, save the match, and see the standings.

![Live match screen](docs/live-match.png)

## Who uses it, and when

| User | When | Why |
|---|---|---|
| Scouts in the stands | Qualification matches | Tap in FUEL, tower levels and fouls live and get a correct score, including which HUB was inactive |
| Strategy lead and drive coach | Pit and queue, between matches | Check the Matches and Rankings tabs to plan the next match and alliance selection |
| Programmers and drivers | Practice and scrimmages | See how much FUEL the team needs for the Energized, Supercharged and Traversal bonuses |

## Demo video

[Watch the 4 minute demo video](https://github.com/danibabim/Robotics-Programming-Final-Project-FRC-Score-Tracker-Beta/blob/main/demo/FRC-Score-Tracker-Demo.mp4). It shows live scoring, the rankings, the tests, and a bug that broke and how it was fixed.

## Features

- **Live scorer.** Big tap targets for FUEL (+1, +5, +10), tower levels for each robot, and fouls. Works on a phone or tablet.
- **Match clock with the real REBUILT timeline.** 20 s Auto, 10 s Transition, four 25 s Shifts, 30 s End Game.
- **HUB activation handled for you.** Only one alliance's HUB scores at a time during Shifts 1-4. FUEL put in an inactive HUB is shown struck through and scores 0.
- **Ranking points.** Win/tie RP plus the Energized, Supercharged and Traversal bonuses, with progress bars.
- **Event log and rankings.** Save matches, delete mistakes, export CSV, and get a ranked team table.
- **District thresholds built in.** California moved to the district model in 2026, so the default thresholds are the district/regional values. District Championship and FIRST Championship presets are included, and you can type your own.
- **No dependencies.** The server uses only the Python standard library.

| Rankings | Phone |
|---|---|
| ![Rankings](docs/rankings.png) | ![Phone layout](docs/mobile.png) |

## Quick start

You need [uv](https://docs.astral.sh/uv/) (or just Python 3.11+).

```bash
git clone <your-repo-url>
cd FRC-Score-Tracker
uv run python -m frc_tracker --demo
```

Then open <http://localhost:8000>. The `--demo` flag fills an empty event with fictional matches so you can look around; leave it off for a real event.

Without uv: `PYTHONPATH=src python -m frc_tracker --demo`.

### Tracking a match in five steps

1. On **Setup & rules**, type the event name and check the thresholds.
2. On **Live match**, type the six team numbers. Teams already in the event are suggested as you type.
3. Press **Start** (or tap Space). The clock moves through Auto and the shifts, and FUEL taps go into whichever segment is highlighted. Tap a segment to go back and fix it.
4. Tap **+1 / +5 / +10** for FUEL. Set the tower levels and fouls. Tapped wrong? **Undo** steps back.
5. Press **Save match**. It appears under **Matches**, and **Rankings** updates.

### Using it at an event

```bash
uv run python -m frc_tracker --host 0.0.0.0 --port 8000 --data data/my-event.json
```

Tablets on the same Wi-Fi can then open `http://<your-laptop-ip>:8000`. There is no password, so only do this on a network you trust. Each event is one JSON file, so keep a separate `--data` file per event.

| Option | Default | What it does |
|---|---|---|
| `--host` | `127.0.0.1` | Address to listen on |
| `--port` | `8000` | Port to listen on |
| `--data` | `data/event.json` | Where the event is saved |
| `--demo` | off | Fill an empty event with fictional demo matches |

## How scoring works

| Action | Points |
|---|---|
| FUEL in an **active** HUB (Auto or Teleop) | 1 |
| FUEL in an inactive HUB | 0 |
| Auto tower, Level 1 (max 2 robots) | 15 each |
| Teleop tower, Level 1 / 2 / 3 | 10 / 20 / 30 per robot |
| Minor / Major foul (to the opponent) | 5 / 15 |
| Win / Tie | 3 / 1 RP |
| Energized, Supercharged, Traversal | 1 RP each |

Bonus thresholds at district and regional events: 100 FUEL, 360 FUEL, 50 tower points. The scoring engine is checked against three real 2026 qualification matches from FIRST's public results pages (see `tests/test_scoring.py`), and it reproduces their final scores exactly.

## Project layout

```
src/frc_tracker/
  rules.py       REBUILT point values and thresholds, as data (edit this for a new game)
  scoring.py     Scores one match: HUB activation, fuel, tower, fouls, ranking points
  models.py      Validates what the web page sends
  standings.py   Turns saved matches into a rankings table
  storage.py     Saves an event to one JSON file, safely
  server.py      Standard-library web server and JSON API
  demo.py        Fictional demo data
  cli.py         Command line options
  static/        The web page (index.html, style.css, app.js)
tests/           pytest suite
DESIGN.md        The problem, approaches considered, why this one, limitations
TESTING.md       How to verify it works, edge cases, bugs found and fixed
CONTRIBUTING.md  Who built what
AI_LOG.md        How AI was used on this project
```

## API

The page talks to these endpoints, and you can too.

| Method and path | Does |
|---|---|
| `GET /api/rules` | Point values, timeline, thresholds, sources |
| `POST /api/score` | Score a match without saving it |
| `POST /api/matches` | Score and save a match |
| `GET /api/event` | Event settings, saved matches, standings |
| `POST /api/event` | Change the event name or thresholds |
| `DELETE /api/matches/<id>` | Delete one match |
| `GET /api/export.csv` | Download all matches as CSV |

## Tests

```bash
uv run python -m pytest
```

See [TESTING.md](TESTING.md) for what is covered, a manual end-to-end check, and the bugs found along the way.

## Known limits

- It is a manual scorekeeper. It does not read the field system, so a human taps in the counts.
- The tiebreaker is simplified: average ranking points, then average match score. FIRST's official sort order has more steps.
- It does not model the short grace period for FUEL that is in flight when a shift changes.
- Thresholds can change during the season. If your event's numbers differ, choose **Custom** in Setup.

## Sources

- [REBUILT cheat sheet (FIRST)](https://www.firstinspires.org/hubfs/web/volunteer/frc/2026-rebuilt-cheat-sheet.pdf)
- [REBUILT Game Manual team updates](https://firstfrc.blob.core.windows.net/frc2026/Manual/TeamUpdates/REBUILT_TeamUpdate-Combined.pdf)
- [REBUILT game overview (FIRST)](https://www.firstinspires.org/hubfs/web/volunteer/frc/2026-rebuilt-game-overview.pdf)
- [California districts in 2026 (FIRST)](https://www.firstinspires.org/community-blog/california-districts-in-2026)

REBUILT is a trademark of FIRST. This project is an independent student tool and is not affiliated with or endorsed by FIRST.
