"""Save an event to one JSON file.

Writes go to a temp file first and are swapped in with ``os.replace`` so a crash
or a closed laptop can't leave half a file behind.
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import rules
from .models import parse_event_update


def _default_event() -> dict[str, Any]:
    preset = rules.PRESETS[rules.DEFAULT_PRESET]
    return {
        "version": 1,
        "event": {
            "name": "My FRC Event",
            "preset": preset.key,
            "thresholds": preset.thresholds.to_dict(),
        },
        "next_id": 1,
        "matches": [],
    }


class Storage:
    def __init__(self, path: str | os.PathLike[str]):
        self.path = Path(path)
        self._lock = threading.RLock()

    # -- file handling -------------------------------------------------------
    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return _default_event()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or "matches" not in data or "event" not in data:
                raise ValueError("not an event file")
            return data
        except (ValueError, OSError):
            # Keep the unreadable file for the user instead of overwriting it.
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
            try:
                self.path.rename(self.path.with_suffix(f".corrupt-{stamp}.json"))
            except OSError:
                pass
            return _default_event()

    def _write(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=self.path.parent, prefix=".event-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2)
            os.replace(tmp_name, self.path)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    # -- event settings ------------------------------------------------------
    def event(self) -> dict[str, Any]:
        with self._lock:
            return deepcopy(self._load()["event"])

    def update_event(self, payload: Any) -> dict[str, Any]:
        with self._lock:
            data = self._load()
            data["event"] = parse_event_update(payload, data["event"])
            self._write(data)
            return deepcopy(data["event"])

    # -- matches -------------------------------------------------------------
    def matches(self) -> list[dict[str, Any]]:
        with self._lock:
            matches = deepcopy(self._load()["matches"])
        return sorted(matches, key=lambda m: (m["number"], m["id"]))

    def add_match(self, record: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            data = self._load()
            saved = dict(record)
            saved["id"] = data["next_id"]
            saved["saved_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            data["next_id"] += 1
            data["matches"].append(saved)
            self._write(data)
            return deepcopy(saved)

    def delete_match(self, match_id: int) -> bool:
        with self._lock:
            data = self._load()
            kept = [m for m in data["matches"] if m["id"] != match_id]
            if len(kept) == len(data["matches"]):
                return False
            data["matches"] = kept
            self._write(data)
            return True

    def clear_matches(self) -> int:
        with self._lock:
            data = self._load()
            removed = len(data["matches"])
            data["matches"] = []
            self._write(data)
            return removed
