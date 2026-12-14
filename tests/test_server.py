"""Start the real server on a free port and talk to it over HTTP."""

import json
import threading
import urllib.error
import urllib.request

import pytest

from frc_tracker.server import make_server
from frc_tracker.storage import Storage


@pytest.fixture()
def base_url(tmp_path):
    server = make_server("127.0.0.1", 0, Storage(tmp_path / "event.json"))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def call(url, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as err:
        return err.code, err.headers, err.read()


def call_json(url, method="GET", body=None):
    status, _, raw = call(url, method, body)
    return status, json.loads(raw)


def test_home_page_and_assets_are_served(base_url):
    status, headers, body = call(base_url + "/")
    assert status == 200 and b"FRC Score Tracker" in body
    assert headers["Content-Type"].startswith("text/html")
    status, headers, _ = call(base_url + "/static/app.js")
    assert status == 200 and headers["Content-Type"].startswith("text/javascript")


def test_cannot_read_files_outside_static(base_url):
    for path in ("/static/../server.py", "/static/%2e%2e/server.py", "/static/..%2fserver.py"):
        assert call(base_url + path)[0] == 404


def test_rules_endpoint_describes_the_game(base_url):
    status, rules = call_json(base_url + "/api/rules")
    assert status == 200
    assert rules["points"]["fuel"] == 1
    assert [s["key"] for s in rules["segments"]][0] == "auto"
    assert sum(s["seconds"] for s in rules["segments"]) == 160


def test_score_endpoint(base_url):
    status, result = call_json(base_url + "/api/score", "POST", {
        "red": {"fuel": {"auto": 10}, "auto_tower": 1},
        "blue": {"fuel": {"auto": 4}},
    })
    assert status == 200
    assert result["red"]["total"] == 25
    assert result["winner"] == "red"


def test_score_rejects_bad_numbers_with_a_message(base_url):
    status, result = call_json(base_url + "/api/score", "POST", {"red": {"auto_tower": 9}})
    assert status == 400 and "auto tower" in result["error"]


def test_bad_json_is_a_400(base_url):
    request = urllib.request.Request(base_url + "/api/score", data=b"{nope", method="POST")
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(request)
    assert err.value.code == 400


def test_save_list_rank_export_and_delete(base_url):
    match = {
        "number": 1,
        "red": {"teams": [254, 1678, 971], "fuel": {"auto": 20}},
        "blue": {"teams": [1, 2, 3], "fuel": {"auto": 5}},
    }
    status, saved = call_json(base_url + "/api/matches", "POST", match)
    assert status == 201 and saved["result"]["winner"] == "red"

    status, event = call_json(base_url + "/api/event")
    assert [m["number"] for m in event["matches"]] == [1]
    assert event["standings"][0]["team"] in (254, 1678, 971)
    assert event["standings"][0]["ranking_points"] == 3

    status, _, csv_body = call(base_url + "/api/export.csv")
    assert status == 200 and b"254 1678 971" in csv_body

    status, event = call_json(base_url + f"/api/matches/{saved['id']}", "DELETE")
    assert status == 200 and event["matches"] == []
    assert call_json(base_url + f"/api/matches/{saved['id']}", "DELETE")[0] == 404


def test_same_team_on_both_alliances_is_rejected(base_url):
    status, result = call_json(base_url + "/api/matches", "POST", {
        "red": {"teams": [254]}, "blue": {"teams": [254]},
    })
    assert status == 400 and "one alliance" in result["error"]


def test_event_settings_and_demo_data(base_url):
    status, event = call_json(base_url + "/api/event", "POST", {"name": "LA District", "preset": "worlds"})
    assert status == 200 and event["event"]["thresholds"]["supercharged"] == 500

    status, event = call_json(base_url + "/api/demo", "POST", {})
    assert status == 201 and len(event["matches"]) == 24 and len(event["standings"]) == 18
    assert call_json(base_url + "/api/demo", "POST", {})[0] == 409  # won't pile onto real data

    status, event = call_json(base_url + "/api/matches", "DELETE")
    assert status == 200 and event["matches"] == []


def test_unknown_route_is_404(base_url):
    assert call(base_url + "/api/nope")[0] == 404
