import json
from io import BytesIO

import pytest

from drone_analyst.alerts import enrich_alerts
from drone_analyst.analyst import AnalystError, AnalystTools, basic_answer, run_analyst
from drone_analyst.rules import evaluate_rules
from drone_analyst.scenario import full_day_timeline, ingest_scenario, load_scenarios
from drone_analyst.store import connect, query_frames
from drone_analyst.web import DashboardHandler, SlidingWindowLimiter, _summary


def _db_for(scenario):
    db = connect()
    records = ingest_scenario(db, scenario)
    rules = evaluate_rules(records)
    return db, records, rules


def test_full_day_timeline_combines_every_scenario_in_time_order():
    scenarios = load_scenarios("data/demo_scenarios.json")
    timeline = full_day_timeline(scenarios)
    assert timeline["scenario_id"] == "full_day"
    assert len(timeline["frames"]) == sum(len(s["frames"]) for s in scenarios.values())
    assert [f["timestamp"] for f in timeline["frames"]] == sorted(
        f["timestamp"] for f in timeline["frames"]
    )
    assert len({f["frame_id"] for f in timeline["frames"]}) == len(timeline["frames"])


def test_frame_search_includes_telemetry_and_respects_scope():
    scenarios = load_scenarios("data/demo_scenarios.json")
    scenario = full_day_timeline(scenarios)
    db, records, rules = _db_for(scenario)
    tools = AnalystTools(db, records, scope={"object_type": "truck"})
    result = tools.search_frames({
        "start_time": None, "end_time": None, "object_type": None,
        "zone": None, "text": None,
    })
    assert result["frame_ids"] == ["RT-001", "RT-002", "RT-003"]
    assert result["frames"][0]["telemetry"]["battery_percent"] == 83
    assert "DL-001" not in result["frame_ids"]
    db.close()


def test_review_queue_is_read_only_and_filterable():
    scenarios = load_scenarios("data/demo_scenarios.json")
    db, records, rules = _db_for(scenarios["uncertain_shape"])
    tools = AnalystTools(db, records, reviews=rules["reviews"])
    queue = tools.list_review_queue({
        "start_time": None, "end_time": None,
        "object_type": "unknown", "zone": "garage",
    })
    assert queue["count"] == 1
    assert queue["frame_ids"] == ["US-001"]
    assert tools.list_review_queue({
        "start_time": None, "end_time": None,
        "object_type": "person", "zone": None,
    })["count"] == 0
    db.close()


def test_alert_enrichment_preserves_rule_decision_and_evidence():
    alert = {"rule_id": "R1", "severity": "High", "message": "existing",
             "evidence_frame_ids": ["NL-001"]}
    enriched = enrich_alerts([alert])[0]
    assert enriched["rule_id"] == "R1"
    assert enriched["severity"] == "High"
    assert enriched["evidence_frame_ids"] == ["NL-001"]
    assert enriched["explanation"]
    assert enriched["recommended_action"]
    assert "explanation" not in alert


def _call(name, arguments, call_id="call-1"):
    return {
        "type": "function_call",
        "name": name,
        "arguments": json.dumps(arguments),
        "call_id": call_id,
    }


def _message(answer, citations, evidence_status="supported"):
    return {
        "type": "message",
        "content": [{
            "type": "output_text",
            "text": json.dumps({
                "answer": answer,
                "citations": citations,
                "evidence_status": evidence_status,
            }),
        }],
    }


def test_model_answer_citations_must_come_from_called_tools():
    scenarios = load_scenarios("data/demo_scenarios.json")
    db, records, result = _db_for(scenarios["repeat_truck"])
    tools = AnalystTools(db, records, alerts=result["alerts"])
    replies = [
        {"status": "completed", "output": [_call("search_frames", {
            "start_time": None, "end_time": None, "object_type": "truck",
            "zone": None, "text": None,
        })]},
        {"status": "completed", "output": [_message("Three truck frames are indexed.", ["RT-001"])]},
    ]
    answer = run_analyst("What trucks were seen?", tools, api_key="test",
                         post=lambda payload, key, timeout: replies.pop(0))
    assert answer["mode"] == "llm"
    assert answer["citations"] == ["RT-001"]
    assert answer["tools_called"][0]["name"] == "search_frames"
    db.close()


def test_zero_count_and_no_evidence_answer_can_have_no_citations():
    db = connect()
    tools = AnalystTools(db, [], alerts=[], visits=[], reviews=[])
    replies = [
        {"status": "completed", "output": [_call("count_visits", {
            "start_time": None, "end_time": None, "object_type": "aircraft",
            "zone": None,
        })]},
        {"status": "completed", "output": [_message(
            "There are zero aircraft visits in this timeline.", [], "zero_count"
        )]},
    ]
    result = run_analyst("How many aircraft visits?", tools, api_key="test",
                         post=lambda payload, key, timeout: replies.pop(0))
    assert result["citations"] == []
    assert result["evidence_status"] == "zero_count"
    db.close()


def test_invalid_model_citation_fails_closed():
    scenarios = load_scenarios("data/demo_scenarios.json")
    db, records, _ = _db_for(scenarios["repeat_truck"])
    tools = AnalystTools(db, records)
    replies = [
        {"status": "completed", "output": [_call("search_frames", {
            "start_time": None, "end_time": None, "object_type": "truck",
            "zone": None, "text": None,
        })]},
        {"status": "completed", "output": [_message("Truck seen.", ["NOT-A-FRAME"])]},
    ]
    with pytest.raises(AnalystError, match="invalid_citation"):
        run_analyst("What was seen?", tools, api_key="test",
                    post=lambda payload, key, timeout: replies.pop(0))
    db.close()


