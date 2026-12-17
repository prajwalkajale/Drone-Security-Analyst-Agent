import pytest

from drone_analyst.store import add_frame, connect, query_frames


@pytest.fixture
def db():
    connection = connect()
    yield connection
    connection.close()


def test_queries_by_object_zone_and_inclusive_time(db):
    add_frame(db, frame_id="f1", timestamp="2026-12-17T09:00:00Z", zone="gate",
              detections=[{"object_type": "truck", "attributes": {"color": "blue"}}])
    add_frame(db, frame_id="f2", timestamp="2026-12-17T09:01:00Z", zone="garage",
              detections=[{"object_type": "person"}])
    assert [f["frame_id"] for f in query_frames(db, object_type="truck")] == ["f1"]
    assert [f["frame_id"] for f in query_frames(db, zone="garage")] == ["f2"]
    assert [f["frame_id"] for f in query_frames(
        db, start="2026-12-17T09:00:00Z", end="2026-12-17T09:00:00Z"
    )] == ["f1"]


def test_preserves_missing_telemetry_and_detection_context(db):
    add_frame(db, frame_id="f1", timestamp="2026-12-17T09:00:00Z",
              detections=[{"object_type": "vehicle", "action": "entering",
                           "confidence": 0.8, "attributes": {"color": "blue"}}])
    frame = query_frames(db)[0]
    assert frame["telemetry"] is None
    assert frame["detections"][0]["attributes"] == {"color": "blue"}
    assert frame["detections"][0]["action"] == "entering"


def test_rejects_invalid_confidence_atomically(db):
    with pytest.raises(ValueError):
        add_frame(db, frame_id="bad", timestamp="2026-12-17T09:00:00Z",
                  detections=[{"object_type": "person", "confidence": 1.1}])
    assert query_frames(db) == []
