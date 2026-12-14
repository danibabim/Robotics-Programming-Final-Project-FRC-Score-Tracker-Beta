import pytest

from frc_tracker import rules
from frc_tracker.scoring import (
    AllianceInput,
    ValidationError,
    first_inactive_side,
    hub_active,
    score_match,
)

DISTRICT = rules.PRESETS["district"].thresholds


def fuel(auto=0, transition=0, shift1=0, shift2=0, shift3=0, shift4=0, endgame=0):
    return dict(auto=auto, transition=transition, shift1=shift1, shift2=shift2,
                shift3=shift3, shift4=shift4, endgame=endgame)


# --- The three tests below replay real 2026 qualification matches. -------------
# The inputs are the counts printed on FIRST's public results pages
# (frc-events.firstinspires.org). If our rules were wrong, the final scores wouldn't match.

def test_real_match_ohnew_qual_26():
    red = AllianceInput(fuel=fuel(31, 1, 0, 36, 0, 31, 50))
    blue = AllianceInput(
        fuel=fuel(25, 0, 13, 0, 15, 0, 34), auto_tower=1, endgame_tower=(2, 0, 0)
    )
    result = score_match(red, blue, DISTRICT)
    assert result["red"]["total"] == 149
    assert result["blue"]["total"] == 122
    assert result["winner"] == "red"
    assert result["first_inactive"] == "red"  # red scored more FUEL in auto
    assert result["red"]["rp"] == {
        "match": 3, "energized": True, "supercharged": False,
        "traversal": False, "bonus": 1, "total": 4,
    }
    assert result["blue"]["rp"]["total"] == 0
    assert result["blue"]["progress"]["traversal"] == 35  # 15 auto + 20 level 2


def test_real_match_mawor1_qual_26_with_fouls():
    red = AllianceInput(
        fuel=fuel(33, 7, 7, 0, 36, 0, 49), endgame_tower=(2, 2, 0), major_fouls=2
    )
    blue = AllianceInput(fuel=fuel(42, 12, 0, 42, 0, 22, 14))
    result = score_match(red, blue, DISTRICT)
    assert result["red"]["total"] == 172
    assert result["blue"]["foul_points"] == 30   # red's two majors
    assert result["blue"]["total"] == 162
    assert result["winner"] == "red"


def test_real_match_azgle_qual_24_major_foul_and_level_one():
    red = AllianceInput(fuel=fuel(8, 10, 13, 0, 9, 0, 10), major_fouls=1)
    blue = AllianceInput(fuel=fuel(19, 19, 0, 66, 0, 45, 54), endgame_tower=(1, 0, 0))
    result = score_match(red, blue, DISTRICT)
    assert result["red"]["total"] == 50
    assert result["blue"]["total"] == 228
    assert result["blue"]["foul_points"] == 15


# --- HUB activation --------------------------------------------------------

def test_auto_winner_is_inactive_in_shifts_one_and_three():
    assert first_inactive_side(30, 20) == ("red", False)
    assert first_inactive_side(20, 30) == ("blue", False)
    assert [hub_active(s, "red", "red") for s in rules.ALLIANCE_SHIFTS] == [False, True, False, True]
    assert [hub_active(s, "blue", "red") for s in rules.ALLIANCE_SHIFTS] == [True, False, True, False]


def test_both_hubs_active_outside_the_shifts():
    for segment in ("auto", "transition", "endgame"):
        assert hub_active(segment, "red", "red") and hub_active(segment, "blue", "red")


def test_auto_tie_uses_scorekeeper_pick():
    assert first_inactive_side(10, 10, "blue") == ("blue", True)
    assert first_inactive_side(10, 10) == ("red", True)  # default when nobody picked
    result = score_match(
        AllianceInput(fuel=fuel(10, shift1=5)), AllianceInput(fuel=fuel(10, shift1=5)),
        DISTRICT, tie_pick="blue",
    )
    assert result["auto_tie"] is True
    assert result["blue"]["fuel"]["shift1"]["counted"] == 0
    assert result["red"]["fuel"]["shift1"]["counted"] == 5


