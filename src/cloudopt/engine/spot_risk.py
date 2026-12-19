"""Deterministic Spot workload eligibility scoring."""

from cloudopt.models import SpotRiskScore


def score_spot_risk(
    instances: list[dict[str, float | str | bool]],
) -> list[SpotRiskScore]:
    """Score workloads using interruption history and workload resilience."""
    scores: list[SpotRiskScore] = []
    for instance in instances:
        interruption_rate = max(0.0, min(100.0, float(instance.get("interruption_rate_pct", 0.0))))
        is_stateless = bool(instance.get("is_stateless", False))
        fault_tolerant = bool(instance.get("fault_tolerant", False))
        risk = interruption_rate * 0.7
        risk += 0.0 if is_stateless else 35.0
        risk -= 20.0 if fault_tolerant else 0.0
        risk_score = round(max(0.0, min(100.0, risk)), 2)
        eligible = risk_score <= 45.0 and is_stateless
        if eligible:
            recommendation = "Spot eligible; use a diversified instance pool and interruption handling."
            savings = 65.0
        elif not is_stateless:
            recommendation = "Keep on On-Demand; this stateful workload is not marked stateless."
            savings = 0.0
        else:
            recommendation = "Keep on On-Demand; interruption risk exceeds the eligibility threshold."
            savings = 0.0
        scores.append(SpotRiskScore(
            resource_id=str(instance.get("resource_id", "unknown")),
            instance_type=str(instance.get("instance_type", "unknown")),
            interruption_rate_pct=interruption_rate,
            risk_score=risk_score,
            spot_eligible=eligible,
            estimated_spot_savings_pct=savings,
            recommendation=recommendation,
        ))
    return scores
