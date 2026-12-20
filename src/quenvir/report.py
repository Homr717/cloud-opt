"""Audit report aggregation and output."""

import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from rich.console import Console
from rich.table import Table

from quenvir.models import (
    AuditReport,
    CloudProvider,
    CostAnomaly,
    IntelligenceReport,
    ResourceFinding,
    RightSizingRecommendation,
    SpotRiskScore,
    ForecastResult,
)


def build_report(
    findings: list[ResourceFinding], provider: CloudProvider, region: str
) -> AuditReport:
    """Aggregate findings into a timestamped report."""
    total = round(sum(item.estimated_monthly_savings_usd for item in findings), 2)
    categories: defaultdict[str, float] = defaultdict(float)
    severities: defaultdict[str, float] = defaultdict(float)
    for finding in findings:
        amount = finding.estimated_monthly_savings_usd
        categories[finding.category.value] += amount
        severities[finding.severity.value] += amount
    return AuditReport(
        provider=provider,
        region=region,
        generated_at=datetime.now(timezone.utc),
        findings=findings,
        total_monthly_waste_usd=total,
        projected_annual_waste_usd=round(total * 12, 2),
        breakdown_by_category={key: round(value, 2) for key, value in categories.items()},
        breakdown_by_severity={key: round(value, 2) for key, value in severities.items()},
    )


def render_report_table(report: AuditReport, console: Console | None = None) -> None:
    """Print findings and savings totals as a Rich table."""
    output = console or Console()
    output.print(f"[bold]Quenvir audit: {report.provider.value} / {report.region}[/bold]")
    table = Table(title="Potential cost savings")
    table.add_column("ID")
    table.add_column("Category")
    table.add_column("Severity")
    table.add_column("Est. Monthly Savings", justify="right")
    table.add_column("Reason")
    for finding in report.findings:
        table.add_row(
            finding.resource_id, finding.category.value, finding.severity.value,
            f"${finding.estimated_monthly_savings_usd:,.2f}", finding.reason,
        )
    output.print(table)
    output.print(
        f"Monthly waste: [bold]${report.total_monthly_waste_usd:,.2f}[/bold] | "
        f"Projected annual: [bold]${report.projected_annual_waste_usd:,.2f}[/bold]"
    )


def export_report_json(report: AuditReport, output_path: Path) -> None:
    """Write a JSON report to disk."""
    output_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")


def build_intelligence_report(
    provider: CloudProvider,
    region: str,
    right_sizing: list[RightSizingRecommendation],
    forecast: ForecastResult,
    anomalies: list[CostAnomaly],
    spot_risk: list[SpotRiskScore],
) -> IntelligenceReport:
    """Combine engine results into a timestamped intelligence report."""
    return IntelligenceReport(
        provider=provider,
        region=region,
        generated_at=datetime.now(timezone.utc),
        right_sizing=right_sizing,
        forecast=forecast,
        anomalies=anomalies,
        spot_risk=spot_risk,
        total_additional_monthly_savings_usd=round(
            sum(item.monthly_savings_usd for item in right_sizing), 2
        ),
    )


def render_intelligence_report(
    report: IntelligenceReport, console: Console | None = None
) -> None:
    """Render right-sizing, forecast, anomaly, and Spot results."""
    output = console or Console()
    output.print(f"[bold]Quenvir intelligence: {report.provider.value} / {report.region}[/bold]")

    sizing = Table(title="Right-Sizing Recommendations")
    for column in ("Resource", "Current", "Recommended", "Avg CPU", "Peak CPU", "Monthly Savings", "Confidence"):
        sizing.add_column(column)
    for item in report.right_sizing:
        sizing.add_row(
            item.resource_id, item.current_type, item.recommended_type,
            f"{item.avg_cpu_pct:.1f}%", f"{item.peak_cpu_pct:.1f}%",
            f"${item.monthly_savings_usd:,.2f}", item.confidence,
        )
    output.print(sizing)

    output.print(
        f"[bold]30-Day Forecast[/bold] ({report.forecast.horizon_days} days): "
        f"${report.forecast.projected_30d_total_usd:,.2f} projected; "
        f"historical average ${report.forecast.historical_avg_daily_usd:,.2f}/day; "
        f"trend ${report.forecast.slope_usd_per_day:+,.2f}/day"
    )

    anomalies = Table(title="Detected Cost Anomalies")
    for column in ("Day", "Actual", "Expected", "Z-Score", "Severity", "Reason"):
        anomalies.add_column(column)
    for item in report.anomalies:
        anomalies.add_row(
            item.date_label, f"${item.actual_usd:,.2f}", f"${item.expected_usd:,.2f}",
            f"{item.z_score:.2f}", item.severity.value, item.reason,
        )
    output.print(anomalies)

    spot = Table(title="Spot Risk")
    for column in ("Resource", "Instance Type", "Interruption", "Risk", "Eligible", "Est. Savings", "Recommendation"):
        spot.add_column(column)
    for item in report.spot_risk:
        spot.add_row(
            item.resource_id, item.instance_type, f"{item.interruption_rate_pct:.1f}%",
            f"{item.risk_score:.1f}", "Yes" if item.spot_eligible else "No",
            f"{item.estimated_spot_savings_pct:.0f}%", item.recommendation,
        )
    output.print(spot)
    output.print(
        "Additional right-sizing savings: "
        f"[bold]${report.total_additional_monthly_savings_usd:,.2f}/month[/bold]"
    )


