import json

import pytest

from frc_tracker.scoring import ValidationError
from frc_tracker.storage import Storage


def record(number=1):
    return {"number": number, "red": {"teams": []}, "blue": {"teams": []}, "result": {}}


def test_new_event_starts_empty_with_district_defaults(tmp_path):
    store = Storage(tmp_path / "event.json")
    assert store.matches() == []
    assert store.event()["thresholds"] == {"energized": 100, "supercharged": 360, "traversal": 50}


def test_matches_survive_a_restart(tmp_path):
    path = tmp_path / "data" / "event.json"
    Storage(path).add_match(record(2))
    again = Storage(path)
    assert [m["number"] for m in again.matches()] == [2]
    assert again.matches()[0]["id"] == 1


def test_ids_are_never_reused_and_matches_are_sorted(tmp_path):
    store = Storage(tmp_path / "event.json")
    store.add_match(record(5))
    store.add_match(record(3))
    assert store.delete_match(1) is True
    store.add_match(record(4))
    assert [(m["number"], m["id"]) for m in store.matches()] == [(3, 2), (4, 3)]


def test_delete_missing_match_returns_false(tmp_path):
    assert Storage(tmp_path / "event.json").delete_match(99) is False


def test_clear_matches(tmp_path):
    store = Storage(tmp_path / "event.json")
    store.add_match(record())
    store.add_match(record())
    assert store.clear_matches() == 2
    assert store.matches() == []


def test_event_settings_update(tmp_path):
    store = Storage(tmp_path / "event.json")
    event = store.update_event({"name": "  Los Angeles District  ", "preset": "district_champs"})
    assert event["name"] == "Los Angeles District"
    assert event["thresholds"]["energized"] == 240
    custom = store.update_event(
        {"preset": "custom", "thresholds": {"energized": 150, "supercharged": 360, "traversal": 40}}
    )
    assert custom["thresholds"]["energized"] == 150


@pytest.mark.parametrize("bad", [
    {"name": ""},
    {"name": "x" * 81},
    {"preset": "nonsense"},
    {"preset": "custom", "thresholds": {"energized": 0, "supercharged": 5, "traversal": 5}},
    {"preset": "custom", "thresholds": {"energized": 5}},
])
def test_bad_event_settings_are_rejected(tmp_path, bad):
    with pytest.raises(ValidationError):
        Storage(tmp_path / "event.json").update_event(bad)


def test_unreadable_file_is_set_aside_not_overwritten(tmp_path):
    path = tmp_path / "event.json"
    path.write_text("{ this is not json")
    store = Storage(path)
    assert store.matches() == []
    assert list(tmp_path.glob("event.corrupt-*.json"))


def test_file_is_valid_json_after_write(tmp_path):
    path = tmp_path / "event.json"
    Storage(path).add_match(record())
    assert json.loads(path.read_text())["matches"][0]["number"] == 1
    assert not list(tmp_path.glob(".event-*.tmp"))
