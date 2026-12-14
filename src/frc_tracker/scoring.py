"""Score one REBUILT match. Pure functions: no files, no network, easy to test.

Input is what a scorekeeper sees on the field (FUEL counted per match segment,
robots on the tower, fouls). Output is the full breakdown a scoreboard shows,
plus ranking points.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from . import rules

SIDES = ("red", "blue")
MAX_FUEL_PER_SEGMENT = 999
MAX_FOULS = 99
MAX_TEAM_NUMBER = 99999


class ValidationError(ValueError):
    """Raised when match data is the wrong shape or out of range."""


def other(side: str) -> str:
    return "blue" if side == "red" else "red"


def _whole(value: Any, name: str, lo: int = 0, hi: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{name} must be a whole number")
    if value < lo or (hi is not None and value > hi):
        bounds = f"between {lo} and {hi}" if hi is not None else f"{lo} or more"
        raise ValidationError(f"{name} must be {bounds}")
    return value


@dataclass(frozen=True)
class AllianceInput:
    """Everything recorded for one alliance in one match."""

    teams: tuple[int, ...] = ()
    fuel: dict[str, int] = field(default_factory=dict)  # segment key -> FUEL shot into the HUB
    auto_tower: int = 0                                  # robots at Level 1 in auto (0-2)
    endgame_tower: tuple[int, int, int] = (0, 0, 0)      # level (0-3) of each robot at the end
    minor_fouls: int = 0                                 # fouls COMMITTED by this alliance
    major_fouls: int = 0

    @classmethod
    def from_dict(cls, data: Any, label: str = "alliance") -> "AllianceInput":
        if not isinstance(data, dict):
            raise ValidationError(f"{label} must be an object")

        teams_raw = data.get("teams", [])
        if not isinstance(teams_raw, list) or len(teams_raw) > rules.ROBOTS_PER_ALLIANCE:
            raise ValidationError(
                f"{label} teams must be a list of at most {rules.ROBOTS_PER_ALLIANCE} numbers"
            )
        teams = tuple(_whole(t, f"{label} team number", 1, MAX_TEAM_NUMBER) for t in teams_raw)
        if len(set(teams)) != len(teams):
            raise ValidationError(f"{label} lists the same team twice")

        fuel_raw = data.get("fuel", {})
        if not isinstance(fuel_raw, dict):
            raise ValidationError(f"{label} fuel must be an object")
        fuel: dict[str, int] = {}
        for key, count in fuel_raw.items():
            if key not in rules.SEGMENT_KEYS:
                raise ValidationError(f"unknown match segment {key!r}")
            fuel[key] = _whole(count, f"{label} fuel in {key}", 0, MAX_FUEL_PER_SEGMENT)

        levels_raw = data.get("endgame_tower", [0, 0, 0])
        if not isinstance(levels_raw, list) or len(levels_raw) > rules.ROBOTS_PER_ALLIANCE:
            raise ValidationError(f"{label} endgame_tower must be a list of at most 3 levels")
        levels = [_whole(v, f"{label} tower level", 0, 3) for v in levels_raw]
        levels += [0] * (rules.ROBOTS_PER_ALLIANCE - len(levels))

        return cls(
            teams=teams,
            fuel=fuel,
            auto_tower=_whole(
                data.get("auto_tower", 0), f"{label} auto tower robots",
                0, rules.AUTO_TOWER_MAX_ROBOTS,
            ),
            endgame_tower=tuple(levels),  # type: ignore[arg-type]
            minor_fouls=_whole(data.get("minor_fouls", 0), f"{label} minor fouls", 0, MAX_FOULS),
            major_fouls=_whole(data.get("major_fouls", 0), f"{label} major fouls", 0, MAX_FOULS),
        )

    def fuel_in(self, segment: str) -> int:
        return self.fuel.get(segment, 0)

    def to_dict(self) -> dict[str, Any]:
        return {
            "teams": list(self.teams),
            "fuel": {k: self.fuel_in(k) for k in rules.SEGMENT_KEYS},
            "auto_tower": self.auto_tower,
            "endgame_tower": list(self.endgame_tower),
            "minor_fouls": self.minor_fouls,
            "major_fouls": self.major_fouls,
        }


# --- HUB activation ---------------------------------------------------------

def first_inactive_side(
    red_auto_fuel: int, blue_auto_fuel: int, tie_pick: str | None = None
) -> tuple[str, bool]:
    """Which alliance's HUB goes inactive first, and whether Auto was tied.

    The alliance that scored MORE FUEL in Auto is inactive in Shift 1. On a tie
    the field system chooses; ``tie_pick`` lets the scorekeeper enter that choice.
    """
    if red_auto_fuel > blue_auto_fuel:
        return "red", False
    if blue_auto_fuel > red_auto_fuel:
        return "blue", False
    return (tie_pick if tie_pick in SIDES else "red"), True


def hub_active(segment: str, side: str, first_inactive: str) -> bool:
    """Is ``side``'s HUB active during ``segment``?"""
    if segment not in rules.ALLIANCE_SHIFTS:
        return True  # Auto, Transition and End Game: both HUBs are active
    shift_number = rules.ALLIANCE_SHIFTS.index(segment) + 1
    inactive = first_inactive if shift_number % 2 == 1 else other(first_inactive)
    return side != inactive


