import shutil
from pathlib import Path

import typer
from rich import box
from rich.console import Console
from rich.table import Table

from .constants import IGNORE_PATTERNS, TEMPLATES_DIR
from .manifest import load_manifest, prompt_variables
from .scaffolding import scaffold_project
from .templates import ensure_templates_dir, get_templates, install_starters

console = Console()
app = typer.Typer()


@app.command()
def init(name: str, template_name: str):
    """Initialize a new project from a managed template."""
    blueprint_dir = TEMPLATES_DIR / template_name
    if not blueprint_dir.exists():
        console.print(
            f"[red]Error:[/red] Template '[bold]{template_name}[/bold]' not found."
        )
        raise typer.Exit(code=1)

    manifest = load_manifest(blueprint_dir)
    variables = prompt_variables(manifest)
    scaffold_project(name, template_name, variables, manifest)


@app.command("list")
def list_templates():
    """List all available templates."""
    templates = get_templates()
    if not templates:
        console.print(
            "[yellow]No templates found.[/yellow] Add one with [bold]add[/bold]."
        )
        return

    table = Table(title="Available Templates", box=box.SIMPLE_HEAVY, show_lines=False)
    table.add_column("Template", style="bold cyan")
    table.add_column("Description", style="dim")
    for t in templates:
        table.add_row(t, load_manifest(TEMPLATES_DIR / t)["description"])
    console.print(table)


@app.command()
def add(template_name: str, source: str):
    """Add a new template from a local directory."""

    # Converts user provided string source into absolute source path to work on the source better for later
    source_path = Path(source).expanduser().resolve()
    # Combines the directory of the templates with the user provided template name
    destination = TEMPLATES_DIR / template_name

    # Checks for if source exists at all
    if not source_path.exists() or not source_path.is_dir():
        console.print(
            f"[red]Error:[/red] Source directory '[bold]{source}[/bold]' not found."
        )
        raise typer.Exit(code=1)

    # No duplicates
    if destination.exists():
        console.print(
            f"[red]Error:[/red] Template '[bold]{template_name}[/bold]' already exists. "
            "Remove it first with [bold]remove[/bold]."
        )
        raise typer.Exit(code=1)

    # Always checks if the app directory for templates exists, if not it will make one
    ensure_templates_dir()

    # Copy original directory and pastes it into new template directory while ignoring patterns like node_modules
    try:
        with console.status("[bold green]Copying template...[/bold green]"):
            shutil.copytree(source_path, destination, ignore=IGNORE_PATTERNS)
    except Exception as e:
        # If somehow the desitination exists, clean it up
        if destination.exists():
            shutil.rmtree(destination)
        console.print(f"[red]Error:[/red] Failed to copy template: {e}")
        raise typer.Exit(code=1)

    console.print(f"[green]Template '[bold]{template_name}[/bold]' added.[/green]")


@app.command()
def starter():
    """Install the bundled starter templates."""
    installed = install_starters()
    if not installed:
        console.print("[yellow]Starter templates are already installed.[/yellow]")
        return
    for name in installed:
        desc = load_manifest(TEMPLATES_DIR / name)["description"]
        console.print(f"  [green]✓[/green] [bold]{name}[/bold] — {desc}")
    console.print("\nTry: [bold]ol init myapp starter[/bold]")


@app.command()
def remove(name: str):
    """Remove a managed template."""
    destination = TEMPLATES_DIR / name
    if not destination.exists():
        console.print(f"[red]Error:[/red] Template '[bold]{name}[/bold]' not found.")
        return

    if typer.confirm(f"Remove template '{name}'?"):
        shutil.rmtree(destination)
        console.print(f"[green]Removed template '[bold]{name}[/bold]'.[/green]")
