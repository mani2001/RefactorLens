"""RefactorLens CLI — scan your codebase for needed upgrades."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from dotenv import load_dotenv
from rich.console import Console

load_dotenv()

from refactorlens.models.llms import get_default_nebius_model

app = typer.Typer(
    name="refactorlens",
    help="🔭 Detect upstream library changes and suggest codebase upgrades.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def scan(
    codebase: Path = typer.Option(
        ..., "--codebase", "-c", help="Path to the codebase to scan"
    ),
    sources: Path = typer.Option(
        "config/sources.yaml", help="Path to sources config"
    ),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Output path for the report"
    ),
    severity: Optional[str] = typer.Option(
        None,
        "--severity",
        "-s",
        help="Comma-separated severity filter (breaking,deprecation,feature,info)",
    ),
    model: str = typer.Option(
        get_default_nebius_model(),
        "--model",
        "-m",
        help="Nebius model id for the orchestrator (e.g. 'THUDM/GLM-4-9B-Chat'). Override with NEBIUS_MODEL in .env if preferred.",
    ),
):
    """Run a full scan: research signals → analyze codebase → generate suggestions."""
    from refactorlens.agents.orchestrator import Orchestrator

    if not codebase.exists():
        console.print(f"[red]Error:[/red] Codebase path not found: {codebase}")
        raise typer.Exit(1)

    severity_filter = None
    if severity:
        severity_filter = [s.strip() for s in severity.split(",")]

    orchestrator = Orchestrator(sources_path=str(sources), model=model)

    console.print("[bold blue]🔭 RefactorLens[/bold blue] — Starting scan...")
    console.print(f"   Codebase: {codebase}")
    console.print(f"   Sources:  {sources}")
    console.print(f"   Model:    {model}")
    if severity_filter:
        console.print(f"   Filter:   {severity_filter}")
    console.print()

    report = orchestrator.run(
        codebase_path=str(codebase),
        severity_filter=severity_filter,
        output_path=str(output) if output else None,
    )

    console.print()
    console.print(
        f"[bold green]✅ Scan complete![/bold green] "
        f"{len(report.signals)} signals, {len(report.suggestions)} suggestions"
    )


@app.command()
def research(
    sources: Path = typer.Option(
        "config/sources.yaml", help="Path to sources config"
    ),
    model: str = typer.Option(
        get_default_nebius_model(),
        "--model",
        "-m",
        help="Nebius model id for the orchestrator",
    ),
):
    """Research only — collect signals without analyzing a codebase."""
    from refactorlens.agents.orchestrator import Orchestrator

    orchestrator = Orchestrator(sources_path=str(sources), model=model)

    console.print("[bold blue]🔭 RefactorLens[/bold blue] — Research mode")
    console.print()

    signals = orchestrator.research()

    console.print()
    console.print(f"[bold green]Found {len(signals)} signals:[/bold green]")
    for signal in signals:
        severity_colors = {
            "breaking": "bold red",
            "deprecation": "yellow",
            "feature": "green",
            "info": "blue",
        }
        color = severity_colors.get(signal.severity, "white")
        console.print(
            f"  [{color}][{signal.severity}][/{color}] "
            f"[{signal.source}] {signal.title}"
        )


@app.command()
def version():
    """Show the current version."""
    console.print("RefactorLens v0.2.0 (LangChain Deep Agents + Nebius)")


if __name__ == "__main__":
    app()