def test_fuel_in_inactive_hub_is_worth_nothing_and_tracked_as_wasted():
    red = AllianceInput(fuel=fuel(auto=20, shift1=12))   # red won auto, so inactive in shift 1
    blue = AllianceInput(fuel=fuel(auto=5))
    result = score_match(red, blue, DISTRICT)
    assert result["red"]["fuel"]["shift1"] == {"entered": 12, "active": False, "counted": 0}
    assert result["red"]["fuel_wasted"] == 12
    assert result["red"]["total"] == 20


# --- Points ----------------------------------------------------------------

def test_tower_and_foul_values():
    side = AllianceInput(auto_tower=2, endgame_tower=(1, 2, 3), minor_fouls=2, major_fouls=1)
    result = score_match(side, AllianceInput(), DISTRICT)
    assert result["red"]["auto_tower_points"] == 30
    assert result["red"]["endgame_tower_points"] == 60
    assert result["red"]["auto_points"] == 30
    assert result["red"]["teleop_points"] == 60
    # red's fouls are blue's points: 2 minors (10) + 1 major (15)
    assert result["blue"]["foul_points"] == 25
    assert result["blue"]["total"] == 25


# --- Ranking points --------------------------------------------------------

def test_tie_gives_one_rp_each():
    result = score_match(AllianceInput(auto_tower=1), AllianceInput(auto_tower=1), DISTRICT)
    assert result["winner"] == "tie"
    assert result["red"]["rp"]["match"] == result["blue"]["rp"]["match"] == 1


def test_bonus_rp_thresholds_are_inclusive():
    exactly = AllianceInput(fuel=fuel(auto=100), endgame_tower=(2, 2, 1))  # 100 fuel, 50 tower
    result = score_match(exactly, AllianceInput(), DISTRICT)
    rp = result["red"]["rp"]
    assert (rp["energized"], rp["supercharged"], rp["traversal"]) == (True, False, True)
    assert rp["total"] == 3 + 2

    just_under = AllianceInput(fuel=fuel(auto=99), endgame_tower=(2, 2, 0))
    rp = score_match(just_under, AllianceInput(), DISTRICT)["red"]["rp"]
    assert (rp["energized"], rp["traversal"]) == (False, False)


def test_custom_thresholds_change_bonus_rp():
    low = rules.Thresholds(energized=10, supercharged=20, traversal=10)
    rp = score_match(AllianceInput(fuel=fuel(auto=25)), AllianceInput(), low)["red"]["rp"]
    assert rp["energized"] and rp["supercharged"] and not rp["traversal"]


def test_max_ranking_points_is_six():
    great = AllianceInput(fuel=fuel(auto=400), endgame_tower=(3, 3, 3))
    assert score_match(great, AllianceInput(), DISTRICT)["red"]["rp"]["total"] == 6


# --- Validation ------------------------------------------------------------

@pytest.mark.parametrize("bad", [
    {"fuel": {"auto": -1}},
    {"fuel": {"auto": 1.5}},
    {"fuel": {"auto": True}},
    {"fuel": {"overtime": 3}},
    {"auto_tower": 3},
    {"endgame_tower": [0, 4, 0]},
    {"endgame_tower": [1, 1, 1, 1]},
    {"minor_fouls": -2},
    {"teams": [254, 254]},
    {"teams": [0]},
    {"teams": [1, 2, 3, 4]},
])
def test_bad_input_is_rejected(bad):
    with pytest.raises(ValidationError):
        AllianceInput.from_dict(bad)


def test_missing_fields_default_to_zero():
    parsed = AllianceInput.from_dict({})
    assert parsed.endgame_tower == (0, 0, 0)
    assert score_match(parsed, parsed, DISTRICT)["red"]["total"] == 0


def test_short_endgame_list_is_padded():
    assert AllianceInput.from_dict({"endgame_tower": [3]}).endgame_tower == (3, 0, 0)
