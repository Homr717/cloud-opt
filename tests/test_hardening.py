"""Production hardening and Markdown export tests."""

import pytest
from botocore.exceptions import ClientError, NoCredentialsError
from typer.testing import CliRunner

from quenvir.cli import app
from quenvir.collectors import aws as aws_module
from quenvir.collectors.aws import AWSCollectionError, AWSCollector
from quenvir.engine import (
    detect_cost_anomalies,
    forecast_daily_cost,
    generate_mock_metrics,
    recommend_right_sizing,
    score_spot_risk,
)
from quenvir.models import CloudProvider
from quenvir.report import build_intelligence_report, build_report, export_report_markdown


def _mock_reports():
    collector = AWSCollector(region="us-east-1", mock=True)
    audit = build_report(collector.collect(), CloudProvider.AWS, "us-east-1")
    instances, costs, labels, workloads = generate_mock_metrics()
    intel = build_intelligence_report(
        provider=CloudProvider.AWS,
        region="us-east-1",
        right_sizing=recommend_right_sizing(instances),
        forecast=forecast_daily_cost(costs),
        anomalies=detect_cost_anomalies(costs, labels),
        spot_risk=score_spot_risk(workloads),
    )
    return audit, intel


def test_markdown_export_has_executive_sections_and_totals(tmp_path) -> None:
    audit, intel = _mock_reports()
    output = tmp_path / "report.md"
    export_report_markdown(audit, intel, output)
    markdown = output.read_text(encoding="utf-8")
    assert markdown.strip()
    for section in (
        "Waste Breakdown",
        "Right-Sizing Recommendations",
        "30-Day Cost Forecast",
        "Detected Cost Anomalies",
        "Spot Eligibility",
    ):
        assert section in markdown
    assert "$407.94" in markdown
    assert "$4,895.28" in markdown


def test_full_report_cli_writes_markdown(tmp_path) -> None:
    output = tmp_path / "report.md"
    result = CliRunner().invoke(app, [
        "full-report", "--provider", "aws", "--region", "us-east-1",
        "--mock", "--markdown", str(output),
    ])
    assert result.exit_code == 0, result.output
    assert "# Quenvir Executive Summary" in output.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("aws_error", "expected_text"),
    [
        (NoCredentialsError(), "credentials were not found"),
        (
            ClientError(
                {"Error": {"Code": "UnauthorizedOperation", "Message": "denied"}},
                "DescribeVolumes",
            ),
            "ec2:DescribeVolumes",
        ),
    ],
)
def test_collector_reports_actionable_aws_errors(monkeypatch, aws_error, expected_text) -> None:
    class FakeEc2:
        def get_paginator(self, operation):
            raise aws_error

    monkeypatch.setattr(
        aws_module.boto3,
        "client",
        lambda service, **kwargs: FakeEc2(),
    )
    collector = AWSCollector(mock=False)
    with pytest.raises(AWSCollectionError) as raised:
        collector.collect()
    assert expected_text in str(raised.value)


def test_ec2_inventory_collection_processes_multiple_pages(monkeypatch) -> None:
    class FakePaginator:
        def __init__(self, pages):
            self.pages = pages

        def paginate(self, **kwargs):
            return iter(self.pages)

    class FakeEc2:
        def get_paginator(self, operation):
            if operation == "describe_volumes":
                return FakePaginator([
                    {"Volumes": [{"VolumeId": "vol-1", "Size": 10, "VolumeType": "gp3"}]},
                    {"Volumes": [{"VolumeId": "vol-2", "Size": 20, "VolumeType": "gp2"}]},
                ])
            return FakePaginator([
                {"Reservations": [{"Instances": [{"InstanceId": "i-1", "InstanceType": "m5.large"}]}]},
                {"Reservations": [{"Instances": [{"InstanceId": "i-2", "InstanceType": "m5.large"}]}]},
            ])

        def describe_addresses(self):
            return {"Addresses": []}

    class FakeCloudWatch:
        def get_metric_statistics(self, **kwargs):
            return {"Datapoints": [{"Average": 1.0}]}

    clients = {"ec2": FakeEc2(), "cloudwatch": FakeCloudWatch()}
    monkeypatch.setattr(aws_module.boto3, "client", lambda service, **kwargs: clients[service])
    findings = AWSCollector(mock=False).collect()
    assert {finding.resource_id for finding in findings} == {"vol-1", "vol-2", "i-1", "i-2"}
