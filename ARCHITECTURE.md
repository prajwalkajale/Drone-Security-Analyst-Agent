# Initial architecture

```text
Simulated/real frame + telemetry
            |
      Timestamp join
            |
  Perception adapter (text scenarios first; optional vision model)
            |
 Structured frame/object/event records
            |
       SQLite index <---- deterministic query tools
            |
     Plain-code rule engine
            |
 Alerts with reason + source frame IDs
            |
 Dashboard / analyst summary and follow-up search
```

The rule engine owns alert decisions so outcomes are repeatable and testable. A language model can describe evidence, summarize a time window, and answer questions by calling bounded database queries; it should not invent events or silently decide whether a rule fired. Persist raw inputs or stable references alongside normalized records so outputs can be audited.

The current visit matcher links same-type sightings with matching attributes when gaps are at most five minutes. With no attributes, it falls back to same type and zone. Dwell alerts additionally require all inter-frame gaps to be at most 45 seconds; that is an explicit prototype assumption, not proof of continuous presence. The current demo scenarios use manually structured text descriptions; they exercise ingestion and reasoning, not image perception quality.

## Initial storage entities

- `frames`: unique frame ID, event time, zone, description, telemetry snapshot and processing metadata.
- `detections`: zero or more typed objects/events per frame, attributes, action and confidence.
- `alerts`: rule ID, severity, explanation, first/last event time and evidence frame IDs (to be added with the rules phase).

SQLite is suitable for a single-user prototype. For scale, partition ingestion by drone, use a durable queue and separate fast alert processing from slower summaries; move metadata to a managed relational store and media to object storage. Estimate throughput and inference cost from measurements before selecting production services.
