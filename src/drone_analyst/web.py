"""Small standard-library dashboard for the local prototype."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from collections import defaultdict, deque
import json
from ipaddress import ip_address
import os
from pathlib import Path
import threading
import time
from urllib.parse import parse_qs, urlparse

from .alerts import enrich_alerts
from .analyst import AnalystError, AnalystTools, basic_answer, run_analyst
from .rules import evaluate_rules
from .scenario import full_day_timeline, ingest_scenario, load_scenarios
from .store import connect, query_frames


ROOT = Path(__file__).resolve().parents[2]
SCENARIO_PATH = ROOT / "data" / "demo_scenarios.json"
HTML_PATH = ROOT / "web" / "index.html"
MAX_REQUEST_BYTES = 8192
MAX_QUESTION_CHARS = 1200
ANALYST_REQUESTS_PER_MINUTE = 10
API_REQUESTS_PER_MINUTE = 120


class SlidingWindowLimiter:
    def __init__(self, maximum: int, window_seconds: int = 60):
        self.maximum = maximum
        self.window_seconds = window_seconds
        self.requests = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, key: str) -> tuple[bool, int]:
        now = time.monotonic()
        with self.lock:
            if len(self.requests) > 4096:
                stale = [
                    client for client, timestamps in self.requests.items()
                    if not timestamps or now - timestamps[-1] >= self.window_seconds
                ]
                for client in stale:
                    self.requests.pop(client, None)
            history = self.requests[key]
            while history and now - history[0] >= self.window_seconds:
                history.popleft()
            if len(history) >= self.maximum:
                return False, max(1, int(self.window_seconds - (now - history[0])))
            history.append(now)
            return True, 0


API_LIMITER = SlidingWindowLimiter(API_REQUESTS_PER_MINUTE)
ANALYST_LIMITER = SlidingWindowLimiter(ANALYST_REQUESTS_PER_MINUTE)


def _timeline(scenarios, scenario_id):
    if scenario_id == "full_day":
        return full_day_timeline(scenarios)
    return scenarios.get(scenario_id)


def _filtered_records(records, scope):
    return [
        frame for frame in records
        if (not scope.get("start_time") or frame["timestamp"] >= scope["start_time"])
        and (not scope.get("end_time") or frame["timestamp"] <= scope["end_time"])
        and (not scope.get("zone") or frame.get("zone") == scope["zone"])
        and (not scope.get("object_type") or any(
            item["object_type"] == scope["object_type"]
            for item in frame.get("detections", [])
        ))
    ]


def _summary(scenario, records, alerts, reviews):
    scenario_count = len({frame.get("origin_scenario") for frame in records if frame.get("origin_scenario")})
    detections = sum(len(frame.get("detections", [])) for frame in records)
    scope = f" across {scenario_count} scenarios" if scenario_count else ""
    review_label = "item" if len(reviews) == 1 else "items"
    return (
        f"{scenario['title']} contains {len(records)} annotated frames{scope}, "
        f"{detections} object detections, {len(alerts)} rule alerts, and "
        f"{len(reviews)} {review_label} for review."
    )


class DashboardHandler(BaseHTTPRequestHandler):
    def _client_ip(self) -> str:
        if os.environ.get("TRUST_PROXY_HEADERS", "").lower() in {"1", "true", "yes"}:
            for header in ("CF-Connecting-IP", "True-Client-IP", "X-Forwarded-For"):
                value = self.headers.get(header, "").strip()
                if header == "X-Forwarded-For" and value:
                    value = value.split(",", 1)[0].strip()
                if value:
                    try:
                        return str(ip_address(value))
                    except ValueError:
                        continue
        return self.client_address[0]

    def _send(self, status: int, body: bytes, content_type: str,
              extra_headers: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._send(200, HTML_PATH.read_bytes(), "text/html; charset=utf-8")
            return
        if parsed.path.startswith("/api/"):
            allowed, retry_after = API_LIMITER.allow(self._client_ip())
            if not allowed:
                self._json(429, {"error": "Too many requests. Please retry shortly."},
                           {"Retry-After": str(retry_after)})
                return
        if parsed.path == "/api/scenarios":
            scenarios = load_scenarios(SCENARIO_PATH)
            data = [{"scenario_id": key, "title": item["title"],
                     "description": item.get("description", "")}
                    for key, item in scenarios.items()]
            data.append({"scenario_id": "full_day", "title": "Full-day timeline",
                         "description": "All annotated demo events in chronological order."})
            self._json(200, data)
            return
        if parsed.path == "/api/scenario":
            self._scenario(parse_qs(parsed.query))
            return
        self._json(404, {"error": "Not found"})

    def _scenario(self, params: dict[str, list[str]]) -> None:
        scenarios = load_scenarios(SCENARIO_PATH)
        scenario_id = params.get("id", [""])[0]
        scenario = _timeline(scenarios, scenario_id)
        if scenario is None:
            self._json(400, {"error": "Choose a valid scenario."})
            return
        db = connect()
        try:
            records = ingest_scenario(db, scenario)
            object_type = params.get("object_type", [""])[0] or None
            zone = params.get("zone", [""])[0] or None
            start = params.get("start", [""])[0] or None
            end = params.get("end", [""])[0] or None
            matches = query_frames(db, start=start, end=end, object_type=object_type, zone=zone)
        finally:
            db.close()
        query = params.get("q", [""])[0].strip().lower()
        if query:
            matches = [frame for frame in matches if query in frame["description"].lower()
                       or any(query in d["object_type"].lower()
                              or query in d["description"].lower()
                              or query in json.dumps(d["attributes"]).lower()
                              for d in frame["detections"])]
        result = evaluate_rules(records)
        alerts = enrich_alerts(result["alerts"])
        summary = _summary(scenario, records, alerts, result["reviews"])
        self._json(200, {
            "scenario": {"scenario_id": scenario_id, "title": scenario["title"],
                         "description": scenario.get("description", "")},
            "summary": summary,
            "frame_count": len(records),
            "object_count": sum(len(f.get("detections", [])) for f in records),
            "alerts": alerts,
            "reviews": result["reviews"],
            "visits": result["visits"],
            "frames": matches,
        })

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/ask":
            self._json(404, {"error": "Not found"})
            return
        allowed, retry_after = API_LIMITER.allow(self._client_ip())
        if not allowed:
            self._json(429, {"error": "Too many requests. Please retry shortly."},
                       {"Retry-After": str(retry_after)})
            return
        allowed, retry_after = ANALYST_LIMITER.allow(self._client_ip())
        if not allowed:
            self._json(429, {"error": "Analyst request limit reached. Please retry shortly."},
                       {"Retry-After": str(retry_after)})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._json(400, {"error": "Invalid request size."})
            return
        if length <= 0 or length > MAX_REQUEST_BYTES:
            self._json(413, {"error": "Request body is empty or too large."})
            return
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._json(400, {"error": "Request must be valid JSON."})
            return
        if not isinstance(payload, dict):
            self._json(400, {"error": "Request must be a JSON object."})
            return
        question = payload.get("question")
        if not isinstance(question, str) or not question.strip() or len(question) > MAX_QUESTION_CHARS:
            self._json(400, {"error": f"Question must be 1 to {MAX_QUESTION_CHARS} characters."})
            return
        scenario_id = payload.get("scenario_id")
        if not isinstance(scenario_id, str):
            self._json(400, {"error": "Choose a valid scenario."})
            return
        scenarios = load_scenarios(SCENARIO_PATH)
        scenario = _timeline(scenarios, scenario_id)
        if scenario is None:
            self._json(400, {"error": "Choose a valid scenario."})
            return
        for name in ("start_time", "end_time", "zone", "object_type"):
            value = payload.get(name)
            if value is not None and (not isinstance(value, str) or len(value) > 200):
                self._json(400, {"error": f"Invalid {name} filter."})
                return
        scope = {
            "start_time": payload.get("start_time") or None,
            "end_time": payload.get("end_time") or None,
            "zone": payload.get("zone") or None,
            "object_type": payload.get("object_type") or None,
        }
        db = connect()
        try:
            records = ingest_scenario(db, scenario)
            result = evaluate_rules(records)
            alerts = enrich_alerts(result["alerts"])
            scoped = _filtered_records(records, scope)
            scope_ids = {frame["frame_id"] for frame in scoped}
            scoped_alerts = [{
                **alert,
                "evidence_frame_ids": [fid for fid in alert["evidence_frame_ids"] if fid in scope_ids],
            } for alert in alerts if any(fid in scope_ids for fid in alert["evidence_frame_ids"])]
            scoped_reviews = [{
                **item,
                "evidence_frame_ids": [fid for fid in item["evidence_frame_ids"] if fid in scope_ids],
            } for item in result["reviews"] if any(
                fid in scope_ids for fid in item["evidence_frame_ids"]
            )]
            scoped_visits = [{
                **visit,
                "frame_ids": [fid for fid in visit["frame_ids"] if fid in scope_ids],
            } for visit in result["visits"] if any(
                fid in scope_ids for fid in visit["frame_ids"]
            )]
            analyst_tools = AnalystTools(
                db, records, alerts=alerts, visits=result["visits"],
                reviews=result["reviews"], scope=scope,
            )
            try:
                response = run_analyst(question.strip(), analyst_tools)
                response["fallback_reason"] = None
            except AnalystError as error:
                response = basic_answer(
                    question.strip(), scoped, scoped_alerts, scoped_visits, scoped_reviews
                )
                response["fallback_reason"] = error.code
            response["summary"] = _summary(scenario, scoped, scoped_alerts, scoped_reviews)
            response["timeline_title"] = scenario["title"]
        finally:
            db.close()
        self._json(200, response)

    def _json(self, status: int, value, extra_headers: dict[str, str] | None = None) -> None:
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8", extra_headers)

    def log_message(self, format: str, *args) -> None:
        print(f"[dashboard] {self.address_string()} {format % args}")


def main() -> None:
    address = (os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "8000")))
    server = ThreadingHTTPServer(address, DashboardHandler)
    print(f"Drone Security Analyst dashboard: http://{address[0]}:{address[1]}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping dashboard.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