# --- Scoring ----------------------------------------------------------------

def _side_breakdown(inp: AllianceInput, side: str, first_inactive: str) -> dict[str, Any]:
    fuel: dict[str, dict[str, Any]] = {}
    auto_fuel = teleop_fuel = wasted = 0
    for seg in rules.SEGMENTS:
        entered = inp.fuel_in(seg.key)
        active = hub_active(seg.key, side, first_inactive)
        counted = entered if active else 0
        wasted += entered - counted
        fuel[seg.key] = {"entered": entered, "active": active, "counted": counted}
        if seg.period == "auto":
            auto_fuel += counted
        else:
            teleop_fuel += counted

    auto_fuel_points = auto_fuel * rules.FUEL_POINTS
    teleop_fuel_points = teleop_fuel * rules.FUEL_POINTS
    auto_tower_points = inp.auto_tower * rules.AUTO_TOWER_POINTS
    endgame_tower_points = sum(rules.TELEOP_TOWER_POINTS[level] for level in inp.endgame_tower)

    return {
        "fuel": fuel,
        "fuel_counted": auto_fuel + teleop_fuel,
        "fuel_wasted": wasted,
        "auto_fuel_points": auto_fuel_points,
        "auto_tower_points": auto_tower_points,
        "teleop_fuel_points": teleop_fuel_points,
        "endgame_tower_points": endgame_tower_points,
        "tower_points": auto_tower_points + endgame_tower_points,
        "auto_points": auto_fuel_points + auto_tower_points,
        "teleop_points": teleop_fuel_points + endgame_tower_points,
    }


def _ranking_points(
    mine: dict[str, Any], outcome: str, thresholds: rules.Thresholds
) -> dict[str, Any]:
    match_rp = {"win": rules.WIN_RP, "tie": rules.TIE_RP, "loss": 0}[outcome]
    energized = mine["fuel_counted"] >= thresholds.energized
    supercharged = mine["fuel_counted"] >= thresholds.supercharged
    traversal = mine["tower_points"] >= thresholds.traversal
    bonus = rules.BONUS_RP * (energized + supercharged + traversal)
    return {
        "match": match_rp,
        "energized": energized,
        "supercharged": supercharged,
        "traversal": traversal,
        "bonus": bonus,
        "total": match_rp + bonus,
    }


def score_match(
    red: AllianceInput,
    blue: AllianceInput,
    thresholds: rules.Thresholds,
    tie_pick: str | None = None,
) -> dict[str, Any]:
    """Score a whole match and return a JSON-ready breakdown.

    Shape::

        {"winner": "red"|"blue"|"tie", "first_inactive": side, "auto_tie": bool,
         "thresholds": {...}, "schedule": {segment: {"red": bool, "blue": bool}},
         "red": {...breakdown, "foul_points", "total", "progress", "rp"}, "blue": {...}}
    """
    first_inactive, auto_tie = first_inactive_side(
        red.fuel_in("auto"), blue.fuel_in("auto"), tie_pick
    )
    sides = {
        "red": _side_breakdown(red, "red", first_inactive),
        "blue": _side_breakdown(blue, "blue", first_inactive),
    }

    # Fouls committed by one alliance are points for the other.
    committed = {"red": red, "blue": blue}
    for side in SIDES:
        foe = committed[other(side)]
        sides[side]["foul_points"] = (
            foe.minor_fouls * rules.MINOR_FOUL_POINTS + foe.major_fouls * rules.MAJOR_FOUL_POINTS
        )
        sides[side]["total"] = (
            sides[side]["auto_points"] + sides[side]["teleop_points"] + sides[side]["foul_points"]
        )

    if sides["red"]["total"] > sides["blue"]["total"]:
        winner = "red"
    elif sides["blue"]["total"] > sides["red"]["total"]:
        winner = "blue"
    else:
        winner = "tie"

    for side in SIDES:
        outcome = "tie" if winner == "tie" else ("win" if winner == side else "loss")
        mine = sides[side]
        mine["progress"] = {
            "energized": mine["fuel_counted"],
            "supercharged": mine["fuel_counted"],
            "traversal": mine["tower_points"],
        }
        mine["rp"] = _ranking_points(mine, outcome, thresholds)

    return {
        "winner": winner,
        "first_inactive": first_inactive,
        "auto_tie": auto_tie,
        "thresholds": thresholds.to_dict(),
        "schedule": {
            seg.key: {s: hub_active(seg.key, s, first_inactive) for s in SIDES}
            for seg in rules.SEGMENTS
        },
        "red": sides["red"],
        "blue": sides["blue"],
    }
