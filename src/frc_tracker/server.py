"""A small web server built on Python's standard library: no dependencies to install.

It serves the web page from ``static/`` and a JSON API the page talks to.
The scoring itself always happens here in Python, so the page and the tests
can never disagree about the rules.
"""

from __future__ import annotations

import csv
import io
import json
import mimetypes
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from . import rules
from .demo import load_demo
from .models import parse_match, parse_score_request
from .scoring import ValidationError, score_match
from .standings import compute_standings
from .storage import Storage

STATIC_DIR = Path(__file__).parent / "static"
MAX_BODY_BYTES = 256 * 1024

mimetypes.add_type("text/javascript", ".js")


class HttpError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


class TrackerServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address: tuple[str, int], storage: Storage):
        super().__init__(address, Handler)
        self.storage = storage


def make_server(host: str, port: int, storage: Storage) -> TrackerServer:
    return TrackerServer((host, port), storage)


class Handler(BaseHTTPRequestHandler):
    server_version = "FRCScoreTracker/1.0"
    server: TrackerServer

    # -- verbs ---------------------------------------------------------------
    def do_GET(self) -> None:
        self._handle("GET")

    def do_POST(self) -> None:
        self._handle("POST")

    def do_DELETE(self) -> None:
        self._handle("DELETE")

    # -- routing -------------------------------------------------------------
    def _handle(self, method: str) -> None:
        path = urlsplit(self.path).path
        storage = self.server.storage
        try:
            if method == "GET":
                if path == "/":
                    return self._static("index.html")
                if path.startswith("/static/"):
                    return self._static(path[len("/static/"):])
                if path == "/api/rules":
                    return self._json(rules.rules_payload())
                if path == "/api/event":
                    return self._json(self._event_payload())
                if path == "/api/export.csv":
                    return self._csv()

            elif method == "POST":
                if path == "/api/score":
                    parsed = parse_score_request(self._body())
                    return self._json(
                        score_match(parsed.red, parsed.blue, parsed.thresholds, parsed.tie_pick)
                    )
                if path == "/api/matches":
                    parsed = parse_match(self._body())
                    result = score_match(parsed.red, parsed.blue, parsed.thresholds, parsed.tie_pick)
                    saved = storage.add_match({
                        "number": parsed.number,
                        "thresholds": parsed.thresholds.to_dict(),
                        "first_inactive": parsed.tie_pick,
                        "red": parsed.red.to_dict(),
                        "blue": parsed.blue.to_dict(),
                        "result": result,
                    })
                    return self._json(saved, status=201)
                if path == "/api/event":
                    storage.update_event(self._body())
                    return self._json(self._event_payload())
                if path == "/api/demo":
                    if storage.matches():
                        raise HttpError(409, "This event already has matches. Clear them first.")
                    load_demo(storage)
                    return self._json(self._event_payload(), status=201)

            elif method == "DELETE":
                if path == "/api/matches":
                    storage.clear_matches()
                    return self._json(self._event_payload())
                found = re.fullmatch(r"/api/matches/(\d+)", path)
                if found:
                    if not storage.delete_match(int(found.group(1))):
                        raise HttpError(404, "No such match")
                    return self._json(self._event_payload())

            raise HttpError(404, "Not found")
        except HttpError as err:
            self._json({"error": err.message}, status=err.status)
        except ValidationError as err:
            self._json({"error": str(err)}, status=400)

    # -- helpers -------------------------------------------------------------
    def _event_payload(self) -> dict[str, Any]:
        matches = self.server.storage.matches()
        return {
            "event": self.server.storage.event(),
            "matches": matches,
            "standings": compute_standings(matches),
        }

    def _body(self) -> Any:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise HttpError(400, "Bad Content-Length") from None
        if length > MAX_BODY_BYTES:
            raise HttpError(413, "Request too large")
        raw = self.rfile.read(length) if length else b""
        try:
            return json.loads(raw or b"{}")
        except ValueError:
            raise HttpError(400, "Body must be valid JSON") from None

    def _send(self, status: int, body: bytes, content_type: str, extra: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, payload: Any, status: int = 200) -> None:
        self._send(status, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8")

    def _static(self, relative: str) -> None:
        root = STATIC_DIR.resolve()
        target = (root / unquote(relative)).resolve()
        if root not in target.parents or not target.is_file():
            raise HttpError(404, "Not found")
        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if content_type.startswith("text/"):
            content_type += "; charset=utf-8"
        self._send(200, target.read_bytes(), content_type)

    def _csv(self) -> None:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow([
            "match", "red_teams", "blue_teams", "red_score", "blue_score", "winner",
            "red_rp", "blue_rp", "red_fuel", "blue_fuel", "red_tower", "blue_tower",
        ])
        for match in self.server.storage.matches():
            result = match["result"]
            writer.writerow([
                match["number"],
                " ".join(map(str, match["red"]["teams"])),
                " ".join(map(str, match["blue"]["teams"])),
                result["red"]["total"], result["blue"]["total"], result["winner"],
                result["red"]["rp"]["total"], result["blue"]["rp"]["total"],
                result["red"]["fuel_counted"], result["blue"]["fuel_counted"],
                result["red"]["tower_points"], result["blue"]["tower_points"],
            ])
        self._send(
            200, out.getvalue().encode("utf-8"), "text/csv; charset=utf-8",
            {"Content-Disposition": 'attachment; filename="matches.csv"'},
        )
