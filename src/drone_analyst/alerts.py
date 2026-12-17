"""Rule-owned alert explanation and response guidance."""

from __future__ import annotations

from typing import Any, Iterable


ALERT_GUIDANCE = {
    "R1": {
        "explanation": "A person was observed in one zone at night for the configured dwell period, with no observation gap above the continuity limit.",
        "recommended_action": "Review the cited frames and follow the property's established night-security procedure; verify through an authorized channel before dispatching staff.",
    },
    "R2": {
        "explanation": "A person was observed in one zone during daytime for the configured dwell period.",
        "recommended_action": "Review the cited frames and check whether the activity matches an expected visit or work order.",
    },
    "R3": {
        "explanation": "A person was detected in a restricted zone during nighttime hours.",
        "recommended_action": "Review the cited frame promptly and follow the property's approved restricted-area response procedure.",
    },
    "R4": {
        "explanation": "A vehicle without a registered-resident or known-vehicle attribute was observed at night.",
        "recommended_action": "Review the cited frames and check the property's visitor or vehicle register before escalating.",
    },
    "R5": {
        "explanation": "The same heuristic vehicle group reached its third visit in the selected day.",
        "recommended_action": "Review the visit's frames and confirm whether repeated access is expected.",
    },
    "R6": {
        "explanation": "The drone battery is below the configured warning threshold.",
        "recommended_action": "Check the drone's operational status and follow the dock or charging procedure before the next mission.",
    },
    "R7": {
        "explanation": "The reported altitude is outside the configured prototype range.",
        "recommended_action": "Verify the telemetry reading and have an authorized operator review the flight profile; this prototype does not issue flight commands.",
    },
}


def enrich_alerts(alerts: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Add static guidance without changing the alert decision or evidence."""
    enriched = []
    for alert in alerts:
        guidance = ALERT_GUIDANCE.get(alert["rule_id"], {
            "explanation": "A configured rule condition was met.",
            "recommended_action": "Review the cited evidence and follow the property's approved procedure.",
        })
        enriched.append({**alert, **guidance})
    return enriched
