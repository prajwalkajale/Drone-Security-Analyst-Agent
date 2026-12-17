# 7-minute walkthrough script

Use your own voice and adjust the phrasing to match what you actually did. The assignment asks for roughly 80% product demo and 20% process.

## 0:00–0:30 · Problem and prototype

**Show:** Dashboard home and scenario selector.

**Say:** “This prototype explores how a docked drone analyst could turn frame observations and telemetry into a searchable activity record. It demonstrates the reasoning and alert path on annotated scenarios. It is not analyzing live or recorded video yet, so I’ll be clear about what the result does and does not prove.”

## 0:30–1:45 · Frame index and context

**Show:** Select “Blue pickup visits twice”; point to the frame rows, timestamps, zones and telemetry.

**Say:** “Each row is a frame record with a timestamp, zone, description and the telemetry sample available at that time. The loader picks the latest telemetry sample at or before the frame, and leaves the value missing if none exists. Here the blue pickup appears at the gate, moves near the garage, then returns later.”

**Show:** Search for truck, then show its matching frame IDs.

**Say:** “The frame index can be searched by object type, time, zone and text. The event record links back to frame IDs, so an alert or answer can be checked against its evidence.”

## 1:45–3:15 · Alerts and benign activity

**Show:** Select “Person at gate after midnight”; point to R1 and its three evidence frame IDs.

**Say:** “The alert rules are deterministic Python. In this scenario, person observations at the same gate span 70 seconds, with sample gaps under the configured 45-second limit, so R1 fires. That limit is an assumption: a gap longer than 45 seconds does not prove continuous loitering.”

**Show:** Select “Person at perimeter at night”, then “Expected daytime delivery.”

**Say:** “A person in a configured restricted zone at night raises R3 with the triggering frame. The daytime delivery is logged but does not trigger a security alert. The rule path is separate from any language model so it can be repeated and tested.”

## 3:15–4:10 · Full-day context and analyst

**Show:** Select “Full-day timeline”; point to the timeline summary, then ask a question such as “How many visits were recorded, and what happened at the gate?”

**Say:** “The full-day view merges all seven sample scenarios in chronological order, so a follow-up can draw from context across the day. The analyst can search by time, object and zone, list existing alerts, count visits and inspect the review queue. Search results include telemetry. The answer cites frame IDs when evidence exists, and the panel shows which read-only tools ran. A zero count or no evidence does not need a frame citation.”

**Show:** Expand the tools-called section under the answer; point to a cited frame ID.

**Say:** “The language model can only read the index and rule results. It cannot create or suppress alerts. Each alert has a rule explanation and a recommended review action. If the provider call fails or the server has no API key, the dashboard falls back to basic answers.”

## 4:10–5:00 · Review and property memory

**Show:** Select “Blurry shape near garage”, then “Registered resident car arrives.”

**Say:** “The low-confidence shape appears in the review queue instead of becoming a confident security alert. The registered resident vehicle is excluded from the unknown-vehicle night rule. Visit grouping uses attributes and time gaps as a heuristic; it is not identity recognition, and similar subjects can be merged.”

## 5:00–5:40 · Evaluation and safeguards

**Show:** Open the scenario evaluation result or report table.

**Say:** “The regression runner matched all seven hand-authored scenarios, and the pytest suite passes 29 tests. The analyst is bounded to four tool calls per question, a 12-second per-call timeout and a 22-second total deadline. Requests also have per-IP and input-size limits. This is agreement with controlled scenarios, not real-world accuracy. A real provider call still needs the server-side API key, which is not configured in this environment.”

## 5:40–6:20 · Architecture and scale

**Show:** Architecture section of the report.

**Say:** “The current pipeline is annotated frames and telemetry, timestamp synchronization, SQLite indexing, deterministic rules, then the dashboard. For multiple drones, I would add durable per-drone queues, object storage for media and a managed database. I would keep fast alert rules separate from slower summaries and estimate capacity only after measuring representative data.”

## 6:20–7:00 · Process and next steps

**Show:** Decision log, tests, and a coding prompt/terminal/IDE view that reflects your actual process.

**Say:** “I used Codex to draft and revise the store, rules, scenario loader, dashboard, read-only analyst tools and tests. I reviewed assumptions around missing confidence, out-of-order frames and telemetry synchronization. The next steps are to configure the API key on the server and run the real API smoke check, label real footage, evaluate a vision model against those labels, and deploy the app for external review.”

**Before recording:** configure `OPENAI_API_KEY` in the server environment if demonstrating the live model path. Show the actual test run and evaluation output. Use only process screenshots and prompts that are genuinely yours.
