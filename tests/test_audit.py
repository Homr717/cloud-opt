"""Tests for models, AWS mock collection, reporting, and CLI."""

import json

import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from cloudopt.cli import app
from cloudopt.collectors.aws import AWSCollector
from cloudopt.models import CloudProvider, ResourceFinding, Severity, WasteCategory
from cloudopt.report import build_report


def _finding(amount: float, category: WasteCategory, severity: Severity) -> ResourceFinding:
    return ResourceFinding(
        resource_id="resource-1", resource_type="test", provider=CloudProvider.AWS,
        region="us-east-1", category=category, severity=severity,
        estimated_monthly_savings_usd=amount, reason="test finding",
    )


def test_resource_finding_rejects_negative_savings() -> None:
    with pytest.raises(ValidationError):
        _finding(-1.0, WasteCategory.IDLE_EC2, Severity.LOW)


def test_build_report_aggregates_totals_and_breakdowns() -> None:
    report = build_report([
        _finding(10.25, WasteCategory.IDLE_EC2, Severity.HIGH),
        _finding(5.00, WasteCategory.UNATTACHED_EBS, Severity.LOW),
    ], CloudProvider.AWS, "us-east-1")
    assert report.total_monthly_waste_usd == 15.25
    assert report.projected_annual_waste_usd == 183.0
    assert report.breakdown_by_category == {"idle_ec2": 10.25, "unattached_ebs": 5.0}
    assert report.breakdown_by_severity == {"high": 10.25, "low": 5.0}


def test_mock_collector_covers_all_categories() -> None:
    findings = AWSCollector(mock=True).collect()
    assert len(findings) == 5
    assert {finding.category for finding in findings} == set(WasteCategory)


def test_cli_mock_audit_exports_json(tmp_path) -> None:
    output = tmp_path / "report.json"
    result = CliRunner().invoke(app, [
        "audit", "--provider", "aws", "--region", "us-east-1", "--mock",
        "--output", str(output),
    ])
    assert result.exit_code == 0, result.output
    content = json.loads(output.read_text(encoding="utf-8"))
    assert content["provider"] == "aws"
    assert content["region"] == "us-east-1"
    assert len(content["findings"]) == 5
