"""Validate the JSON the web page sends before anything touches the scoring engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from . import rules
from .scoring import SIDES, AllianceInput, ValidationError, _whole


@dataclass(frozen=True)
class ParsedMatch:
    number: int
    red: AllianceInput
    blue: AllianceInput
    thresholds: rules.Thresholds
    tie_pick: str | None


def parse_thresholds(data: Any) -> rules.Thresholds:
    if not isinstance(data, dict):
        raise ValidationError("thresholds must be an object")
    try:
        return rules.Thresholds(
            energized=_whole(data["energized"], "Energized threshold", 1, 9999),
            supercharged=_whole(data["supercharged"], "Supercharged threshold", 1, 9999),
            traversal=_whole(data["traversal"], "Traversal threshold", 1, 9999),
        )
    except KeyError as missing:
        raise ValidationError(f"thresholds is missing {missing}") from None


def _resolve_thresholds(payload: dict[str, Any]) -> rules.Thresholds:
    if "thresholds" in payload:
        return parse_thresholds(payload["thresholds"])
    preset = payload.get("preset", rules.DEFAULT_PRESET)
    if preset not in rules.PRESETS:
        raise ValidationError(f"unknown preset {preset!r}")
    return rules.PRESETS[preset].thresholds


def _tie_pick(payload: dict[str, Any]) -> str | None:
    pick = payload.get("first_inactive")
    if pick is not None and pick not in SIDES:
        raise ValidationError("first_inactive must be 'red', 'blue' or null")
    return pick


def parse_score_request(payload: Any) -> ParsedMatch:
    """A match as the live scorer sends it. The match number is optional."""
    if not isinstance(payload, dict):
        raise ValidationError("request body must be a JSON object")
    number = _whole(payload["number"], "match number", 1, 999) if "number" in payload else 1
    return ParsedMatch(
        number=number,
        red=AllianceInput.from_dict(payload.get("red", {}), "red alliance"),
        blue=AllianceInput.from_dict(payload.get("blue", {}), "blue alliance"),
        thresholds=_resolve_thresholds(payload),
        tie_pick=_tie_pick(payload),
    )


def parse_match(payload: Any) -> ParsedMatch:
    """A match about to be saved: same as a score request, plus no repeated teams."""
    parsed = parse_score_request(payload)
    everyone = list(parsed.red.teams) + list(parsed.blue.teams)
    if len(set(everyone)) != len(everyone):
        raise ValidationError("a team can only be on one alliance in a match")
    return parsed


def parse_event_update(payload: Any, current: dict[str, Any]) -> dict[str, Any]:
    """Apply an event-settings change (name, preset, thresholds) to ``current``."""
    if not isinstance(payload, dict):
        raise ValidationError("event settings must be a JSON object")
    event = dict(current)

    if "name" in payload:
        name = payload["name"]
        if not isinstance(name, str) or not name.strip():
            raise ValidationError("event name can't be empty")
        if len(name.strip()) > 80:
            raise ValidationError("event name must be 80 characters or fewer")
        event["name"] = name.strip()

    if "preset" in payload:
        key = payload["preset"]
        if key == "custom":
            event["preset"] = "custom"
        elif key in rules.PRESETS:
            event["preset"] = key
            event["thresholds"] = rules.PRESETS[key].thresholds.to_dict()
        else:
            raise ValidationError(f"unknown preset {key!r}")

    if "thresholds" in payload and event["preset"] == "custom":
        event["thresholds"] = parse_thresholds(payload["thresholds"]).to_dict()

    return event
