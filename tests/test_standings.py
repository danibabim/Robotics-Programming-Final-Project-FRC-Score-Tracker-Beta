from frc_tracker import rules
from frc_tracker.scoring import AllianceInput, score_match
from frc_tracker.standings import compute_standings

DISTRICT = rules.PRESETS["district"].thresholds


def make_match(red_teams, blue_teams, red_auto_fuel, blue_auto_fuel):
    red = AllianceInput(teams=tuple(red_teams), fuel={"auto": red_auto_fuel})
    blue = AllianceInput(teams=tuple(blue_teams), fuel={"auto": blue_auto_fuel})
    return {
        "number": 1,
        "red": red.to_dict(),
        "blue": blue.to_dict(),
        "result": score_match(red, blue, DISTRICT),
    }


def test_empty_event_has_no_standings():
    assert compute_standings([]) == []


def test_winner_gets_three_rp_and_loser_none():
    rows = {r["team"]: r for r in compute_standings([make_match([1, 2, 3], [4, 5, 6], 30, 10)])}
    assert rows[1]["ranking_points"] == 3 and rows[1]["wins"] == 1
    assert rows[4]["ranking_points"] == 0 and rows[4]["losses"] == 1
    assert rows[1]["avg_score"] == 30.0 and rows[4]["avg_score"] == 10.0


def test_sorted_by_average_rp_then_average_score():
    matches = [
        make_match([1, 2, 3], [4, 5, 6], 30, 10),  # 1-3 win
        make_match([1, 4, 7], [2, 5, 8], 20, 20),  # tie: 1 RP each
    ]
    rows = compute_standings(matches)
    # Team 3 only played the win: 3.0 RP per match beats everyone else.
    assert rows[0]["team"] == 3 and rows[0]["avg_rp"] == 3.0
    # Teams 1 and 2 each have (3 + 1) / 2 = 2.0 RP and a 25-point average,
    # so they are level and share rank 2 (the next rank skips to 4).
    assert [r["team"] for r in rows][1:3] == [1, 2]
    assert rows[1]["avg_rp"] == rows[2]["avg_rp"] == 2.0
    assert rows[1]["rank"] == rows[2]["rank"] == 2
    assert rows[3]["rank"] == 4


def test_blank_team_slots_are_ignored():
    rows = compute_standings([make_match([], [], 5, 5)])
    assert rows == []
