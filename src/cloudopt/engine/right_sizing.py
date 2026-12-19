"""Conservative EC2 right-sizing recommendations."""

from cloudopt.models import RightSizingRecommendation

# Approximate monthly on-demand prices; tiers are ordered smallest to largest.
INSTANCE_CATALOG: dict[str, dict[str, float | str | int]] = {
    "t3.micro": {"monthly_usd": 7.49, "tier": 0, "family": "t3", "vcpus": 2},
    "t3.small": {"monthly_usd": 14.98, "tier": 1, "family": "t3", "vcpus": 2},
    "t3.medium": {"monthly_usd": 29.95, "tier": 2, "family": "t3", "vcpus": 2},
    "t3.large": {"monthly_usd": 59.90, "tier": 3, "family": "t3", "vcpus": 2},
    "m5.large": {"monthly_usd": 70.08, "tier": 0, "family": "m5", "vcpus": 2},
    "m5.xlarge": {"monthly_usd": 140.16, "tier": 1, "family": "m5", "vcpus": 4},
    "m5.2xlarge": {"monthly_usd": 280.32, "tier": 2, "family": "m5", "vcpus": 8},
    "c5.large": {"monthly_usd": 62.05, "tier": 0, "family": "c5", "vcpus": 2},
    "c5.xlarge": {"monthly_usd": 124.10, "tier": 1, "family": "c5", "vcpus": 4},
    "c5.2xlarge": {"monthly_usd": 248.20, "tier": 2, "family": "c5", "vcpus": 8},
}
_HEADROOM_FACTOR = 1.3
_MAX_SAFE_PEAK_PCT = 65.0


def recommend_right_sizing(
    instances: list[dict[str, float | str]],
) -> list[RightSizingRecommendation]:
    """Recommend a cheaper same-family tier when CPU headroom permits."""
    recommendations: list[RightSizingRecommendation] = []
    for instance in instances:
        current_type = str(instance.get("instance_type", ""))
        catalog_entry = INSTANCE_CATALOG.get(current_type)
        if catalog_entry is None:
            continue
        avg_cpu = float(instance.get("avg_cpu_pct", 100.0))
        peak_cpu = float(instance.get("peak_cpu_pct", 100.0))
        if avg_cpu >= 25.0 or peak_cpu >= 65.0:
            continue

        current_tier = int(catalog_entry["tier"])
        if current_tier <= 0:
            continue
        desired_steps = 2 if peak_cpu < 30.0 else 1
        family = str(catalog_entry["family"])
        candidates = [
            (name, details)
            for name, details in INSTANCE_CATALOG.items()
            if details["family"] == family
            and int(details["tier"]) < current_tier
            and int(details["tier"]) >= max(0, current_tier - desired_steps)
        ]
        candidates.sort(key=lambda item: int(item[1]["tier"]), reverse=True)
        chosen: tuple[str, dict[str, float | str | int]] | None = None
        for name, details in candidates:
            # Downsizing reduces available vCPU capacity; reserve 30% CPU headroom.
            scaled_peak = peak_cpu * float(catalog_entry["vcpus"]) / float(details["vcpus"])
            if scaled_peak * _HEADROOM_FACTOR < _MAX_SAFE_PEAK_PCT:
                chosen = (name, details)
                break
        if chosen is None:
            continue

        recommended_type, recommended_entry = chosen
        current_price = float(catalog_entry["monthly_usd"])
        recommended_price = float(recommended_entry["monthly_usd"])
        savings = round(current_price - recommended_price, 2)
        if savings <= 0:
            continue
        confidence = "high" if peak_cpu < 40 else "medium" if peak_cpu < 55 else "low"
        recommendations.append(RightSizingRecommendation(
            resource_id=str(instance.get("resource_id", "unknown")),
            current_type=current_type,
            recommended_type=recommended_type,
            avg_cpu_pct=avg_cpu,
            peak_cpu_pct=peak_cpu,
            current_monthly_usd=current_price,
            recommended_monthly_usd=recommended_price,
            monthly_savings_usd=savings,
            confidence=confidence,
            reason=(
                f"Average CPU was {avg_cpu:.1f}% and peak CPU was {peak_cpu:.1f}%; "
                f"the next smaller tier retains 30% peak CPU headroom."
            ),
        ))
    return recommendations
