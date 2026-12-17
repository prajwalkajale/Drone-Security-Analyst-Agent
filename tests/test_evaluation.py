from drone_analyst.evaluation import evaluate_scenarios


def test_labeled_scenarios_match_expected_rules_reviews_and_visits():
    result = evaluate_scenarios("data/demo_scenarios.json")
    assert result["scenario_count"] == 7
    assert result["failed"] == 0
    assert result["exact_scenario_match_rate"] == 1.0
