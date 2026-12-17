# Drone Security Analyst prototype

This prototype uses annotated text-frame scenarios to demonstrate timestamped frame indexing, telemetry synchronization, visit grouping and deterministic alert rules. It does not analyze real video.

## Run locally

    PYTHONPATH=src python3 -m drone_analyst.web

Open http://127.0.0.1:8000. The local dashboard is built with the Python standard library. Select a scenario to inspect frame evidence, telemetry, visits, alerts and uncertain detections. Search supports object type, text, zone and inclusive time bounds.

For a process host, the server reads HOST and PORT environment variables. The Procfile binds to the host-provided port; the Dockerfile exposes port 8000.

## LLM analyst

The LLM analyst uses the OpenAI Responses API from the server process. Set OPENAI_API_KEY in the environment before starting the server. OPENAI_MODEL can override the default model. The key is never sent to the browser or printed by the app. Without the key, or when an API/tool response fails validation, the dashboard uses its basic answer mode.

The analyst is limited to 10 questions per client IP per minute, 120 API requests per client IP per minute, 4 tool calls per question, an 8 KiB request body, 1,200 question characters, a 12-second per-call timeout and a 22-second total question deadline. For a public deployment, add the host's edge rate limiter as well; this in-memory limit resets when the process restarts.

After setting the key in the server environment, make one real, bounded API check with:

    PYTHONPATH=src python3 -m drone_analyst.real_api_check

## Run automated checks

Install the development dependency and run pytest:

    python3 -m pip install -e '.[dev]'
    python3 -m pytest -q

Rule thresholds and identity matching are prototype assumptions. Review FEATURE_SPEC.md, ARCHITECTURE.md and DECISION_LOG.md before interpreting an alert.