def export_intelligence_json(report: IntelligenceReport, output_path: Path) -> None:
    """Write an intelligence report as formatted JSON."""
    output_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")


def export_report_markdown(
    audit: AuditReport, intel: IntelligenceReport, output_path: Path
) -> None:
    """Write an executive-friendly Markdown summary of audit and analysis."""
    monthly_total = audit.total_monthly_waste_usd + intel.total_additional_monthly_savings_usd
    annual_total = round(monthly_total * 12, 2)

    def cell(value: str) -> str:
        return value.replace("|", "\\|").replace("\n", " ").strip()

    lines = [
        "# Quenvir Executive Summary",
        "",
        f"**Provider:** {audit.provider.value}  ",
        f"**Region:** {audit.region}  ",
        f"**Generated:** {audit.generated_at.isoformat()}",
        "",
        "## Estimated Savings",
        "",
        "| Measure | Estimate |",
        "| --- | ---: |",
        f"| Audit waste identified per month | ${audit.total_monthly_waste_usd:,.2f} |",
        f"| Additional right-sizing savings per month | ${intel.total_additional_monthly_savings_usd:,.2f} |",
        f"| **Combined estimated monthly savings** | **${monthly_total:,.2f}** |",
        f"| **Combined estimated annual savings** | **${annual_total:,.2f}** |",
        "",
        "## Waste Breakdown",
        "",
        "| Category | Estimated monthly waste |",
        "| --- | ---: |",
    ]
    if audit.breakdown_by_category:
        category_labels = {
            "idle_ec2": "Idle EC2",
            "unattached_ebs": "Unattached EBS",
            "unassociated_eip": "Unassociated EIP",
        }
        lines.extend(
            f"| {cell(category_labels.get(category, category.replace('_', ' ').title()))} | ${amount:,.2f} |"
            for category, amount in sorted(audit.breakdown_by_category.items())
        )
    else:
        lines.append("| No findings | $0.00 |")

    lines.extend([
        "",
        "## Right-Sizing Recommendations",
        "",
        "| Resource | Current | Recommended | Avg CPU | Peak CPU | Monthly savings | Confidence |",
        "| --- | --- | --- | ---: | ---: | ---: | --- |",
    ])
    if intel.right_sizing:
        lines.extend(
            f"| {cell(item.resource_id)} | {cell(item.current_type)} | {cell(item.recommended_type)} | "
            f"{item.avg_cpu_pct:.1f}% | {item.peak_cpu_pct:.1f}% | "
            f"${item.monthly_savings_usd:,.2f} | {cell(item.confidence.title())} |"
            for item in intel.right_sizing
        )
    else:
        lines.append("| No recommendations | — | — | — | — | $0.00 | — |")

    forecast = intel.forecast
    lines.extend([
        "",
        f"## {forecast.horizon_days}-Day Cost Forecast",
        "",
        f"- Projected total: **${forecast.projected_30d_total_usd:,.2f}**",
        f"- Historical average: ${forecast.historical_avg_daily_usd:,.2f} per day",
        f"- Daily trend: ${forecast.slope_usd_per_day:+,.2f}",
        "",
        "## Detected Cost Anomalies",
        "",
        "| Date | Actual | Expected | Z-score | Severity |",
        "| --- | ---: | ---: | ---: | --- |",
    ])
    if intel.anomalies:
        lines.extend(
            f"| {cell(item.date_label)} | ${item.actual_usd:,.2f} | ${item.expected_usd:,.2f} | "
            f"{item.z_score:.2f} | {item.severity.value.title()} |"
            for item in intel.anomalies
        )
    else:
        lines.append("| No anomalies detected | — | — | — | — |")

    lines.extend([
        "",
        "## Spot Eligibility",
        "",
        "| Resource | Instance type | Interruption rate | Risk score | Eligible | Estimated savings |",
        "| --- | --- | ---: | ---: | --- | ---: |",
    ])
    if intel.spot_risk:
        lines.extend(
            f"| {cell(item.resource_id)} | {cell(item.instance_type)} | "
            f"{item.interruption_rate_pct:.1f}% | {item.risk_score:.1f}/100 | "
            f"{'Yes' if item.spot_eligible else 'No'} | {item.estimated_spot_savings_pct:.0f}% |"
            for item in intel.spot_risk
        )
    else:
        lines.append("| No workload resilience metadata available | — | — | — | — | — |")
    lines.append("")
    output_path.write_text("\n".join(lines), encoding="utf-8")
