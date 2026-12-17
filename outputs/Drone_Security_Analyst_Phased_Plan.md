# Drone Security Analyst Agent: phased work plan

## Source boundary

- **Assignment requirements:** working prototype that processes simulated telemetry and video frames; logs objects/events with context; raises rule based security/safety alerts; indexes frames for time/object queries; feature spec, architecture, tests, AI generated component, deployed link, report and voiced walkthrough.
- **Planning PDF suggestions:** SQLite, Streamlit, text scenarios plus some real footage, one sample frame every two seconds, property memory, a try-it mode, and the listed alert thresholds/test scenarios. These are proposals to challenge and adapt, not extra instructions from the user or immutable requirements.
- **Safety and scope choices:** no flight control, face recognition or license plate recognition. Alerts are explainable and deterministic; model output is evidence/description, not authority to trigger unsafe action.

## Phases

| Phase | Goal | Checkpoint |
|---|---|---|
| 1. Scope and foundation | Rewrite the feature spec; document architecture/assumptions; define normalized records and SQLite frame/event index with time, object and zone queries. | Schema and queries work; scope and first decisions are recorded. |
| 2. Deterministic rules | Implement visits, telemetry checks and alert rules; cover assignment scenarios including low-confidence review, missing/out-of-order telemetry. | Rule scenarios produce explainable expected results. |
| 3. Perception and inputs | Add repeatable text scenarios and, if suitable/licensed footage is available, sampled real frames; define a structured perception boundary and fallback. | Frames have evidence-backed structured descriptions; demo survives model/API failure. |
| 4. Analyst experience | Build dashboard, frame search, alerts, summaries, follow-up questions and try-it mode. | A reviewer can explore the result without setup knowledge. |
| 5. Evaluation and deployment | Measure labelled-frame quality, scenario precision/recall, latency/cost; deploy and confirm public access. | Live app works from a logged-out session. |
| 6. Report and walkthrough | Write results, failures, design/scaling decisions and AI usage; prepare a 5–8 minute voiced demo. | Three submission links are ready and viewable. |

## Working sequence

Proceed one phase at a time. At each checkpoint, summarize what changed, what was checked, and remaining risks before moving on. The assignment says the deadline is two days after receipt; confirm the actual deadline from the assignment email. Prioritize a working, explainable core over extra clips and visual polish if time is tight.

## Phase status

- **Phase 1 foundation complete:** feature spec, architecture, assumptions, decision log and SQLite frame/detection index with time/object/zone filters.
- **Phase 2 complete:** deterministic visits and R1-R7 rules; confidence review; evidence-linked alerts.
- **Phase 3 complete:** seven annotated scenarios, timestamp-joined telemetry and a combined chronological full-day timeline.
- **Phase 4 implementation complete:** dashboard with one-sentence timeline summary, telemetry-aware search, alert explanations/actions, review queue, and an LLM analyst with read-only search/list/count tools. Alerts remain rule-owned. The dashboard falls back to basic answers when credentials or model calls fail.
- **Phase 5 controlled evaluation complete:** 33 pytest cases pass, and the regression evaluator matched 7/7 hand-authored scenarios. Browser checks covered all scenario views, full-day, empty search, route errors and four read-only question cases. This does not establish real-world vision accuracy or live-model behavior.
- **Phase 6 local assets ready:** the report PDF, audit and walkthrough script are present. The PDF has no Drive share URL, and the script has not been recorded in the user's voice.
- **Deployment prepared, not launched:** Dockerfile build context is restricted and `render.yaml` targets Render's paid always-on plan. No public service exists; Render login/source-repository access, cost approval, a rotated credited API key and live verification remain.

**Public-use controls:** API requests are limited per client IP; analyst calls have separate question limits, an 8 KiB body cap, 1,200 character question cap, four tool calls maximum, 12-second request timeout and 22-second end-to-end deadline. A production host should add edge rate limiting because in-process counters reset on restart.

**Credentialed API test attempted:** the supplied key authenticated, but the real Responses API smoke call returned HTTP 429 `credit_balance_exhausted`. The app fell back safely; a model answer was not verified. The current process has no OPENAI_API_KEY and OPENAI_MODEL is unset. Rotate the key exposed in chat, add API credits, configure the replacement only in the host secret manager, and rerun `python3 -m drone_analyst.real_api_check`.

**Perception limit:** the demo uses manually structured text descriptions, not a vision model. No real video perception quality has been evaluated.

**Next:** rotate the exposed key, enable API credits, approve the $7/month Render Starter service, connect the private source repository, enter both OpenAI values in Render's secret prompts, deploy, and rerun the live checks. Then upload/share the report and record the voiced walkthrough.
