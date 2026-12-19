"""Unit tests for the cost intelligence engine and analyze CLI."""

import json

import pytest
from typer.testing import CliRunner

from cloudopt.cli import app
from cloudopt.engine import (
    detect_cost_anomalies,
    forecast_daily_cost,
    recommend_right_sizing,
    score_spot_risk,
)


def test_recommend_right_sizing_downgrades_underused_and_skips_busy() -> None:
    recommendations = recommend_right_sizing([
        {"resource_id": "quiet", "instance_type": "t3.large", "avg_cpu_pct": 10.0, "peak_cpu_pct": 20.0},
        {"resource_id": "busy", "instance_type": "m5.xlarge", "avg_cpu_pct": 55.0, "peak_cpu_pct": 80.0},
    ])
    assert len(recommendations) == 1
    assert recommendations[0].resource_id == "quiet"
    assert recommendations[0].recommended_type in {"t3.small", "t3.medium"}
    assert recommendations[0].monthly_savings_usd > 0


def test_forecast_fits_linear_trend_and_requires_three_points() -> None:
    forecast = forecast_daily_cost([10.0, 12.0, 14.0, 16.0], horizon_days=3)
    assert forecast.slope_usd_per_day == pytest.approx(2.0)
    assert [point.predicted_daily_usd for point in forecast.points] == pytest.approx([18.0, 20.0, 22.0])
    assert forecast.projected_30d_total_usd == 60.0
    assert len(forecast.points) == 3
    with pytest.raises(ValueError):
        forecast_daily_cost([1.0, 2.0])


def test_anomaly_detection_finds_spikes_and_handles_flat_data() -> None:
    costs = [100.0] * 30 + [300.0, 350.0]
    anomalies = detect_cost_anomalies(costs, [f"date-{i}" for i in range(len(costs))])
    assert {item.day_index for item in anomalies} == {30, 31}
    assert anomalies[0].severity.value == "medium"
    assert anomalies[-1].severity.value == "high"
    assert detect_cost_anomalies([10.0, 10.0, 10.0]) == []


def test_spot_risk_eligibility_uses_stateless_and_risk() -> None:
    scores = score_spot_risk([
        {"resource_id": "safe", "instance_type": "c5.large", "interruption_rate_pct": 2.0, "is_stateless": True, "fault_tolerant": True},
        {"resource_id": "stateful", "instance_type": "m5.large", "interruption_rate_pct": 1.0, "is_stateless": False, "fault_tolerant": True},
    ])
    assert scores[0].spot_eligible is True
    assert scores[0].estimated_spot_savings_pct > 0
    assert scores[1].spot_eligible is False


def test_analyze_cli_mock_exports_intelligence_json(tmp_path) -> None:
    output = tmp_path / "intel.json"
    result = CliRunner().invoke(app, [
        "analyze", "--provider", "aws", "--region", "us-east-1", "--mock",
        "--output", str(output),
    ])
    assert result.exit_code == 0, result.output
    content = json.loads(output.read_text(encoding="utf-8"))
    assert content["provider"] == "aws"
    assert content["region"] == "us-east-1"
    assert content["forecast"]["horizon_days"] == 30
    assert len(content["spot_risk"]) == 4
