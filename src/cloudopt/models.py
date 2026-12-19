"""Shared data models for cloud audits."""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class CloudProvider(str, Enum):
    AWS = "aws"
    GCP = "gcp"
    AZURE = "azure"


class WasteCategory(str, Enum):
    UNATTACHED_EBS = "unattached_ebs"
    IDLE_EC2 = "idle_ec2"
    UNASSOCIATED_EIP = "unassociated_eip"


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ResourceFinding(BaseModel):
    resource_id: str
    resource_type: str
    provider: CloudProvider
    region: str
    category: WasteCategory
    severity: Severity
    estimated_monthly_savings_usd: float = Field(ge=0)
    reason: str
    metadata: dict[str, str | int | float | bool] = Field(default_factory=dict)


class AuditReport(BaseModel):
    provider: CloudProvider
    region: str
    generated_at: datetime
    findings: list[ResourceFinding]
    total_monthly_waste_usd: float
    projected_annual_waste_usd: float
    breakdown_by_category: dict[str, float]
    breakdown_by_severity: dict[str, float]


class RightSizingRecommendation(BaseModel):
    resource_id: str
    current_type: str
    recommended_type: str
    avg_cpu_pct: float
    peak_cpu_pct: float
    current_monthly_usd: float
    recommended_monthly_usd: float
    monthly_savings_usd: float = Field(ge=0)
    confidence: str
    reason: str


class ForecastPoint(BaseModel):
    day: int
    predicted_daily_usd: float
    lower_bound_usd: float
    upper_bound_usd: float


class ForecastResult(BaseModel):
    horizon_days: int
    historical_avg_daily_usd: float
    slope_usd_per_day: float
    projected_30d_total_usd: float
    points: list[ForecastPoint]


class CostAnomaly(BaseModel):
    day_index: int
    date_label: str
    actual_usd: float
    expected_usd: float
    z_score: float
    severity: Severity
    reason: str


class SpotRiskScore(BaseModel):
    resource_id: str
    instance_type: str
    interruption_rate_pct: float
    risk_score: float = Field(ge=0, le=100)
    spot_eligible: bool
    estimated_spot_savings_pct: float
    recommendation: str


class IntelligenceReport(BaseModel):
    provider: CloudProvider
    region: str
    generated_at: datetime
    right_sizing: list[RightSizingRecommendation]
    forecast: ForecastResult
    anomalies: list[CostAnomaly]
    spot_risk: list[SpotRiskScore]
    total_additional_monthly_savings_usd: float
