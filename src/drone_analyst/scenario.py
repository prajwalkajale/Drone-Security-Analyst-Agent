"""Load annotated demo scenarios and synchronize telemetry to frame time."""

from __future__ import annotations

import json
from datetime import datetime, time, timezone
from pathlib import Path
from typing import Any

from .store import add_frame


def _timestamp(value: str) -> datetime:
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        result = datetime.combine(datetime(2000, 1, 1).date(), time.fromisoformat(value))
    if result.tzinfo is None:
        result = result.replace(tzinfo=timezone.utc)
    return result.astimezone(timezone.utc)


def load_scenarios(path: str | Path) -> dict[str, dict[str, Any]]:
    """Load scenarios by ID and attach the latest telemetry at/before each frame.

    Input frame and telemetry order is arbitrary. Telemetry is never taken from
    the future; a frame with no prior sample keeps telemetry as None.
    """
    payload = json.loads(Path(path).read_text())
    scenarios = payload.get("scenarios")
    if not isinstance(scenarios, list):
        raise ValueError("scenario file must contain a scenarios list")
    indexed: dict[str, dict[str, Any]] = {}
    for scenario in scenarios:
        scenario_id = scenario.get("scenario_id")
        if not scenario_id or scenario_id in indexed:
            raise ValueError(f"missing or duplicate scenario_id: {scenario_id!r}")
        frames = scenario.get("frames", [])
        telemetry = sorted(scenario.get("telemetry", []), key=lambda item: _timestamp(item["timestamp"]))
        joined_frames = []
        for frame in sorted(frames, key=lambda item: (_timestamp(item["timestamp"]), item["frame_id"])):
            frame_time = _timestamp(frame["timestamp"])
            prior = [sample for sample in telemetry if _timestamp(sample["timestamp"]) <= frame_time]
            joined_frames.append({**frame, "telemetry": dict(prior[-1]) if prior else None})
        indexed[scenario_id] = {**scenario, "frames": joined_frames}
    return indexed


def ingest_scenario(db, scenario: dict[str, Any]) -> list[dict[str, Any]]:
    """Insert scenario frames into SQLite and return the normalized records."""
    records = []
    for frame in scenario["frames"]:
        telemetry = frame.get("telemetry")
        if telemetry is not None:
            telemetry = {k: v for k, v in telemetry.items() if k != "timestamp"}
        add_frame(
            db,
            frame_id=frame["frame_id"],
            timestamp=frame["timestamp"],
            zone=frame.get("zone"),
            description=frame.get("description", ""),
            telemetry=telemetry,
            source="annotated_scenario",
            detections=frame.get("detections", []),
        )
        records.append({**frame, "telemetry": telemetry, "source": "annotated_scenario"})
    return records


def full_day_timeline(scenarios: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Combine annotated scenarios into one chronological, cross-event day."""
    frames = []
    for scenario_id, scenario in scenarios.items():
        for frame in scenario.get("frames", []):
            frames.append({**frame, "origin_scenario": scenario_id})
    frames.sort(key=lambda item: (_timestamp(item["timestamp"]), item["frame_id"]))
    return {
        "scenario_id": "full_day",
        "title": "Full-day timeline",
        "description": "All annotated demo events joined into one chronological timeline.",
        "frames": frames,
    }
