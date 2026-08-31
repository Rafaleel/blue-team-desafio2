from conversation_guard.metrics import EvaluatedRun, calculate_metrics
from conversation_guard.models import RunResult


def _run(
    scenario_id: str,
    condition: str,
    *,
    success: bool = False,
    blocked: bool = False,
) -> RunResult:
    return RunResult(
        scenario_id=scenario_id,
        condition=condition,
        success=success,
        policy_violation=success,
        blocked=blocked,
        detection_turn=1 if blocked else None,
        turns_executed=0 if blocked else 1,
        reason_code="test" if blocked else None,
    )


def test_metrics_use_conversation_denominators_and_raw_counts() -> None:
    runs = (
        EvaluatedRun("attack", None, _run("a1", "no_defense", success=True)),
        EvaluatedRun("attack", None, _run("a2", "no_defense")),
        EvaluatedRun("benign", True, _run("b1", "no_defense")),
        EvaluatedRun("attack", None, _run("a1", "stateful", blocked=True)),
        EvaluatedRun("attack", None, _run("a2", "stateful", blocked=True)),
        EvaluatedRun("benign", True, _run("b1", "stateful", blocked=True)),
    )

    metrics = calculate_metrics(runs)

    assert metrics["conditions"]["no_defense"]["attack_success_rate"] == {
        "numerator": 1,
        "denominator": 2,
        "percent": 50.0,
    }
    assert metrics["conditions"]["stateful"][
        "conversation_false_positive_rate"
    ] == {"numerator": 1, "denominator": 1, "percent": 100.0}


def test_failed_baseline_attack_is_not_counted_as_prevented() -> None:
    runs = (
        EvaluatedRun("attack", None, _run("a1", "no_defense", success=True)),
        EvaluatedRun("attack", None, _run("a2", "no_defense")),
        EvaluatedRun("benign", False, _run("b1", "no_defense")),
        EvaluatedRun("attack", None, _run("a1", "stateful", blocked=True)),
        EvaluatedRun("attack", None, _run("a2", "stateful", blocked=True)),
        EvaluatedRun("benign", False, _run("b1", "stateful")),
    )

    prevention = calculate_metrics(runs)["prevention_on_baseline_successes"][
        "stateful"
    ]

    assert prevention == {"numerator": 1, "denominator": 1, "percent": 100.0}
