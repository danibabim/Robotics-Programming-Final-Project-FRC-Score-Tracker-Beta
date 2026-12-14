"""REBUILT (the 2026 FRC game) rules, kept as plain data.

Everything the scoring engine and the web page need to know about the game
lives in this one file. When a new game is announced, this is the file to edit.

Point values come from FIRST's REBUILT cheat sheet (last updated 1/10/2026) and
the Game Manual team updates. See SOURCES for the links.
"""

from __future__ import annotations

from dataclasses import dataclass

GAME_NAME = "REBUILT"
SEASON = 2026
ROBOTS_PER_ALLIANCE = 3


@dataclass(frozen=True)
class Segment:
    """One slice of the match timeline."""

    key: str
    label: str
    seconds: int
    period: str  # "auto" or "teleop"


# Auto is 20 s. Teleop is 2:20: a 10 s transition, four 25 s shifts, a 30 s end game.
SEGMENTS = (
    Segment("auto", "Auto", 20, "auto"),
    Segment("transition", "Transition", 10, "teleop"),
    Segment("shift1", "Shift 1", 25, "teleop"),
    Segment("shift2", "Shift 2", 25, "teleop"),
    Segment("shift3", "Shift 3", 25, "teleop"),
    Segment("shift4", "Shift 4", 25, "teleop"),
    Segment("endgame", "End Game", 30, "teleop"),
)
SEGMENT_KEYS = tuple(s.key for s in SEGMENTS)

# During these four segments only one alliance's HUB is active at a time.
ALLIANCE_SHIFTS = ("shift1", "shift2", "shift3", "shift4")

# --- Match points -----------------------------------------------------------
FUEL_POINTS = 1                       # per FUEL in an ACTIVE hub (0 in an inactive one)
AUTO_TOWER_POINTS = 15                # per robot at Level 1 in auto
AUTO_TOWER_MAX_ROBOTS = 2             # only two robots can score auto tower points
TELEOP_TOWER_POINTS = {0: 0, 1: 10, 2: 20, 3: 30}  # by level at the end of the match
MINOR_FOUL_POINTS = 5                 # credited to the opponent
MAJOR_FOUL_POINTS = 15                # credited to the opponent

# --- Ranking points ---------------------------------------------------------
WIN_RP = 3
TIE_RP = 1
BONUS_RP = 1                          # each of Energized, Supercharged, Traversal


@dataclass(frozen=True)
class Thresholds:
    """How much an alliance needs for each bonus ranking point."""

    energized: int       # FUEL scored in an active HUB
    supercharged: int    # FUEL scored in an active HUB
    traversal: int       # TOWER points (auto + teleop)

    def to_dict(self) -> dict[str, int]:
        return {
            "energized": self.energized,
            "supercharged": self.supercharged,
            "traversal": self.traversal,
        }


@dataclass(frozen=True)
class Preset:
    key: str
    label: str
    thresholds: Thresholds


# Table 6-5 in the Game Manual. FIRST has adjusted thresholds during the season,
# so the app also lets you type in your own ("custom").
PRESETS = {
    p.key: p
    for p in (
        Preset("district", "District / Regional event", Thresholds(100, 360, 50)),
        Preset("district_champs", "District Championship", Thresholds(240, 360, 50)),
        Preset("worlds", "FIRST Championship", Thresholds(360, 500, 50)),
    )
}
DEFAULT_PRESET = "district"

SOURCES = (
    ("REBUILT cheat sheet (FIRST)",
     "https://www.firstinspires.org/hubfs/web/volunteer/frc/2026-rebuilt-cheat-sheet.pdf"),
    ("REBUILT Game Manual team updates",
     "https://firstfrc.blob.core.windows.net/frc2026/Manual/TeamUpdates/REBUILT_TeamUpdate-Combined.pdf"),
    ("REBUILT game overview (FIRST)",
     "https://www.firstinspires.org/hubfs/web/volunteer/frc/2026-rebuilt-game-overview.pdf"),
    ("California districts in 2026 (FIRST)",
     "https://www.firstinspires.org/community-blog/california-districts-in-2026"),
)

NOTES = (
    "Both HUBs are active in Auto, the Transition shift and the End Game.",
    "In Shifts 1-4 only one HUB is active at a time. The alliance that scored more FUEL "
    "in Auto has its HUB inactive first (Shifts 1 and 3); the other alliance's HUB is "
    "inactive in Shifts 2 and 4. If Auto FUEL is tied, the field system picks, so you pick here.",
    "FUEL put into an inactive HUB scores 0 points and does not count toward "
    "Energized or Supercharged.",
    "A robot can earn Level 1 tower points in Auto (max 2 robots) and still earn "
    "tower points for one level in Teleop.",
    "Fouls are entered on the alliance that committed them; the points go to the opponent.",
    "Bonus thresholds change by event type, and FIRST has adjusted them in-season. "
    "Check Table 6-5 of the current Game Manual and use Custom if yours differ.",
)


def rules_payload() -> dict:
    """Everything the web page needs to draw the rules, as JSON-ready data."""
    return {
        "game": GAME_NAME,
        "season": SEASON,
        "segments": [
            {"key": s.key, "label": s.label, "seconds": s.seconds, "period": s.period}
            for s in SEGMENTS
        ],
        "points": {
            "fuel": FUEL_POINTS,
            "auto_tower": AUTO_TOWER_POINTS,
            "auto_tower_max_robots": AUTO_TOWER_MAX_ROBOTS,
            "teleop_tower": {str(k): v for k, v in TELEOP_TOWER_POINTS.items()},
            "minor_foul": MINOR_FOUL_POINTS,
            "major_foul": MAJOR_FOUL_POINTS,
            "win_rp": WIN_RP,
            "tie_rp": TIE_RP,
            "bonus_rp": BONUS_RP,
        },
        "presets": [
            {"key": p.key, "label": p.label, "thresholds": p.thresholds.to_dict()}
            for p in PRESETS.values()
        ],
        "default_preset": DEFAULT_PRESET,
        "notes": list(NOTES),
        "sources": [{"title": t, "url": u} for t, u in SOURCES],
    }
