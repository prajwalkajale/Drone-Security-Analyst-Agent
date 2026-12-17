"""SQLite frame and detection index for the prototype."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Iterable


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS frames (
    frame_id TEXT PRIMARY KEY,
    timestamp TEXT NOT NULL,
    zone TEXT,
    description TEXT NOT NULL DEFAULT '',
    telemetry_json TEXT,
    source TEXT NOT NULL DEFAULT 'simulated'
);
CREATE INDEX IF NOT EXISTS idx_frames_timestamp ON frames(timestamp);
CREATE INDEX IF NOT EXISTS idx_frames_zone_timestamp ON frames(zone, timestamp);
CREATE TABLE IF NOT EXISTS detections (
    detection_id INTEGER PRIMARY KEY AUTOINCREMENT,
    frame_id TEXT NOT NULL REFERENCES frames(frame_id) ON DELETE CASCADE,
    object_type TEXT NOT NULL,
    attributes_json TEXT NOT NULL DEFAULT '{}',
    action TEXT,
    confidence REAL CHECK(confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    description TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_detections_object ON detections(object_type, frame_id);
"""


def connect(database: str | Path = ":memory:") -> sqlite3.Connection:
    """Open a SQLite database and ensure the prototype schema exists."""
    if str(database) != ":memory:":
        Path(database).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(database))
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    return db


def add_frame(
    db: sqlite3.Connection,
    *,
    frame_id: str,
    timestamp: str,
    zone: str | None = None,
    description: str = "",
    telemetry: dict[str, Any] | None = None,
    source: str = "simulated",
    detections: Iterable[dict[str, Any]] = (),
) -> None:
    """Insert one frame and its detections atomically.

    Timestamps should be ISO-8601 strings in one normalized timezone (UTC is
    recommended), which preserves chronological ordering in range queries.
    Telemetry may be absent; missing values are kept as NULL rather than
    fabricated.
    """
    with db:
        db.execute(
            """INSERT INTO frames(frame_id, timestamp, zone, description,
                                  telemetry_json, source)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (frame_id, timestamp, zone, description,
             json.dumps(telemetry) if telemetry is not None else None, source),
        )
        for item in detections:
            confidence = item.get("confidence")
            if confidence is not None and not 0 <= float(confidence) <= 1:
                raise ValueError("confidence must be between 0 and 1")
            db.execute(
                """INSERT INTO detections(frame_id, object_type, attributes_json,
                                          action, confidence, description)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (frame_id, item["object_type"],
                 json.dumps(item.get("attributes", {})), item.get("action"),
                 confidence, item.get("description", "")),
            )


def query_frames(
    db: sqlite3.Connection,
    *,
    start: str | None = None,
    end: str | None = None,
    object_type: str | None = None,
    zone: str | None = None,
) -> list[dict[str, Any]]:
    """Return indexed frames matching inclusive time bounds and filters."""
    clauses: list[str] = []
    params: list[Any] = []
    if start is not None:
        clauses.append("f.timestamp >= ?")
        params.append(start)
    if end is not None:
        clauses.append("f.timestamp <= ?")
        params.append(end)
    if zone is not None:
        clauses.append("f.zone = ?")
        params.append(zone)
    if object_type is not None:
        clauses.append("EXISTS (SELECT 1 FROM detections d WHERE d.frame_id=f.frame_id AND d.object_type=?)")
        params.append(object_type)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    rows = db.execute(
        "SELECT f.* FROM frames f" + where + " ORDER BY f.timestamp, f.frame_id",
        params,
    ).fetchall()
    results = []
    for row in rows:
        record = dict(row)
        record["telemetry"] = json.loads(record.pop("telemetry_json")) if record["telemetry_json"] else None
        record["detections"] = [
            {**dict(d), "attributes": json.loads(d["attributes_json"])}
            for d in db.execute(
                "SELECT * FROM detections WHERE frame_id=? ORDER BY detection_id",
                (record["frame_id"],),
            ).fetchall()
        ]
        for detection in record["detections"]:
            detection.pop("attributes_json")
        results.append(record)
    return results
