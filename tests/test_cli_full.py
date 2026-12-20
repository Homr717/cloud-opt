"""Tests for combined reporting and AWS metric collection."""

import json

from typer.testing import CliRunner
from botocore.exceptions import ClientError

from quenvir.cli import app
from quenvir.collectors import aws as aws_module
from quenvir.collectors.aws import AWSCollector


def test_full_report_exports_audit_and_intelligence(tmp_path) -> None:
    output = tmp_path / "full.json"
    result = CliRunner().invoke(app, [
        "full-report", "--provider", "aws", "--region", "us-east-1",
        "--mock", "--output", str(output),
    ])
    assert result.exit_code == 0, result.output
    content = json.loads(output.read_text(encoding="utf-8"))
    assert set(content) == {"audit", "intelligence"}
    assert content["audit"]["provider"] == "aws"
    assert content["intelligence"]["region"] == "us-east-1"


def test_mock_collector_returns_all_metric_inputs() -> None:
    metrics = AWSCollector(mock=True).collect_metrics()
    assert len(metrics) == 4
    instances, daily_costs, date_labels, workloads = metrics
    assert len(instances) == 4
    assert len(daily_costs) == 30
    assert len(date_labels) == 30
    assert len(workloads) == 4


def test_live_metrics_use_cpu_average_and_maximum(monkeypatch) -> None:
    calls: dict[str, object] = {}

    class FakeEc2:
        def get_paginator(self, operation):
            assert operation == "describe_instances"

            class FakePaginator:
                def paginate(self, **kwargs):
                    return [{"Reservations": [{"Instances": [{"InstanceId": "i-live", "InstanceType": "m5.large"}]}]}]

            return FakePaginator()

    class FakeCloudWatch:
        def get_metric_statistics(self, **kwargs):
            calls["statistics"] = kwargs["Statistics"]
            return {"Datapoints": [{"Average": 12.0, "Maximum": 38.0}]}

    class FakeCostExplorer:
        def get_cost_and_usage(self, **kwargs):
            calls["cost_query"] = kwargs
            return {"ResultsByTime": [
                {"TimePeriod": {"Start": f"2026-12-{day:02d}"}, "Total": {"UnblendedCost": {"Amount": str(day)}}}
                for day in range(1, 4)
            ]}

    clients = {"ec2": FakeEc2(), "cloudwatch": FakeCloudWatch(), "ce": FakeCostExplorer()}
    monkeypatch.setattr(aws_module.boto3, "client", lambda service, **kwargs: clients[service])
    metrics = AWSCollector(mock=False).collect_metrics()
    assert metrics[0] == [{"resource_id": "i-live", "instance_type": "m5.large", "avg_cpu_pct": 12.0, "peak_cpu_pct": 38.0}]
    assert metrics[1] == [1.0, 2.0, 3.0]
    assert calls["statistics"] == ["Average", "Maximum"]
    assert calls["cost_query"]["Granularity"] == "DAILY"


def test_cost_explorer_access_denied_returns_empty_lists(monkeypatch) -> None:
    def denied_client(service, **kwargs):
        class FakeCostExplorer:
            def get_cost_and_usage(self, **request):
                raise ClientError(
                    {"Error": {"Code": "AccessDeniedException", "Message": "denied"}},
                    "GetCostAndUsage",
                )

        return FakeCostExplorer()

    monkeypatch.setattr(aws_module.boto3, "client", denied_client)
    assert AWSCollector(mock=False).collect_daily_costs() == ([], [])
