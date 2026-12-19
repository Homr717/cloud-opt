"""Ordinary least squares daily cost forecasting."""

from math import sqrt
from statistics import fmean

from cloudopt.models import ForecastPoint, ForecastResult


def forecast_daily_cost(
    daily_costs: list[float], horizon_days: int = 30
) -> ForecastResult:
    """Fit a linear trend and return a simple 95% prediction band."""
    if len(daily_costs) < 3:
        raise ValueError("At least 3 daily cost data points are required.")
    if horizon_days < 1:
        raise ValueError("horizon_days must be at least 1.")

    count = len(daily_costs)
    x_values = list(range(count))
    x_mean = fmean(x_values)
    y_mean = fmean(daily_costs)
    denominator = sum((x - x_mean) ** 2 for x in x_values)
    slope = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_values, daily_costs)) / denominator
    intercept = y_mean - slope * x_mean
    residuals = [actual - (intercept + slope * x) for x, actual in zip(x_values, daily_costs)]
    residual_std_error = sqrt(sum(residual**2 for residual in residuals) / (count - 2))
    margin = 1.96 * residual_std_error

    points: list[ForecastPoint] = []
    for day in range(1, horizon_days + 1):
        predicted = intercept + slope * (count - 1 + day)
        points.append(ForecastPoint(
            day=day,
            predicted_daily_usd=predicted,
            lower_bound_usd=max(0.0, predicted - margin),
            upper_bound_usd=predicted + margin,
        ))
    projected_total = round(sum(point.predicted_daily_usd for point in points), 2)
    return ForecastResult(
        horizon_days=horizon_days,
        historical_avg_daily_usd=y_mean,
        slope_usd_per_day=slope,
        projected_30d_total_usd=projected_total,
        points=points,
    )
