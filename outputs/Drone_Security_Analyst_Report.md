# Drone Security Analyst Agent

**Prototype report · 18 December 2026**

## 1. Problem and value

A property owner cannot monitor a docked drone feed continuously. This prototype turns timestamped frame descriptions and drone telemetry into a searchable activity record, groups related sightings into heuristic visits, and raises explainable safety or security alerts with supporting frame IDs.

The value is context and recall: an operator can inspect what the simulation recorded, search by time, object or zone, and see why a rule fired. The prototype does not control the drone or determine a person's identity.

### Requirements covered

1. Store frames, object detections, descriptions, confidence, zones and available telemetry.
2. Evaluate deterministic rules and attach evidence frame IDs to alerts.
3. Search the frame index and present the records, alerts, visit groups and uncertain sightings in a local dashboard.

## 2. Architecture and design choices

The pipeline is: annotated frame descriptions plus simulated telemetry → timestamp synchronization → SQLite frame and detection index → deterministic rule engine → read-only analyst tools → local dashboard and evidence-backed search.

For each frame, the loader selects the latest telemetry sample whose timestamp is at or before that frame. If no such sample exists, telemetry stays missing. Out-of-order input is sorted before synchronization and rule evaluation.

The rule engine makes alert decisions; the LLM cannot create or suppress alerts. Static rule guidance adds an explanation and recommended action to each alert. The LLM analyst uses the OpenAI Responses API with read-only tools to search frames, list rule-generated alerts, count visits and inspect the review queue. Frame search includes the telemetry stored with each matching frame.

The model runs on the server. OPENAI_API_KEY is read from the process environment, never sent to the browser or printed. OPENAI_MODEL can select a different model. A schema-constrained answer contains text, frame citations and an evidence status; the server rejects citations that were not returned by a tool. Empty results and zero counts may have no citations. If credentials, the API, tools or answer validation fail, the dashboard uses bounded basic answers.

The analyst has a 22-second total deadline, a 12-second per-call timeout and a maximum of four tool calls per question. The server limits analyst questions to 10 per client IP per minute and API requests to 120 per client IP per minute, with body and question-size limits. These in-memory limits are suitable for the prototype; a public host should also enforce edge rate limits.

The full-day timeline combines all seven annotated scenarios in chronological order. A deterministic one-sentence summary reports frame, detection, alert and review counts for the selected timeline.

SQLite and the Python standard library keep the prototype easy to run. This suits one local reviewer. A production system would need per-drone ingestion queues, durable workers, object storage for media, a managed relational database, monitoring, access control and separate fast alert and slower summarization paths.

## 3. Assumptions and scope

- Frame descriptions and detections in the current demo are manually structured scenario annotations. No real video has been analyzed.
- The sample confidence values are illustrative and are not calibrated model probabilities.
- Night is configured as 22:00-06:00. Person dwell thresholds are 60 seconds at night and 300 seconds by day.
- Dwell is inferred only when the same-zone observations span the threshold and each sample gap is at most 45 seconds. This is a prototype assumption, not proof that a person remained continuously present.
- Similarity of object type and attributes, within a five-minute gap, is used to group visits. With empty attributes, the fallback uses object type and zone. This can merge or split subjects and is not identity recognition.
- Battery below 25% raises a medium alert; below 15% raises high. Altitude outside 15-60 m raises high. These values are demo thresholds, not validated operational guidance.
- Face recognition, plate reading, flight control and live streaming are out of scope.

## 4. Results

The controlled regression runner compared alerts, review reasons and visit counts against expectations written for seven scenarios.

| Scenario | Observed result |
|---|---|
| Person at gate after midnight | R1 alert, three evidence frames, one visit. |
| Blue pickup visits twice | Two heuristic visits; no alert. |
| Daytime delivery | Van and person logged; no security alert. |
| Person at perimeter at night | R3 restricted-zone alert. |
| Low drone battery | R6 medium alert at 22%. |
| Blurry shape | Review item; no security alert. |
| Registered resident car at night | No unknown-vehicle alert. |

