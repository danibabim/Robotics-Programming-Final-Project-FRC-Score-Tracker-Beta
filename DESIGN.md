# Design

## The problem

At a competition, someone has to keep track of what is happening in each match: how much FUEL each alliance scored, who climbed the tower, who is ahead, and whether an alliance will earn the bonus ranking points. In 2026's game, REBUILT, this is harder than in past years because only one alliance's HUB scores at a time during the four Shifts. A scout who doesn't track that can easily credit FUEL that really scored nothing.

Today a scout would do this on paper or in a spreadsheet, then someone retypes it at night. The tool replaces that with one page that scores correctly as you tap and keeps a ranked event log.

## Who it is for

| User | When | What they do with it |
|---|---|---|
| Scouts in the stands | During qualification matches | Tap in FUEL, tower levels and fouls live, then save the match |
| Strategy lead / drive coach | In the pit and queue between matches | Read the Matches and Rankings tabs to plan the next match and the alliance selection |
| Programmers and drivers | At practice and scrimmages | Replay a match and see how much FUEL the team needs for Energized, Supercharged and Traversal |

## Approaches considered

### 1. Static web page only (all JavaScript)

Score in the browser, save in `localStorage`, host free on GitHub Pages.

- **For:** nothing to run, works on any phone, easy to share a link.
- **Against:** the scoring rules would live in JavaScript, so testing them needs a second toolchain, and I'd have no easy way to check them against real match data. Each scout's data would be stuck inside their own browser, so combining several tablets into one event log is not possible without more infrastructure.

### 2. Python server plus a web page (chosen)

The server scores matches and stores the event. The page collects taps and shows the result.

- **For:** the rules exist in exactly one place (`scoring.py`) and are tested with pytest, including replays of real match results. Several tablets can talk to one laptop and share one event log. CSV export and the JSON API come cheaply.
- **Against:** someone must run the server on a laptop, and it can't be hosted free on GitHub Pages.

I picked this because correctness matters more than convenience for a scoring tool. A wrong score that looks right is worse than no tool.

### 3. Pull official results from The Blue Alliance or FIRST's API

Instead of entering data by hand, download results after each match.

- **For:** no manual entry, and the numbers are official.
- **Against:** it needs an API key (a secret to protect), and it needs internet, which is often poor at venues. Results arrive after the match, with no per-shift FUEL breakdown. It also can't be used at practice or scrimmage, where there is no official data.

I rejected it for those reasons, but it would be a good second feature: import the official schedule so team numbers fill in automatically.

### Smaller choices

| Decision | Chosen | Alternative | Why |
|---|---|---|---|
| Web server | Python standard library `http.server` | Flask or FastAPI | Zero dependencies to install or break at an event. Cost: more code for routing and less polish. Fine for one scorekeeper and a few tablets. |
| Storage | One JSON file per event | SQLite | A person can open, back up and copy a JSON file. Cost: each save rewrites the file, which is fine for roughly 100 matches but would not scale to thousands. |
| Front end | Plain HTML, CSS, JavaScript | React or another framework | Nothing to build or install, and the whole page is easy to read. Cost: DOM updates are written by hand. |
| Fuel storage | Count per match segment | One total per alliance | HUB activation depends on the segment, so a single total can't be scored correctly. |

## Architecture

```
 browser (static/)  --JSON-->  server.py  -->  scoring.py  <--  rules.py
   taps + display                  |
                                   +--> storage.py (one JSON file)
                                   +--> standings.py
```

The page never calculates a score. Every tap sends the match state to `POST /api/score` and draws what comes back. That costs a tiny request on localhost and guarantees the page and the tests agree.

`rules.py` holds every point value, the timeline and the threshold presets as data. The Rules tab reads them from `GET /api/rules`. For next season's game, this file is where the changes start.

## Data model

One alliance in one match (`AllianceInput`):

| Field | Meaning |
|---|---|
| `teams` | Up to three team numbers |
| `fuel` | FUEL counted per segment: `auto`, `transition`, `shift1` to `shift4`, `endgame` |
| `auto_tower` | Robots at Level 1 in Auto (0 to 2) |
| `endgame_tower` | Level (0 to 3) each of the three robots reached |
| `minor_fouls`, `major_fouls` | Fouls this alliance **committed** (the points go to the other side) |

`score_match` returns a plain dictionary with each alliance's breakdown, the winner, the HUB schedule and the ranking points. Saved matches keep both the inputs and this result, so rankings never need to re-score.

## Rule decisions

| Decision | Reason |
|---|---|
| The alliance that scored more FUEL in Auto has its HUB inactive in Shifts 1 and 3 | Checked against three real 2026 match results; in all three the Auto winner scored 0 in Shift 1 |
| An Auto FUEL tie asks the scorekeeper | The field system picks on a tie, so the app can't know |
| FUEL in an inactive HUB is kept but scores 0 | It shows "wasted" FUEL, which is useful strategy information |
| Traversal counts auto and teleop tower points | Matches the progress numbers on FIRST's results pages |
| Bonus thresholds are editable | They differ by event type, and some event pages showed numbers different from the district default |
| California defaults to district thresholds | California moved to the district model in 2026 |

## Storage

`storage.py` keeps an event in one JSON file. A save writes a temporary file and swaps it in with `os.replace`, so a crash can't leave half a file. A lock keeps two tablets from overwriting each other. If the file can't be read, it is renamed aside instead of overwritten.

## Security

- Binds to `127.0.0.1` by default. `--host 0.0.0.0` is opt-in and prints a warning, because there is no password.
- All input is validated (types, ranges, unknown segments, duplicate teams) before it reaches the scoring code. Bad input gets a `400` with a plain message.
- Request bodies are capped at 256 KB.
- Static files are only served from `static/`; path traversal attempts get a `404` (tested).
- The page builds elements with `textContent`, never `innerHTML`, so an event name containing HTML is just text.
- No API keys or secrets exist anywhere in the repo.

## Known limitations

- It is a manual scorekeeper. It does not read the field system.
- Scores are per alliance, not per robot, so it can't build a per-team scouting profile (for example "Team X scores about 30 FUEL a match").
- The ranking tiebreaker is simplified: average ranking points, then average match score. FIRST's official sort order has more steps.
- It does not model the short grace period for FUEL in flight at a shift change.
- The JSON file is rewritten on every save, so very large events would be slow.
- The front end has no automated tests (see TESTING.md).
- The server has no login. Only run it on a network you trust.

## What I would do next

1. Per-robot scouting entries, so Rankings can become a pick list.
2. Import the official match schedule so team numbers fill in.
3. Automated browser tests for the page.
4. Update `rules.py` and the HUB logic for the 2027 game.
