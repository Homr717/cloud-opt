"""Read-only AWS cost waste checks."""

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import boto3
from botocore.exceptions import ClientError, NoCredentialsError

from quenvir.collectors.base import BaseCollector
from quenvir.engine.mock_data import generate_mock_metrics
from quenvir.models import CloudProvider, ResourceFinding, Severity, WasteCategory

_HOURLY_INSTANCE_COST_USD: dict[str, float] = {
    "t3.medium": 0.0416,
    "m5.large": 0.096,
    "c5.xlarge": 0.17,
}
_DEFAULT_HOURLY_INSTANCE_COST_USD = 0.10
logger = logging.getLogger(__name__)


class AWSCollectionError(RuntimeError):
    """AWS access failure with guidance suitable for a CLI user."""


def _actionable_aws_error(error: ClientError | NoCredentialsError) -> AWSCollectionError:
    if isinstance(error, NoCredentialsError):
        return AWSCollectionError(
            "AWS credentials were not found. Attach an instance, task, or pod role "
            "with the Quenvir read-only IAM policy, or configure the AWS credential provider chain."
        )
    error_code = str(error.response.get("Error", {}).get("Code", "Unknown"))
    return AWSCollectionError(
        f"AWS denied or failed a read-only request ({error_code}). Check the role and region; "
        "Quenvir needs ec2:DescribeVolumes, ec2:DescribeInstances, ec2:DescribeAddresses, "
        "cloudwatch:GetMetricStatistics, and ce:GetCostAndUsage."
    )


def generate_mock_aws_findings(region: str = "us-east-1") -> list[ResourceFinding]:
    """Return representative AWS findings without making cloud calls."""
    examples = [
        ("vol-0a12bc34de56f7890", "ebs_volume", WasteCategory.UNATTACHED_EBS, Severity.MEDIUM, 16.00,
         "Available gp3 volume is unattached and still incurs storage charges.", {"size_gb": 200, "volume_type": "gp3"}),
        ("vol-0123abcd4567ef890", "ebs_volume", WasteCategory.UNATTACHED_EBS, Severity.LOW, 24.00,
         "Available gp2 volume has no attached instance.", {"size_gb": 300, "volume_type": "gp2"}),
        ("i-0123456789abcdef0", "ec2_instance", WasteCategory.IDLE_EC2, Severity.HIGH, 70.08,
         "Running instance averaged under 5% CPU during the lookback period.", {"instance_type": "t3.medium", "average_cpu_percent": 1.8}),
        ("i-0abcdef1234567890", "ec2_instance", WasteCategory.IDLE_EC2, Severity.MEDIUM, 140.16,
         "Running instance averaged under 5% CPU during the lookback period.", {"instance_type": "m5.large", "average_cpu_percent": 2.4}),
        ("eipalloc-0123456789abcdef0", "elastic_ip", WasteCategory.UNASSOCIATED_EIP, Severity.LOW, 3.65,
         "Elastic IP address is not associated with a resource.", {"public_ip": "203.0.113.10"}),
    ]
    return [
        ResourceFinding(
            resource_id=resource_id,
            resource_type=resource_type,
            provider=CloudProvider.AWS,
            region=region,
            category=category,
            severity=severity,
            estimated_monthly_savings_usd=savings,
            reason=reason,
            metadata=metadata,
        )
        for resource_id, resource_type, category, severity, savings, reason, metadata in examples
    ]


