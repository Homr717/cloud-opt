"""Command line interface for Quenvir."""

import json
from pathlib import Path

import typer
from rich.console import Console

from quenvir.collectors.aws import AWSCollectionError, AWSCollector
from quenvir.engine import (
    detect_cost_anomalies,
    forecast_daily_cost,
    recommend_right_sizing,
    score_spot_risk,
)
from quenvir.models import CloudProvider
from quenvir.report import (
    build_intelligence_report,
    build_report,
    export_intelligence_json,
    export_report_markdown,
    export_report_json,
    render_intelligence_report,
    render_report_table,
)
from quenvir import __version__

app = typer.Typer(help="Self-hosted, in-VPC cloud cost optimizer.")
console = Console()


@app.command()
def version() -> None:
    """Print the installed Quenvir version."""
    console.print(f"quenvir {__version__}")


def _show_aws_error(error: AWSCollectionError) -> None:
    console.print(f"AWS collection failed: {error}", style="bold red")


@app.command()
def audit(
    provider: str = typer.Option("aws", help="Cloud provider (currently aws)."),
    region: str = typer.Option("us-east-1", help="AWS region to audit."),
    cpu_threshold: float = typer.Option(5.0, help="Idle instance CPU percentage threshold."),
    lookback_days: int = typer.Option(14, help="Days of CloudWatch CPU history to inspect."),
    mock: bool = typer.Option(False, help="Use sample findings without AWS API calls."),
    output: Path | None = typer.Option(None, help="Optional JSON report output path."),
) -> None:
    """Audit AWS resources for common cost waste."""
    if provider != "aws":
        console.print(f"Error: provider '{provider}' is not supported yet; currently only 'aws' is available.", style="bold red")
        raise typer.Exit(code=1)
    try:
        findings = AWSCollector(
            region=region, cpu_threshold=cpu_threshold, lookback_days=lookback_days, mock=mock
        ).collect()
    except AWSCollectionError as exc:
        _show_aws_error(exc)
        raise typer.Exit(code=1) from None
    report = build_report(findings, CloudProvider.AWS, region)
    render_report_table(report, console)
    if output is not None:
        export_report_json(report, output)
        console.print(f"JSON report written to {output}")


@app.command()
def analyze(
    provider: str = typer.Option("aws", help="Cloud provider (currently aws)."),
    region: str = typer.Option("us-east-1", help="AWS region to analyze."),
    horizon_days: int = typer.Option(30, help="Number of future days to forecast."),
    z_threshold: float = typer.Option(2.0, help="Positive spend spike z-score threshold."),
    mock: bool = typer.Option(False, help="Use deterministic sample metrics."),
    output: Path | None = typer.Option(None, help="Optional JSON report output path."),
) -> None:
    """Analyze cost metrics with the local intelligence engine."""
    if provider != "aws":
        console.print(
            f"Error: provider '{provider}' is not supported yet; currently only 'aws' is available.",
            style="bold red",
        )
        raise typer.Exit(code=1)
    try:
        collector = AWSCollector(region=region, lookback_days=14, mock=mock)
        instance_metrics, daily_costs, date_labels, workloads = collector.collect_metrics()
    except AWSCollectionError as exc:
        _show_aws_error(exc)
        raise typer.Exit(code=1) from None
    if len(daily_costs) < 3:
        console.print(
            "At least 3 daily Cost Explorer data points are needed for forecasting. "
            "Check ce:GetCostAndUsage access and try again after cost data is available.",
            style="yellow",
        )
        raise typer.Exit(code=1)
    right_sizing = recommend_right_sizing(instance_metrics)
    forecast = forecast_daily_cost(daily_costs, horizon_days=horizon_days)
    anomalies = detect_cost_anomalies(daily_costs, date_labels, z_threshold=z_threshold)
    spot_risk = score_spot_risk(workloads)
    report = build_intelligence_report(
        provider=CloudProvider.AWS,
        region=region,
        right_sizing=right_sizing,
        forecast=forecast,
        anomalies=anomalies,
        spot_risk=spot_risk,
    )
    render_intelligence_report(report, console)
    if output is not None:
        export_intelligence_json(report, output)
        console.print(f"JSON intelligence report written to {output}")


@app.command("full-report")
def full_report(
    provider: str = typer.Option("aws", help="Cloud provider (currently aws)."),
    region: str = typer.Option("us-east-1", help="AWS region to audit and analyze."),
    mock: bool = typer.Option(False, help="Use deterministic sample data without AWS calls."),
    output: Path | None = typer.Option(None, help="Optional combined JSON output path."),
    markdown: Path | None = typer.Option(None, help="Optional executive Markdown output path."),
) -> None:
    """Run the resource audit and cost intelligence analysis together."""
    if provider != "aws":
        console.print(
            f"Error: provider '{provider}' is not supported yet; currently only 'aws' is available.",
            style="bold red",
        )
        raise typer.Exit(code=1)

    try:
        collector = AWSCollector(region=region, mock=mock)
        audit_report = build_report(collector.collect(), CloudProvider.AWS, region)
        instance_metrics, daily_costs, date_labels, workloads = collector.collect_metrics()
    except AWSCollectionError as exc:
        _show_aws_error(exc)
        raise typer.Exit(code=1) from None
    if len(daily_costs) < 3:
        console.print(
            "At least 3 daily Cost Explorer data points are needed for forecasting. "
            "Check ce:GetCostAndUsage access and try again after cost data is available.",
            style="yellow",
        )
        raise typer.Exit(code=1)

    intelligence_report = build_intelligence_report(
        provider=CloudProvider.AWS,
        region=region,
        right_sizing=recommend_right_sizing(instance_metrics),
        forecast=forecast_daily_cost(daily_costs),
        anomalies=detect_cost_anomalies(daily_costs, date_labels),
        spot_risk=score_spot_risk(workloads),
    )
    render_report_table(audit_report, console)
    render_intelligence_report(intelligence_report, console)
    monthly_total = (
        audit_report.total_monthly_waste_usd
        + intelligence_report.total_additional_monthly_savings_usd
    )
    annual_total = monthly_total * 12
    console.print(
        "[bold green]Combined estimated savings: "
        f"${monthly_total:,.2f}/month | ${annual_total:,.2f}/year[/bold green]"
    )
    if output is not None:
        combined = {
            "audit": audit_report.model_dump(mode="json"),
            "intelligence": intelligence_report.model_dump(mode="json"),
        }
        output.write_text(json.dumps(combined, indent=2), encoding="utf-8")
        console.print(f"Combined report written to {output}")
    if markdown is not None:
        export_report_markdown(audit_report, intelligence_report, markdown)
        console.print(f"Executive Markdown report written to {markdown}")


if __name__ == "__main__":
    app()
