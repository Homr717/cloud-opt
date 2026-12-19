"""Simple global z-score cost spike detection."""

from statistics import fmean, pstdev

from cloudopt.models import CostAnomaly, Severity


def detect_cost_anomalies(
    daily_costs: list[float],
    date_labels: list[str] | None = None,
    z_threshold: float = 2.0,
) -> list[CostAnomaly]:
    """Flag positive daily spend spikes relative to the full series."""
    if not daily_costs:
        return []
    average = fmean(daily_costs)
    standard_deviation = pstdev(daily_costs)
    if standard_deviation == 0:
        return []
    anomalies: list[CostAnomaly] = []
    for index, actual in enumerate(daily_costs):
        z_score = (actual - average) / standard_deviation
        if z_score < z_threshold:
            continue
        severity = Severity.HIGH if z_score >= 3.5 else Severity.MEDIUM if z_score >= 2.75 else Severity.LOW
        label = date_labels[index] if date_labels is not None and index < len(date_labels) else f"day-{index + 1}"
        anomalies.append(CostAnomaly(
            day_index=index,
            date_label=label,
            actual_usd=float(actual),
            expected_usd=average,
            z_score=z_score,
            severity=severity,
            reason=f"Spend was {z_score:.2f} standard deviations above the historical mean.",
        ))
    return anomalies