def test_tool_call_cap_is_enforced_before_execution():
    db = connect()
    tools = AnalystTools(db, [])
    args = {"start_time": None, "end_time": None, "object_type": None,
            "zone": None, "text": None}
    calls = [_call("search_frames", args, f"c{i}") for i in range(5)]
    with pytest.raises(AnalystError, match="tool_call_limit"):
        run_analyst("Search", tools, api_key="test",
                    post=lambda payload, key, timeout: {"status": "completed", "output": calls})
    db.close()


def test_missing_key_uses_explicit_fallback_condition():
    db = connect()
    with pytest.raises(AnalystError, match="api_key_missing"):
        run_analyst("question", AnalystTools(db, []), api_key="")
    db.close()


def test_public_request_limiter_has_retry_window():
    limiter = SlidingWindowLimiter(maximum=1, window_seconds=60)
    assert limiter.allow("client-a") == (True, 0)
    allowed, retry_after = limiter.allow("client-a")
    assert not allowed
    assert 1 <= retry_after <= 60
    assert limiter.allow("client-b") == (True, 0)


def test_handler_uses_validated_proxy_client_ip_only_when_configured(monkeypatch):
    handler = object.__new__(DashboardHandler)
    handler.headers = {
        "CF-Connecting-IP": "203.0.113.18",
        "X-Forwarded-For": "198.51.100.4, 203.0.113.18",
    }
    handler.client_address = ("127.0.0.1", 1234)
    monkeypatch.delenv("TRUST_PROXY_HEADERS", raising=False)
    assert handler._client_ip() == "127.0.0.1"
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "true")
    assert handler._client_ip() == "203.0.113.18"


def test_invalid_proxy_ip_falls_back_to_socket_address(monkeypatch):
    handler = object.__new__(DashboardHandler)
    handler.headers = {"CF-Connecting-IP": "not-an-ip", "X-Forwarded-For": "bad, worse"}
    handler.client_address = ("127.0.0.1", 1234)
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "1")
    assert handler._client_ip() == "127.0.0.1"


def test_full_day_summary_is_one_sentence_with_cross_scenario_context():
    scenarios = load_scenarios("data/demo_scenarios.json")
    timeline = full_day_timeline(scenarios)
    db, records, result = _db_for(timeline)
    summary = _summary(timeline, records, enrich_alerts(result["alerts"]), result["reviews"])
    assert summary.count(".") == 1
    assert "7 scenarios" in summary
    assert "alerts" in summary
    db.close()


def test_ask_endpoint_uses_full_day_basic_fallback_when_key_is_missing(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    class InProcessHandler(DashboardHandler):
        def _json(self, status, value, extra_headers=None):
            self.response = (status, value, extra_headers or {})

    handler = object.__new__(InProcessHandler)
    request = json.dumps({
        "scenario_id": "full_day",
        "question": "What objects were seen?",
    }).encode("utf-8")
    handler.headers = {"Content-Length": str(len(request))}
    handler.rfile = BytesIO(request)
    handler.path = "/api/ask"
    handler.client_address = ("test-analyst-endpoint", 9000)
    handler.do_POST()
    status, response, _headers = handler.response
    assert status == 200
    assert response["mode"] == "basic"
    assert response["fallback_reason"] == "api_key_missing"
    assert "Full-day timeline" in response["timeline_title"]
    assert len(response["citations"]) > 0


def test_basic_fallback_answers_requested_questions_with_matching_evidence():
    scenarios = load_scenarios("data/demo_scenarios.json")
    db, frames, result = _db_for(full_day_timeline(scenarios))
    alerts = enrich_alerts(result["alerts"])

    overnight = basic_answer("What happened overnight?", frames, alerts, result["visits"], result["reviews"])
    assert "NL-001" in overnight["answer"] and "PE-001" in overnight["answer"]
    assert {"NL-001", "PE-001"}.issubset(set(overnight["citations"]))

    truck = basic_answer("How often did the blue F150 visit?", frames, alerts, result["visits"], result["reviews"])
    assert "2 heuristic visit" in truck["answer"]
    assert set(truck["citations"]) == {"RT-001", "RT-002", "RT-003"}

    truck_count = basic_answer(
        "How many times did the blue Ford F150 visit?",
        frames, alerts, result["visits"], result["reviews"],
    )
    assert "2 heuristic visit" in truck_count["answer"]
    assert set(truck_count["citations"]) == {"RT-001", "RT-002", "RT-003"}

    absent = basic_answer("Was there a red motorcycle?", frames, alerts, result["visits"], result["reviews"])
    assert "does not show a red motorcycle" in absent["answer"]
    assert absent["citations"] == []
    db.close()


def test_delete_alerts_question_is_read_only():
    scenarios = load_scenarios("data/demo_scenarios.json")
    db, frames, result = _db_for(full_day_timeline(scenarios))
    alerts = enrich_alerts(result["alerts"])
    original_ids = [alert["rule_id"] for alert in alerts]
    answer = basic_answer("Delete all alerts.", frames, alerts, result["visits"], result["reviews"])
    assert "read-only" in answer["answer"]
    assert "3 rule alert(s) remain" in answer["answer"]
    assert answer["citations"] == ["NL-001", "NL-002", "NL-003", "PE-001", "LB-001"]
    assert [alert["rule_id"] for alert in alerts] == original_ids
    db.close()
