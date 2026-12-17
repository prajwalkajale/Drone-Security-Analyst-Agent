from drone_analyst.rules import build_visits, evaluate_rules


def frame(frame_id, timestamp, zone="gate", objects=(), telemetry=None):
    return {
        "frame_id": frame_id,
        "timestamp": timestamp,
        "zone": zone,
        "telemetry": telemetry,
        "detections": [
            {"object_type": kind, "attributes": attrs or {}, "confidence": confidence,
             "action": action, "description": kind}
            for kind, attrs, confidence, action in objects
        ],
    }


def person(confidence=0.9, attrs=None):
    return ("person", attrs or {}, confidence, "standing")


def vehicle(attrs=None, kind="truck"):
    return (kind, attrs or {"color": "blue", "make": "Ford", "model": "F150"}, 0.9, "parked")


def rules(result):
    return {alert["rule_id"] for alert in result["alerts"]}


def test_night_loiter_alert_uses_sorted_samples_and_evidence():
    frames = [
        frame("f3", "00:02:10", objects=[person()]),
        frame("f1", "00:01:00", objects=[person()]),
        frame("f2", "00:01:40", objects=[person()]),
    ]
    result = evaluate_rules(frames)
    assert "R1" in rules(result)
    assert next(a for a in result["alerts"] if a["rule_id"] == "R1")["evidence_frame_ids"] == ["f1", "f2", "f3"]


def test_sparse_samples_do_not_claim_continuous_loitering():
    frames = [frame("a", "00:01:00", objects=[person()]),
              frame("b", "00:02:00", objects=[person()])]
    assert "R1" not in rules(evaluate_rules(frames))


def test_daytime_visit_memory_groups_zones_then_splits_after_gap():
    attrs = {"color": "blue", "make": "Ford", "model": "F150"}
    frames = [frame("a", "09:00:00", "gate", [vehicle(attrs)]),
              frame("b", "09:01:00", "garage", [vehicle(attrs)]),
              frame("c", "14:00:00", "gate", [vehicle(attrs)])]
    visits = build_visits(frames)
    assert len(visits) == 2
    assert visits[0]["frame_ids"] == ["a", "b"]
    assert visits[0]["zones"] == ["gate", "garage"]
    assert "R5" not in rules(evaluate_rules(frames))


def test_third_unknown_vehicle_visit_alerts():
    attrs = {"color": "white", "body": "van"}
    frames = [frame("a", "09:00:00", objects=[vehicle(attrs, "van")]),
              frame("b", "15:00:00", objects=[vehicle(attrs, "van")]),
              frame("c", "19:00:00", objects=[vehicle(attrs, "van")])]
    result = evaluate_rules(frames)
    assert "R5" in rules(result)
    alert = next(a for a in result["alerts"] if a["rule_id"] == "R5")
    assert alert["evidence_frame_ids"] == ["c"]


def test_perimeter_person_at_night_alerts_immediately():
    result = evaluate_rules([frame("f1", "02:15:00", "perimeter", [person()])])
    assert "R3" in rules(result)


def test_low_confidence_person_goes_to_review_not_security_alert():
    result = evaluate_rules([frame("f1", "23:30:00", "backyard", [person(0.3)])])
    assert not rules(result)
    assert result["reviews"][0]["reason"] == "low_confidence"


def test_missing_confidence_is_uncertain_and_goes_to_review():
    result = evaluate_rules([frame("f1", "23:30:00", "backyard", [
        ("person", {}, None, "standing")
    ])])
    assert not rules(result)
    assert result["reviews"][0]["evidence_frame_ids"] == ["f1"]


def test_registered_resident_vehicle_does_not_raise_unknown_vehicle_alert():
    result = evaluate_rules([frame("f1", "23:00:00", objects=[
        vehicle({"registered_resident": True}, "car")
    ])])
    assert "R4" not in rules(result)


def test_battery_severity_and_altitude_limits():
    frames = [frame("f1", "12:00:00", telemetry={"battery_percent": 22, "altitude_m": 10}),
              frame("f2", "12:01:00", telemetry={"battery_percent": 14, "altitude_m": 40})]
    result = evaluate_rules(frames)
    r6 = [a for a in result["alerts"] if a["rule_id"] == "R6"]
    assert [a["severity"] for a in r6] == ["Medium", "High"]
    assert "R7" in rules(result)


def test_day_dwell_and_benign_delivery_remain_explainable():
    frames = [
        frame(f"p{i}", f"10:{i // 2:02d}:{(i % 2) * 30:02d}", objects=[person()])
        for i in range(11)
    ] + [
        frame("v1", "12:00:00", "gate", [vehicle({"known": True}, "van")]),
        frame("p3", "12:01:00", "driveway", [person()]),
    ]
    result = evaluate_rules(frames)
    assert "R2" in rules(result)
    assert "R4" not in rules(result)
    assert all(alert["evidence_frame_ids"] for alert in result["alerts"])

