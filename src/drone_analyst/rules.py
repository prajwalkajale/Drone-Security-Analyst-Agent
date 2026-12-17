"""Deterministic visit grouping and explainable prototype alert rules."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timezone
import hashlib
import json
from typing import Any, Iterable


@dataclass(frozen=True)
class RuleConfig:
    night_start: time = time(22, 0)
    night_end: time = time(6, 0)
    night_person_dwell_seconds: int = 60
    day_person_dwell_seconds: int = 300
    visit_gap_seconds: int = 300
    max_dwell_sample_gap_seconds: int = 45
    known_confidence_min: float = 0.5
    battery_warning_percent: float = 25
    battery_critical_percent: float = 15
    min_altitude_m: float = 15
    max_altitude_m: float = 60
    restricted_night_zones: tuple[str, ...] = ("perimeter", "backyard")


def _parse_timestamp(value: str) -> datetime:
    """Parse ISO timestamps, or HH:MM[:SS] using a stable simulated date."""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        parsed = datetime.combine(datetime(2000, 1, 1).date(), time.fromisoformat(value))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _is_night(timestamp: datetime, config: RuleConfig) -> bool:
    clock = timestamp.time().replace(tzinfo=None)
    if config.night_start > config.night_end:
        return clock >= config.night_start or clock < config.night_end
    return config.night_start <= clock < config.night_end


def _canonical_attributes(detection: dict[str, Any]) -> str:
    attrs = detection.get("attributes") or {}
    if detection.get("track_id") is not None:
        attrs = {**attrs, "_track_id": detection["track_id"]}
    return json.dumps(attrs, sort_keys=True, separators=(",", ":"))


def build_visits(
    frames: Iterable[dict[str, Any]], config: RuleConfig = RuleConfig()
) -> list[dict[str, Any]]:
    """Group similar sightings separated by at most the configured gap.

    The fallback identity is object type plus normalized attributes. If
    attributes are empty, zone is added to reduce accidental cross-property
    merging. This is visit memory, not identity recognition.
    """
    sightings: list[dict[str, Any]] = []
    for frame in frames:
        timestamp = _parse_timestamp(frame["timestamp"])
        for detection in frame.get("detections", []):
            attrs_key = _canonical_attributes(detection)
            if attrs_key == "{}":
                attrs_key = json.dumps({"_zone": frame.get("zone")}, sort_keys=True)
            subject = f"{detection['object_type']}:{attrs_key}"
            sightings.append({
                "timestamp": timestamp,
                "frame_id": frame["frame_id"],
                "zone": frame.get("zone"),
                "object_type": detection["object_type"],
                "attributes": detection.get("attributes") or {},
                "confidence": detection.get("confidence"),
                "action": detection.get("action"),
                "description": detection.get("description", ""),
                "telemetry": frame.get("telemetry"),
                "subject": subject,
            })
    sightings.sort(key=lambda s: (s["timestamp"], s["frame_id"]))

    open_visits: dict[str, dict[str, Any]] = {}
    visits: list[dict[str, Any]] = []
    for sighting in sightings:
        prior = open_visits.get(sighting["subject"])
        new_visit = (
            prior is None
            or (sighting["timestamp"] - prior["last_seen"]).total_seconds() > config.visit_gap_seconds
        )
        if new_visit:
            stable = hashlib.sha1(sighting["subject"].encode()).hexdigest()[:8]
            day = sighting["timestamp"].date().isoformat()
            visit = {
                "visit_id": f"V-{day}-{stable}-{len(visits) + 1:03d}",
                "object_type": sighting["object_type"],
                "attributes": sighting["attributes"],
                "first_seen": sighting["timestamp"],
                "last_seen": sighting["timestamp"],
                "zones": [],
                "sightings": [],
            }
            visits.append(visit)
            open_visits[sighting["subject"]] = visit
        else:
            visit = prior
            visit["last_seen"] = sighting["timestamp"]
        if sighting["zone"] not in visit["zones"]:
            visit["zones"].append(sighting["zone"])
        visit["sightings"].append(sighting)

    for visit in visits:
        visit["duration_seconds"] = int((visit["last_seen"] - visit["first_seen"]).total_seconds())
        visit["frame_ids"] = list(dict.fromkeys(s["frame_id"] for s in visit["sightings"]))
        visit["first_seen"] = visit["first_seen"].isoformat().replace("+00:00", "Z")
        visit["last_seen"] = visit["last_seen"].isoformat().replace("+00:00", "Z")
    return visits


def evaluate_rules(
    frames: Iterable[dict[str, Any]], config: RuleConfig = RuleConfig()
) -> dict[str, list[dict[str, Any]]]:
    """Evaluate deterministic alerts and return alerts plus uncertain reviews."""
    ordered = sorted(frames, key=lambda f: (_parse_timestamp(f["timestamp"]), f["frame_id"]))
    visits = build_visits(ordered, config)
    alerts: list[dict[str, Any]] = []
    reviews: list[dict[str, Any]] = []
    emitted: set[tuple[str, str]] = set()

    def emit(rule_id: str, severity: str, message: str, evidence: list[str], key: str) -> None:
        dedupe_key = (rule_id, key)
        if dedupe_key not in emitted:
            emitted.add(dedupe_key)
            alerts.append({"rule_id": rule_id, "severity": severity, "message": message,
                           "evidence_frame_ids": list(dict.fromkeys(evidence))})

    for visit in visits:
        sightings = visit["sightings"]
        object_type = visit["object_type"].lower()
        first = _parse_timestamp(visit["first_seen"])
        night_flags = [_is_night(s["timestamp"], config) for s in sightings]
        same_zone = len({s["zone"] for s in sightings}) == 1 and sightings[0]["zone"] is not None
        gaps = [(b["timestamp"] - a["timestamp"]).total_seconds()
                for a, b in zip(sightings, sightings[1:])]
        continuity_supported = all(gap <= config.max_dwell_sample_gap_seconds for gap in gaps)
        low_confidence = any(
            s["confidence"] is None or s["confidence"] < config.known_confidence_min
            for s in sightings
        )
        if low_confidence:
            reviews.append({"reason": "low_confidence", "message": f"Low-confidence {object_type} sighting needs review.",
                            "visit_id": visit["visit_id"], "evidence_frame_ids": visit["frame_ids"]})
        if object_type == "person":
            if not low_confidence and continuity_supported and same_zone and all(night_flags) and visit["duration_seconds"] >= config.night_person_dwell_seconds:
                emit("R1", "High", f"Person observed at {sightings[0]['zone']} for at least {visit['duration_seconds']} seconds at night.", visit["frame_ids"], visit["visit_id"])
            elif not low_confidence and continuity_supported and same_zone and not any(night_flags) and visit["duration_seconds"] >= config.day_person_dwell_seconds:
                emit("R2", "Low", f"Person observed at {sightings[0]['zone']} for at least {visit['duration_seconds']} seconds during daytime.", visit["frame_ids"], visit["visit_id"])
            night_sightings = [s for s, is_night in zip(sightings, night_flags) if is_night]
            if same_zone and sightings[0]["zone"] in config.restricted_night_zones and night_sightings:
                known_resident = any(s["attributes"].get("known_resident") is True for s in sightings)
                if not known_resident and not low_confidence:
                    emit("R3", "High", f"Person detected in restricted zone {sightings[0]['zone']} at night.", [s["frame_id"] for s in night_sightings], visit["visit_id"])

        if object_type in {"vehicle", "car", "truck", "van"} and not low_confidence:
            known = any(s["attributes"].get("known") is True or s["attributes"].get("registered_resident") is True for s in sightings)
            is_night_vehicle = any(night_flags)
            if is_night_vehicle and not known:
                emit("R4", "Medium", f"Unknown {object_type} observed at night.", visit["frame_ids"], visit["visit_id"])
            if not known:
                day_visits = [v for v in visits if v["object_type"] == visit["object_type"]
                              and v["attributes"] == visit["attributes"]
                              and _parse_timestamp(v["first_seen"]).date() == first.date()]
                if len(day_visits) >= 3:
                    third_visit = sorted(day_visits, key=lambda v: v["first_seen"])[2]
                    if third_visit["visit_id"] == visit["visit_id"]:
                        emit("R5", "Low", f"Unknown {object_type} has reached its third visit today.", visit["frame_ids"], visit["visit_id"])

    for frame in ordered:
        telemetry = frame.get("telemetry") or {}
        battery = telemetry.get("battery_percent", telemetry.get("battery"))
        if battery is not None and float(battery) < config.battery_warning_percent:
            severity = "High" if float(battery) < config.battery_critical_percent else "Medium"
            emit("R6", severity, f"Drone battery is {battery}%.", [frame["frame_id"]], frame["frame_id"])
        altitude = telemetry.get("altitude_m", telemetry.get("altitude"))
        if altitude is not None and not config.min_altitude_m <= float(altitude) <= config.max_altitude_m:
            emit("R7", "High", f"Drone altitude {altitude} m is outside the configured {config.min_altitude_m} to {config.max_altitude_m} m range.", [frame["frame_id"]], frame["frame_id"])

    return {"visits": [{k: v for k, v in visit.items() if k != "sightings"} for visit in visits],
            "alerts": alerts, "reviews": reviews}
