"""Deterministic inputs for the intelligence engine demo."""


def generate_mock_metrics(
) -> tuple[list[dict[str, float | str]], list[float], list[str], list[dict[str, float | str | bool]]]:
    """Return mock utilization, daily spend, labels, and Spot workload data."""
    instances: list[dict[str, float | str]] = [
        {"resource_id": "i-mock-t3-large", "instance_type": "t3.large", "avg_cpu_pct": 12.0, "peak_cpu_pct": 28.0},
        {"resource_id": "i-mock-m5-xlarge", "instance_type": "m5.xlarge", "avg_cpu_pct": 18.0, "peak_cpu_pct": 42.0},
        {"resource_id": "i-mock-c5-2xlarge", "instance_type": "c5.2xlarge", "avg_cpu_pct": 8.0, "peak_cpu_pct": 20.0},
        {"resource_id": "i-mock-busy", "instance_type": "m5.large", "avg_cpu_pct": 68.0, "peak_cpu_pct": 91.0},
    ]
    daily_costs = [round(100.0 + day * 0.8 + (75.0 if day == 11 else 0.0) + (110.0 if day == 23 else 0.0), 2) for day in range(30)]
    date_labels = [f"day-{day}" for day in range(1, 31)]
    workloads: list[dict[str, float | str | bool]] = [
        {"resource_id": "i-spot-batch", "instance_type": "c5.xlarge", "interruption_rate_pct": 3.0, "is_stateless": True, "fault_tolerant": True},
        {"resource_id": "i-spot-web", "instance_type": "m5.large", "interruption_rate_pct": 8.0, "is_stateless": True, "fault_tolerant": True},
        {"resource_id": "i-spot-database", "instance_type": "m5.xlarge", "interruption_rate_pct": 2.0, "is_stateless": False, "fault_tolerant": False},
        {"resource_id": "i-spot-worker", "instance_type": "t3.medium", "interruption_rate_pct": 35.0, "is_stateless": True, "fault_tolerant": False},
    ]
    return instances, daily_costs, date_labels, workloads
