"""Command line interface for Cloudopt."""

from pathlib import Path

import typer
from rich.console import Console

from cloudopt.collectors.aws import AWSCollector
from cloudopt.models import CloudProvider
from cloudopt.report import build_report, export_report_json, render_report_table

app = typer.Typer(help="Self-hosted, in-VPC cloud cost optimizer.")
console = Console()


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
    findings = AWSCollector(
        region=region, cpu_threshold=cpu_threshold, lookback_days=lookback_days, mock=mock
    ).collect()
    report = build_report(findings, CloudProvider.AWS, region)
    render_report_table(report, console)
    if output is not None:
        export_report_json(report, output)
        console.print(f"JSON report written to {output}")

@app.callback()
def main() -> None:
  """Self-hosted, in-VPC cloud cost optimizer."""
  
if __name__ == "__main__":
    app()
