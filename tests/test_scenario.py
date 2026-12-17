import json

from drone_analyst.rules import evaluate_rules
from drone_analyst.scenario import ingest_scenario, load_scenarios
from drone_analyst.store import connect, query_frames


def test_scenario_loader_joins_latest_prior_telemetry_and_sorts(tmp_path):
    source = tmp_path / "scenario.json"
    source.write_text(json.dumps({
        "scenarios": [{
            "scenario_id": "sync",
            "frames": [
                {"frame_id": "later", "timestamp": "2026-12-17T10:02:00Z", "detections": []},
                {"frame_id": "earlier", "timestamp": "2026-12-17T10:00:00Z", "detections": []},
            ],
            "telemetry": [
                {"timestamp": "2026-12-17T10:01:00Z", "battery_percent": 40},
                {"timestamp": "2026-12-17T09:59:00Z", "battery_percent": 50},
            ],
        }]
    }))
    scenario = load_scenarios(source)["sync"]
    assert [f["frame_id"] for f in scenario["frames"]] == ["earlier", "later"]
    assert scenario["frames"][0]["telemetry"]["battery_percent"] == 50
    assert scenario["frames"][1]["telemetry"]["battery_percent"] == 40


def test_scenario_with_no_prior_telemetry_keeps_it_missing(tmp_path):
    source = tmp_path / "scenario.json"
    source.write_text(json.dumps({
        "scenarios": [{
            "scenario_id": "missing",
            "frames": [{"frame_id": "f1", "timestamp": "2026-12-17T10:00:00Z", "detections": []}],
            "telemetry": [{"timestamp": "2026-12-17T10:01:00Z", "battery_percent": 40}],
        }]
    }))
    assert load_scenarios(source)["missing"]["frames"][0]["telemetry"] is None


def test_demo_scenarios_ingest_and_reach_expected_rule_outputs():
    scenarios = load_scenarios("data/demo_scenarios.json")
    assert len(scenarios) == 7
    db = connect()
    trucks = ingest_scenario(db, scenarios["repeat_truck"])
    assert len(evaluate_rules(trucks)["visits"]) == 2
    delivery = ingest_scenario(db, scenarios["delivery"])
    assert not evaluate_rules(delivery)["alerts"]
    loiter = ingest_scenario(db, scenarios["night_loiter"])
    assert any(a["rule_id"] == "R1" for a in evaluate_rules(loiter)["alerts"])
    perimeter = ingest_scenario(db, scenarios["perimeter_entry"])
    assert any(a["rule_id"] == "R3" for a in evaluate_rules(perimeter)["alerts"])
    battery = ingest_scenario(db, scenarios["low_battery"])
    assert any(a["rule_id"] == "R6" for a in evaluate_rules(battery)["alerts"])
    uncertain = ingest_scenario(db, scenarios["uncertain_shape"])
    assert evaluate_rules(uncertain)["reviews"][0]["reason"] == "low_confidence"
    assert query_frames(db, object_type="truck")
    db.close()
