"""Scenario-level regression evaluation for the deterministic prototype."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .rules import evaluate_rules
from .scenario import load_scenarios


def evaluate_scenarios(path: str | Path) -> dict[str, Any]:
    scenarios = load_scenarios(path)
    results = []
    for scenario_id, scenario in scenarios.items():
        result = evaluate_rules(scenario["frames"])
        expected_alerts = sorted(scenario.get("expected_alert_rules", []))
        actual_alerts = sorted({alert["rule_id"] for alert in result["alerts"]})
        expected_reviews = sorted(scenario.get("expected_review_reasons", []))
        actual_reviews = sorted({review["reason"] for review in result["reviews"]})
        expected_visits = scenario.get("expected_visit_count")
        actual_visits = len(result["visits"])
        passed = (
            expected_alerts == actual_alerts
            and expected_reviews == actual_reviews
            and (expected_visits is None or expected_visits == actual_visits)
        )
        results.append({
            "scenario_id": scenario_id,
            "title": scenario["title"],
            "pass": passed,
            "expected_alert_rules": expected_alerts,
            "actual_alert_rules": actual_alerts,
            "expected_review_reasons": expected_reviews,
            "actual_review_reasons": actual_reviews,
            "expected_visits": expected_visits,
            "actual_visits": actual_visits,
        })
    passed_count = sum(1 for result in results if result["pass"])
    return {
        "scenario_count": len(results),
        "passed": passed_count,
        "failed": len(results) - passed_count,
        "exact_scenario_match_rate": passed_count / len(results) if results else 1.0,
        "results": results,
        "interpretation": (
            "Controlled scenario regression only. This measures agreement with "
            "hand-authored expectations; it is not real-world accuracy or a "
            "vision-model evaluation."
        ),
    }


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=root / "data" / "demo_scenarios.json")
    parser.add_argument("--output", type=Path, help="Optional path to save the JSON result.")
    args = parser.parse_args()
    result = evaluate_scenarios(args.input)
    rendered = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n")
    print(rendered)
    if result["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
