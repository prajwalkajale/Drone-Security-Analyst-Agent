# Decision log

| Decision/problem | Choice | Why | Revisit when |
|---|---|---|---|
| Alerting must be auditable | Plain-code rules decide; AI explains and summarizes | Repeatable results with frame evidence | Evaluation shows a rule cannot be expressed safely as deterministic logic |
| First storage/index | SQLite with separate frames and detections | Simple local prototype and queryable evidence | Multi-user or high-ingest deployment is needed |
| Identity across frames | Visit grouping is a heuristic, not identity recognition | Avoid implying reliable identity from appearance | Real labelled evaluation supports a better association method |
| Low confidence | Send to review queue, do not raise a security alert | Avoid claiming uncertainty as fact | Threshold calibration from labelled data |
| Missing confidence | Treat as uncertain and send to review for person detections | Missing confidence cannot justify a confident security claim | Perception adapter defines calibration |
| Dwell from sampled frames | Require same-zone observations spanning the dwell threshold, with no sample gap over 45 seconds | Large gaps leave continuity unclear | Measure actual frame cadence and validate on labelled clips |
| Visit association | Match object type plus normalized attributes within five minutes; empty attributes fall back to type plus zone | Enables repeat-visit demo without claiming identity recognition | Real tracking IDs or evaluation data become available |
