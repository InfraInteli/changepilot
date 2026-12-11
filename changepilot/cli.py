import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from .collectors import RedfishCollector, WorkloadCollector
from .engine import RiskEngine

app = typer.Typer(help="InfraInteli ChangePilot: Workload-Aware Datacenter Pre-Flight Risk CLI")
console = Console()

@app.command()
def check(
    node: str = typer.Option(..., "--node", "-n", help="Target server hostname / node ID"),
    bmc: str = typer.Option("10.0.0.10", "--bmc", help="BMC / Redfish IP address"),
    action: str = typer.Option("firmware-update", "--action", "-a", help="Planned action: reboot | firmware-update"),
    target_fw: str = typer.Option(None, "--target-fw", help="Target firmware version (optional)"),
    mock: bool = typer.Option(False, "--mock", help="Run with simulated Redfish/Integrity + Slurm/K8s telemetry"),
    output_json: bool = typer.Option(False, "--json", help="Output machine-readable JSON for CI/CD gates"),
):
    """Evaluate real-time hardware + workload blast radius before a reboot or firmware flash."""
    hw = RedfishCollector().collect(node_id=node, bmc_ip=bmc, target_fw=target_fw, mock=mock)
    workloads = WorkloadCollector().collect(node_id=node, mock=mock)
    report = RiskEngine().evaluate(action=action, hw=hw, workloads=workloads)

    if output_json:
        typer.echo(report.model_dump_json(indent=2))
        raise typer.Exit(code=1 if report.decision == "BLOCK" else 0)

    color = {"SAFE": "green", "CAUTION": "yellow", "BLOCK": "red"}[report.decision]
    console.print(
        Panel.fit(
            f"[bold]Node:[/bold] {report.node_id} ({hw.model})\n"
            f"[bold]Planned Action:[/bold] {report.action}\n"
            f"[bold]Pre-Flight Decision:[/bold] [{color}]{report.decision}[/{color}] (Risk Score: {report.score}/100)",
            title="InfraInteli ChangePilot",
            border_style=color,
        )
    )

    if report.findings:
        table = Table(show_header=True, header_style="bold cyan")
        table.add_column("Severity", width=10)
        table.add_column("Layer", width=12)
        table.add_column("Detected Risk")
        table.add_column("Recommended Action")

        for f in report.findings:
            sev_color = "red" if f.severity == "CRITICAL" else ("yellow" if f.severity == "HIGH" else "blue")
            table.add_row(f"[{sev_color}]{f.severity}[/{sev_color}]", f.layer, f.message, f.recommendation)
        console.print(table)

    raise typer.Exit(code=1 if report.decision == "BLOCK" else 0)

if __name__ == "__main__":
    app()