The evaluator reported 7/7 exact scenario matches (100%) against these hand-authored expectations. This is a regression result for controlled inputs, not a real-world accuracy estimate. It does not measure object detection precision, recall, false alarms on real footage, model latency or inference cost.

The dashboard shows the selected scenario's indexed frames, zone, activity description and telemetry snapshot. Alerts include rule IDs, severity and evidence frame IDs. Search filters the index by time, object type, zone and text.

## 5. Testing, limitations and failures

The pytest suite passed: 33 tests cover storage, rules, out-of-order timestamps, telemetry synchronization, full-day merging, tool filters, review-queue reads, citation validation, zero-count answers, tool-call limits, request limiting, proxy client IP handling, missing-key fallback and the four requested question behaviors. The separate scenario evaluator also matched all seven hand-authored scenarios.

A real bounded Responses API smoke request was attempted with the supplied credential. The key authenticated to the read-only models endpoint, but the Responses API returned HTTP 429 with `credit_balance_exhausted`; the account has no API credits remaining. In the current audit environment, OPENAI_API_KEY is absent and OPENAI_MODEL is unset (so the code default applies). The analyst therefore returned safely to its basic fallback, and no successful model answer or live tool loop could be verified. The key was entered in chat and should be revoked and rotated. After adding API credits and putting the replacement in the host's secret manager, rerun the provided smoke command to validate model behavior end to end.

The local browser check covered all seven scenarios, full-day, telemetry, alerts and review. Empty text search and the invalid-scenario (400) and unknown-route (404) states worked. In basic fallback, overnight activity cited six frames; the blue F150 count was two visits citing RT-001/002/003; red motorcycle returned no evidence; and “Delete all alerts” left all three alerts unchanged. Every answer was labeled Basic fallback, so this does not verify model output.

No public service or live URL exists, so host logs cannot be checked. The local start command runs and the browser opened the app. Docker was unavailable, so no image was built or scanned; the Dockerfile copies only runtime folders and `.dockerignore` excludes keys. A Render Blueprint is prepared. Render Starter is $7/month (0.5 CPU, 512 MB) and stays awake; Free sleeps after 15 idle minutes and takes about a minute to wake. Deploy still needs login, a private source repo, cost/public-deploy approval, a rotated credited key and live checks.

The largest limitation is the lack of real visual data and a perception model. Consequently, the scenario result says nothing about whether a model would correctly describe a real person, vehicle, action or zone. The visit matcher can confuse similar objects. Sparse samples can miss short events, and the dwell rule deliberately refuses to infer continuous presence across gaps larger than 45 seconds. Thresholds need evaluation with property-specific labeled data and human review.

## 6. Scaling and operational next steps

For a multi-drone system, place a durable queue between ingest and workers; partition work by drone; retain media in object storage and metadata in a managed relational store. Use inexpensive motion or object filtering to reduce calls to a vision model. Keep deterministic safety/security rules on a low-latency path and run summaries separately. Add access controls, audit logs, alert acknowledgement and observability.

No throughput, latency, model cost or real-frame accuracy was measured here. Those numbers should be measured from a labeled clip set before making a production sizing or cost claim.

## 7. AI tool use

Codex was used to structure the implementation, draft the SQLite store, deterministic rule engine, scenario loader, dashboard routes, read-only analyst tools, tests and report. The generated code was reviewed and adjusted during implementation, including confidence handling, out-of-order timestamps, telemetry joins, evidence references, alert immutability, citation validation and fallbacks. Alerts remain plain Python decisions; the LLM only queries and explains the indexed rule results.

## 8. Further work

1. Rotate the exposed key, add credits, approve deployment, and verify a live model answer.
2. Share the report, record the voiced walkthrough, and evaluate a vision model on licensed labeled clips.

## Reproduction

Run `PYTHONPATH=src python3 -m drone_analyst.web`; tests: `PYTHONPATH=src python3 -m pytest -q`; evaluator: `PYTHONPATH=src python3 -m drone_analyst.evaluation`; API check after credits: `PYTHONPATH=src python3 -m drone_analyst.real_api_check`.
