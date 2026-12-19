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
