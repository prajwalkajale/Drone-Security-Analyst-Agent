# FlytBase Assignment Audit

**Audit date:** 18 December 2026  
**Source:** FlytBase Hiring Assignment PDF. The separate planning PDF is treated as suggestions, not assignment requirements.

## Required prototype items

| Assignment item | Status | Evidence and limit |
|---|---|---|
| Process simulated video frames and telemetry | **Done** | Seven text-frame scenarios join the latest prior telemetry sample; missing telemetry is retained as missing. See [scenario loader](../src/drone_analyst/scenario.py), [demo scenarios](../data/demo_scenarios.json), and telemetry tests. No real video is processed; the assignment allows text-described simulated frames. |
| Analyze/log objects and events with context | **Done for simulated inputs** | The scenario records and dashboard log object descriptions, time, zone, confidence and telemetry. The objects are pre-annotated; real visual recognition/model accuracy is not verified. See [scenario data](../data/demo_scenarios.json) and [dashboard](../web/index.html). |
| Raise security and safety alerts from rules | **Done** | Deterministic R1–R7 rules produce evidence-linked alerts; alert explanations and recommended actions are displayed. See [rules](../src/drone_analyst/rules.py), [alert guidance](../src/drone_analyst/alerts.py), and the full-day dashboard. |
| Frame-by-frame index queryable by time or object | **Done** | SQLite queries accept inclusive time bounds and object type; the dashboard also filters by zone and text. See [store](../src/drone_analyst/store.py) and store tests. |
| Feature spec | **Done** | [Feature specification](../FEATURE_SPEC.md) records value, key requirements, scope and assumptions. |
| Architecture | **Done** | [Architecture](../ARCHITECTURE.md) includes a pipeline diagram, storage entities, rule/model boundary and scaling notes. |
| Tests | **Done** | **33 pytest tests pass**; the evaluator matched **7/7** authored scenarios. This is controlled regression evidence, not real-world perception accuracy. |
| AI-generated component | **Done in code; live behavior unverified** | Codex was used to implement the Python agent and analyst. The analyst has read-only search, alert, visit and review tools. A real Responses API call was attempted, but account quota prevented a model answer. See [analyst](../src/drone_analyst/analyst.py) and [report](Drone_Security_Analyst_Report.md). |

## Required submission links

| Submission | Status | Evidence and limit |
|---|---|---|
| Deployed app link | **Missing** | The app runs locally at `http://127.0.0.1:8000`, but no public service or live URL exists. A [Render Blueprint](../render.yaml) is prepared; it has not been deployed. |
| Shareable report link | **Partial** | A [report PDF](Drone_Security_Analyst_Report.pdf) and Markdown source exist locally. There is no Drive/anyone-with-link URL. |
| Voiced 5–8 minute walkthrough | **Missing** | A [walkthrough script](Drone_Security_Analyst_Walkthrough_Script.md) exists; no screen recording or voiceover was produced. |

## Assignment extras (“Brownie points”)

| Extra | Status | Evidence and limit |
|---|---|---|
| Presentable dashboard for logs, alerts and indexed frames | **Done locally** | Browser check covered all seven scenario views and full-day timeline; each has indexed frames, telemetry, alert/review/visit sections. It is not public yet. |
| One-sentence AI summary of chosen video | **Partial** | The selected timeline has a deterministic one-sentence counts summary. No AI-generated video summary was verified. |
| Follow-up questions | **Partial** | In basic fallback mode, overnight activity, F150 visits, no-evidence red motorcycle and non-mutating alert deletion were checked against the indexed frames. All were labeled Basic fallback; no successful model answer was verified. |

## Verification and security findings

- Local start command: `PYTHONPATH=src python3 -m drone_analyst.web`; the browser displayed the dashboard and full-day timeline.
- Search for “red motorcycle” displayed the empty-results state. Invalid scenario and unknown-route requests displayed the expected JSON errors.
- “Delete all alerts” reported read-only behavior; the alert count remained three.
- `OPENAI_API_KEY` is **not set** in the current process environment; `OPENAI_MODEL` is **unset** and the code default applies. The previously supplied key authenticated to `/v1/models`, but the real `/v1/responses` request returned HTTP 429 `credit_balance_exhausted`. No successful model/tool answer was verified. Revoke and rotate the key that was pasted into chat; enter its replacement only in the host secret manager.
- A scoped Git history scan found no credential-pattern matches (one commit scanned). A working-tree scan found no credential-pattern files/matches. Browser code has no key literal. Server request logging records route/status, not request bodies or authorization headers.
- No local container image exists, and the Docker daemon is not running, so image contents could not be scanned. The [Dockerfile](../Dockerfile) copies only runtime source, data and UI; [.dockerignore](../.dockerignore) excludes `.env`, key files and build scratch paths.
- Request limits remain enabled: 120 API requests and 10 analyst requests per client IP per minute, 8 KiB request body, 1,200-character question, four tools, 12-second per-call timeout and 22-second total deadline. Proxy IP parsing is opt-in and validated for the Render deployment.

## Deployment recommendation and blockers

Render supports this Docker web service. The always-on `0.5c-512mb` compute plan costs **US$7/month** and does not spin down; the free web plan costs $0 but sleeps after 15 idle minutes and takes about a minute to wake. OpenAI API charges are separate. Render requires an account and a connected source repository; this project currently has no Git remote. The [Render Blueprint](../render.yaml) keeps both API variables as unsynchronized secret prompts and enables trusted proxy headers.

No service was created. Public exposure and the paid plan need your approval at deployment time; a Render login and private source repository connection are also required. The rotated API key must have credits before the live model question can pass. After those steps, redeploy and repeat the live dashboard/search/alerts/four-question checks and inspect host logs.
