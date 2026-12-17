# Feature spec: Drone Security Analyst Agent

## User value

A property owner cannot watch a docked drone's feed continuously. The analyst turns frames and telemetry into a searchable record of activity and surfaces a small number of explainable security or safety alerts, with links back to the evidence.

## Key requirements

1. **Record activity:** For each processed frame, retain its timestamp, zone, telemetry context, objects/events, description and confidence. Link recurring sightings into visits where the available attributes support a cautious match.
2. **Alert with evidence:** Evaluate explicit, deterministic rules and show why an alert fired, its severity, and the supporting frame IDs. Low-confidence detections should be reviewable rather than presented as certain.
3. **Search and explain:** Query indexed frames/events by time, object and zone; provide an analyst summary that cites the indexed evidence.

## Scope and assumptions

- Prototype inputs can be simulated telemetry and text-described frames; real imagery is an evaluation enhancement.
- A frame is joined to the latest telemetry sample at or before its timestamp. Missing telemetry remains explicitly missing.
- Same-type, similar-attribute sightings within a short window can represent one visit; this is an imperfect heuristic and may merge or split subjects.
- Initial night/day and dwell thresholds are tunable demo assumptions, not validated security standards.
- Out of scope: flight control, face recognition, license plate reading and live-stream integration.

## Success evidence

- Search returns matching frame evidence by time/object/zone.
- Repeat sightings, benign delivery, night loitering, low-confidence detections and telemetry edge cases have documented expected outcomes.
- A reviewer can see the event, rule explanation and source frames in the app/report/walkthrough.
