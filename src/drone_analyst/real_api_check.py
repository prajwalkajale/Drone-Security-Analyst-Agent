"""Make one bounded real Responses API call after OPENAI_API_KEY is configured."""

from __future__ import annotations

import json
import os
from pathlib import Path

from .analyst import AnalystError, AnalystTools, run_analyst
from .scenario import full_day_timeline, ingest_scenario, load_scenarios
from .store import connect


def main() -> None:
    if not os.environ.get("OPENAI_API_KEY"):
        print("OPENAI_API_KEY is not set. Configure it in the server environment, then run this command again.")
        raise SystemExit(2)
    root = Path(__file__).resolve().parents[2]
    scenarios = load_scenarios(root / "data" / "demo_scenarios.json")
    timeline = full_day_timeline(scenarios)
    db = connect()
    try:
        frames = ingest_scenario(db, timeline)
        tools = AnalystTools(db, frames)
        result = run_analyst(
            "How many items are in the review queue? Cite their frame IDs if there are any.",
            tools,
            max_tool_calls=2,
        )
        print(json.dumps({
            "mode": result["mode"],
            "model": result.get("model"),
            "answer": result["answer"],
            "citations": result["citations"],
            "tools_called": result["tools_called"],
        }, indent=2))
    except AnalystError as exc:
        print("The real API check failed safely; no answer was returned. Reason:", exc.code)
        raise SystemExit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
