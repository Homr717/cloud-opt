"""Lightweight, deterministic cost intelligence algorithms."""

from cloudopt.engine.anomaly_detection import detect_cost_anomalies
from cloudopt.engine.forecasting import forecast_daily_cost
from cloudopt.engine.mock_data import generate_mock_metrics
from cloudopt.engine.right_sizing import recommend_right_sizing
from cloudopt.engine.spot_risk import score_spot_risk

__all__ = [
    "recommend_right_sizing",
    "forecast_daily_cost",
    "detect_cost_anomalies",
    "score_spot_risk",
    "generate_mock_metrics",
]