class AWSCollector(BaseCollector):
    """Find common AWS waste using read-only EC2 and CloudWatch APIs."""

    def __init__(
        self,
        region: str = "us-east-1",
        cpu_threshold: float = 5.0,
        lookback_days: int = 14,
        mock: bool = False,
    ) -> None:
        self.region = region
        self.cpu_threshold = cpu_threshold
        self.lookback_days = lookback_days
        self.mock = mock
        self._ec2: Any = None
        self._cloudwatch: Any = None
        if not mock:
            self._ec2 = boto3.client("ec2", region_name=region)
            self._cloudwatch = boto3.client("cloudwatch", region_name=region)

    def collect(self) -> list[ResourceFinding]:
        if self.mock:
            return generate_mock_aws_findings(self.region)
        try:
            findings = self._collect_unattached_volumes()
            findings.extend(self._collect_idle_instances())
            findings.extend(self._collect_unassociated_addresses())
            return findings
        except (ClientError, NoCredentialsError) as exc:
            raise _actionable_aws_error(exc) from None

    def collect_metrics(
        self,
    ) -> tuple[list[dict[str, float | str]], list[float], list[str], list[dict[str, float | str | bool]]]:
        """Collect CPU, daily spend, and workload inputs for cost analysis."""
        if self.mock:
            return generate_mock_metrics()

        try:
            instance_metrics: list[dict[str, float | str]] = []
            now = datetime.now(timezone.utc)
            paginator = self._ec2.get_paginator("describe_instances")
            for page in paginator.paginate(
                Filters=[{"Name": "instance-state-name", "Values": ["running"]}]
            ):
                for reservation in page.get("Reservations", []):
                    for instance in reservation.get("Instances", []):
                        instance_id = str(instance["InstanceId"])
                        metric = self._cloudwatch.get_metric_statistics(
                            Namespace="AWS/EC2",
                            MetricName="CPUUtilization",
                            Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
                            StartTime=now - timedelta(days=self.lookback_days),
                            EndTime=now,
                            Period=86400,
                            Statistics=["Average", "Maximum"],
                        )
                        datapoints = metric.get("Datapoints", [])
                        if not datapoints:
                            continue
                        averages = [float(point["Average"]) for point in datapoints if "Average" in point]
                        maximums = [float(point["Maximum"]) for point in datapoints if "Maximum" in point]
                        if not averages:
                            continue
                        instance_metrics.append({
                            "resource_id": instance_id,
                            "instance_type": str(instance.get("InstanceType", "unknown")),
                            "avg_cpu_pct": sum(averages) / len(averages),
                            "peak_cpu_pct": max(maximums) if maximums else max(averages),
                        })

            daily_costs, date_labels = self.collect_daily_costs()
            # Workload resilience cannot be inferred from EC2 metrics alone. Keep
            # this input empty rather than inventing stateless/fault-tolerant data.
            workloads: list[dict[str, float | str | bool]] = []
            return instance_metrics, daily_costs, date_labels, workloads
        except (ClientError, NoCredentialsError) as exc:
            raise _actionable_aws_error(exc) from None

    def collect_daily_costs(self, days: int = 30) -> tuple[list[float], list[str]]:
        """Fetch daily unblended costs from Cost Explorer, if authorized."""
        if days < 1:
            raise ValueError("days must be at least 1.")
        end_date = datetime.now(timezone.utc).date()
        start_date = end_date - timedelta(days=days)
        daily_costs: list[float] = []
        date_labels: list[str] = []
        next_page_token: str | None = None
        try:
            client = boto3.client("ce", region_name="us-east-1")
            while True:
                request: dict[str, Any] = {
                    "TimePeriod": {"Start": start_date.isoformat(), "End": end_date.isoformat()},
                    "Granularity": "DAILY",
                    "Metrics": ["UnblendedCost"],
                }
                if next_page_token is not None:
                    request["NextPageToken"] = next_page_token
                response = client.get_cost_and_usage(**request)
                for result in response.get("ResultsByTime", []):
                    amount = result.get("Total", {}).get("UnblendedCost", {}).get("Amount")
                    if amount is None:
                        continue
                    daily_costs.append(float(amount))
                    date_labels.append(str(result.get("TimePeriod", {}).get("Start", "")))
                next_page_token = response.get("NextPageToken")
                if not next_page_token:
                    break
        except ClientError as exc:
            error_code = exc.response.get("Error", {}).get("Code", "Unknown")
            logger.warning(
                "Cost Explorer data unavailable (%s); returning empty daily costs. "
                "Grant ce:GetCostAndUsage to enable forecasting and anomaly detection.",
                error_code,
            )
            return [], []
        except NoCredentialsError as exc:
            raise _actionable_aws_error(exc) from None
        return daily_costs, date_labels

    def _collect_unattached_volumes(self) -> list[ResourceFinding]:
        findings: list[ResourceFinding] = []
        paginator = self._ec2.get_paginator("describe_volumes")
        for page in paginator.paginate(
            Filters=[{"Name": "status", "Values": ["available"]}]
        ):
            for volume in page.get("Volumes", []):
                size_gb = float(volume.get("Size", 0))
                volume_type = str(volume.get("VolumeType", "standard"))
                rate = 0.08 if volume_type in {"gp3", "gp2", "standard"} else 0.08
                findings.append(ResourceFinding(
                    resource_id=str(volume["VolumeId"]), resource_type="ebs_volume",
                    provider=CloudProvider.AWS, region=self.region,
                    category=WasteCategory.UNATTACHED_EBS, severity=Severity.MEDIUM,
                    estimated_monthly_savings_usd=round(size_gb * rate, 2),
                    reason=f"Available {volume_type} volume is unattached and incurs storage charges.",
                    metadata={"size_gb": int(size_gb), "volume_type": volume_type},
                ))
        return findings

    def _collect_idle_instances(self) -> list[ResourceFinding]:
        now = datetime.now(timezone.utc)
        start = now - timedelta(days=self.lookback_days)
        findings: list[ResourceFinding] = []
        paginator = self._ec2.get_paginator("describe_instances")
        for page in paginator.paginate(
            Filters=[{"Name": "instance-state-name", "Values": ["running"]}]
        ):
            for reservation in page.get("Reservations", []):
                for instance in reservation.get("Instances", []):
                    instance_id = str(instance["InstanceId"])
                    metric = self._cloudwatch.get_metric_statistics(
                        Namespace="AWS/EC2", MetricName="CPUUtilization",
                        Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
                        StartTime=start, EndTime=now, Period=86400,
                        Statistics=["Average"],
                    )
                    datapoints = metric.get("Datapoints", [])
                    if not datapoints:
                        continue
                    average_cpu = sum(float(point["Average"]) for point in datapoints) / len(datapoints)
                    if average_cpu >= self.cpu_threshold:
                        continue
                    instance_type = str(instance.get("InstanceType", "unknown"))
                    hourly_cost = _HOURLY_INSTANCE_COST_USD.get(instance_type, _DEFAULT_HOURLY_INSTANCE_COST_USD)
                    findings.append(ResourceFinding(
                        resource_id=instance_id, resource_type="ec2_instance",
                        provider=CloudProvider.AWS, region=self.region,
                        category=WasteCategory.IDLE_EC2, severity=Severity.HIGH,
                        estimated_monthly_savings_usd=round(hourly_cost * 24 * 30, 2),
                        reason=f"Running instance averaged {average_cpu:.1f}% CPU, below the {self.cpu_threshold:.1f}% threshold.",
                        metadata={"instance_type": instance_type, "average_cpu_percent": round(average_cpu, 2)},
                    ))
        return findings

    def _collect_unassociated_addresses(self) -> list[ResourceFinding]:
        response = self._ec2.describe_addresses()
        return [
            ResourceFinding(
                resource_id=str(address.get("AllocationId", address.get("PublicIp", "unknown"))),
                resource_type="elastic_ip", provider=CloudProvider.AWS, region=self.region,
                category=WasteCategory.UNASSOCIATED_EIP, severity=Severity.LOW,
                estimated_monthly_savings_usd=3.65,
                reason="Elastic IP address is not associated with a resource.",
                metadata={"public_ip": str(address.get("PublicIp", ""))},
            )
            for address in response.get("Addresses", [])
            if not address.get("AssociationId")
        ]
