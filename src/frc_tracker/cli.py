"""Command line entry point: ``uv run frc-tracker``."""

from __future__ import annotations

import argparse
import os

from .demo import load_demo
from .server import make_server
from .storage import Storage


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="frc-tracker",
        description="Live match scorer and rankings for the 2026 FRC game, REBUILT.",
    )
    parser.add_argument(
        "--host", default="127.0.0.1",
        help="address to listen on (default 127.0.0.1; use 0.0.0.0 so tablets on the same Wi-Fi can connect)",
    )
    parser.add_argument("--port", type=int, default=8000, help="port to listen on (default 8000)")
    parser.add_argument(
        "--data", default=os.environ.get("FRC_TRACKER_DATA", "data/event.json"),
        help="event file to read and write (default data/event.json)",
    )
    parser.add_argument(
        "--demo", action="store_true",
        help="fill an empty event with fictional demo matches",
    )
    args = parser.parse_args(argv)

    storage = Storage(args.data)
    if args.demo and not storage.matches():
        count = load_demo(storage)
        print(f"Loaded {count} fictional demo matches.")

    server = make_server(args.host, args.port, storage)
    host, port = server.server_address[:2]
    shown_host = "localhost" if host in ("127.0.0.1", "0.0.0.0") else host
    print(f"FRC Score Tracker running at http://{shown_host}:{port}  (Ctrl+C to stop)")
    print(f"Saving to {storage.path}")
    if host == "0.0.0.0":
        print("Listening on your whole network. There is no password, so only do this on a network you trust.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping.")
    finally:
        server.server_close()
    return 0
