# Testing

## Run the automated tests

```bash
uv sync
uv run python -m pytest
```

Expected result: `52 passed`. Dependencies are pinned in `uv.lock`, so anyone running this gets the same versions. The tests use temporary folders and a random free port, so they never touch your event data.

| File | What it covers |
|---|---|
| `tests/test_scoring.py` | Point values, HUB activation, ranking points, bad input |
| `tests/test_standings.py` | Ranking order, shared ranks, empty events |
| `tests/test_storage.py` | Saving, reloading, deleting, settings, a corrupted file |
| `tests/test_server.py` | The real server over HTTP: every endpoint, errors, path traversal |

### Real match data

Three tests replay actual 2026 qualification matches. The inputs are the counts printed on FIRST's public results pages (frc-events.firstinspires.org), and the test asserts the exact final scores:

| Test | Real match | Checks |
|---|---|---|
| `test_real_match_ohnew_qual_26` | OHNEW qualification 26 | Red 149, Blue 122, ranking points, auto tower |
| `test_real_match_mawor1_qual_26_with_fouls` | MAWOR1 qualification 26 | Red 172, Blue 162, two major fouls |
| `test_real_match_azgle_qual_24_major_foul_and_level_one` | AZGLE qualification 24 | Red 50, Blue 228, a major foul, Level 1 climb |

If the HUB activation rule or a point value were wrong, these would fail.

## Manual end-to-end test

Use this to check the page, since the front end has no automated tests. It replays OHNEW qualification 26.

1. Start the app with an empty event: `uv run python -m frc_tracker --data data/test.json`
2. Open http://localhost:8000. Leave the clock stopped.
3. On the ribbon, tap a segment, then tap +10 / +5 / +1 on that alliance to enter these FUEL counts:

| Segment | Red | Blue |
|---|---|---|
| Auto | 31 | 25 |
| Transition | 1 | 0 |
| Shift 1 | 0 | 13 |
| Shift 2 | 36 | 0 |
| Shift 3 | 0 | 15 |
| Shift 4 | 31 | 0 |
| End Game | 50 | 34 |

4. Set Blue's auto tower to 1, and Blue Robot 1 to **L2** at the end.
5. **Expected:** Red **149** (4 RP), Blue **122** (0 RP), and Red wins.
6. Look at Red's Shift 1 and Shift 3 boxes: they should be striped, because Red scored more in Auto. If you had entered FUEL there, it would show as "FUEL in inactive HUB" and score 0.

## Edge cases and failures the code handles

| Situation | What happens | Where it's tested |
|---|---|---|
| Negative, decimal or text numbers | Rejected with a plain message (HTTP 400) | `test_bad_input_is_rejected`, `test_score_rejects_bad_numbers_with_a_message` |
| Unknown segment name, a 4th team, a 4th robot | Rejected | `test_bad_input_is_rejected` |
| Same team on both alliances | Rejected on save | `test_same_team_on_both_alliances_is_rejected` |
| Malformed JSON | HTTP 400 | `test_bad_json_is_a_400` |
| Tied Auto FUEL | Page asks which HUB goes inactive first | `test_auto_tie_uses_scorekeeper_pick` |
| Corrupted event file | Renamed aside, a fresh event starts, nothing is lost | `test_unreadable_file_is_set_aside_not_overwritten` |
| Crash while saving | Temp file plus `os.replace`, so the old file stays intact | `test_file_is_valid_json_after_write` |
| Attempt to read files outside `static/` | HTTP 404 | `test_cannot_read_files_outside_static` |
| Demo data loaded onto a real event | Refused (HTTP 409) | `test_event_settings_and_demo_data` |

## Competition failure scenarios

| Scenario | What happens |
|---|---|
| No venue wifi | Nothing needs the internet. The page, the scoring and the data are all on the laptop. Tablets connect over a phone hotspot or the laptop's own hotspot. |
| Tablet loses its connection | The header shows "Server offline", saves fail with a clear message, and the in-progress match is kept in the browser. Reconnect and press Save. |
| Browser refreshed mid-match | The draft (scores and clock position) is restored from the browser's storage. |
| Server crashes | Every saved match is already on disk. Restart with the same `--data` file. |
| Two scouts save at once | A lock serializes the writes. |

## Bugs found and fixed

1. **Tie banner on a fresh page.** The "Auto FUEL is tied" prompt appeared at 0 to 0 before anyone scored. Found by looking at a screenshot of the phone layout. Cause: the server correctly reports a tie when both Auto counts are equal, including zero. Fix: the page only shows the prompt once some Auto FUEL has been entered (`renderResult` in `app.js`).
2. **Wrong expectation in a standings test.** `test_sorted_by_average_rp_then_average_score` failed on the first run. I had expected Team 1 on top, but Team 3 played only the winning match, so its average (3.0) beats Team 1's (2.0). The code was right and my test was wrong. Fix: corrected the test and wrote the arithmetic in comments.

## Not tested

- The JavaScript page has only the manual test above and a browser check that it loads without errors.
- Load: the server has not been tested with many tablets at once.
