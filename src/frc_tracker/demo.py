"""Fictional demo data so the app has something to show on first launch.

Team numbers 1001-1018 and every score here are made up. They are not real
teams or real results.
"""

from __future__ import annotations

import random

from . import rules
from .scoring import AllianceInput, score_match
from .storage import Storage

DEMO_TEAMS = tuple(range(1001, 1019))
DEMO_EVENT_NAME = "Demo District Event (fictional data)"


def _alliance(rng: random.Random, teams: list[int], skill: dict[int, float]) -> AllianceInput:
    power = sum(skill[t] for t in teams) / len(teams)
    per_segment = 9 * power

    def fuel_for(base: float) -> int:
        return max(0, int(rng.gauss(base, base * 0.25)))

    fuel = {"auto": fuel_for(per_segment * 1.2)}
    for key in ("transition", "shift1", "shift2", "shift3", "shift4", "endgame"):
        # Every segment gets an entry; the engine zeroes whatever went into an inactive HUB.
        base = per_segment * (2.4 if key != "transition" else 1.4)
        fuel[key] = fuel_for(base)

    levels = []
    for team in teams:
        roll = rng.random() * skill[team]
        levels.append(3 if roll > 1.15 else 2 if roll > 0.8 else 1 if roll > 0.5 else 0)

    return AllianceInput(
        teams=tuple(teams),
        fuel=fuel,
        auto_tower=1 if rng.random() < 0.25 * power else 0,
        endgame_tower=tuple(levels),  # type: ignore[arg-type]
        minor_fouls=1 if rng.random() < 0.25 else 0,
        major_fouls=1 if rng.random() < 0.08 else 0,
    )


def load_demo(storage: Storage, matches: int = 24, seed: int = 2026) -> int:
    """Add ``matches`` made-up qualification matches. Returns how many were saved."""
    rng = random.Random(seed)
    skill = {team: rng.uniform(0.5, 1.6) for team in DEMO_TEAMS}
    thresholds = rules.PRESETS["district"].thresholds
    storage.update_event({"name": DEMO_EVENT_NAME, "preset": "district"})

    for number in range(1, matches + 1):
        lineup = rng.sample(DEMO_TEAMS, 6)
        red = _alliance(rng, lineup[:3], skill)
        blue = _alliance(rng, lineup[3:], skill)
        result = score_match(red, blue, thresholds)
        storage.add_match({
            "number": number,
            "thresholds": thresholds.to_dict(),
            "first_inactive": None,
            "red": red.to_dict(),
            "blue": blue.to_dict(),
            "result": result,
        })
    return matches
