"""Audit report aggregation and output."""

import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from rich.console import Console
from rich.table import Table

from cloudopt.models import AuditReport, CloudProvider, ResourceFinding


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
    output.print(f"[bold]Cloudopt audit: {report.provider.value} / {report.region}[/bold]")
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
