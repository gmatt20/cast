import shutil
from pathlib import Path

import typer
from jinja2 import Template
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .constants import IGNORE_PATTERNS, TEMPLATES_DIR
from .scaffolding import run_post_init
from .templates import ensure_templates_dir, get_templates

console = Console()
app = typer.Typer()


@app.command()
def init(name: str, template_name: str):
    """Initialize a new project from a managed template."""
    ensure_templates_dir()
    blueprint_dir = TEMPLATES_DIR / template_name
    target_dir = Path.cwd() / name

    if not blueprint_dir.exists():
        console.print(
            f"[red]Error:[/red] Template '[bold]{template_name}[/bold]' not found."
        )
        raise typer.Exit(code=1)

    target_dir.mkdir(parents=True, exist_ok=True)

    config_extensions = {".json", ".mjs", ".ts", ".js", ".css"}

    with console.status(f"[bold green]Scaffolding '{name}'...[/bold green]"):
        for blueprint_file in blueprint_dir.rglob("*"):
            relative_path = blueprint_file.relative_to(blueprint_dir)
            if any(part.startswith(".") for part in relative_path.parts):
                continue
            if "node_modules" in relative_path.parts:
                continue

            if blueprint_file.is_file():
                new_file_path = target_dir / relative_path
                new_file_path.parent.mkdir(parents=True, exist_ok=True)

                if relative_path.suffix in config_extensions:
                    shutil.copy2(blueprint_file, new_file_path)
                    console.print(f"  [dim]copied[/dim]  {relative_path}")
                else:
                    try:
                        content = blueprint_file.read_text(encoding="utf-8")
                        rendered = Template(content).render(project_name=name)
                        new_file_path.write_text(rendered, encoding="utf-8")
                        console.print(f"  [cyan]rendered[/cyan] {relative_path}")
                    except Exception:
                        shutil.copy2(blueprint_file, new_file_path)
                        console.print(f"  [yellow]raw copy[/yellow] {relative_path}")

    run_post_init(target_dir)

    console.print(
        Panel(
            f"[bold green]Project '{name}' is ready![/bold green]\n[dim]{target_dir}[/dim]",
            box=box.ROUNDED,
        )
    )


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
    for t in templates:
        table.add_row(t)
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
def remove(name: str):
    """Remove a managed template."""
    destination = TEMPLATES_DIR / name
    if not destination.exists():
        console.print(f"[red]Error:[/red] Template '[bold]{name}[/bold]' not found.")
        return

    if typer.confirm(f"Remove template '{name}'?"):
        shutil.rmtree(destination)
        console.print(f"[green]Removed template '[bold]{name}[/bold]'.[/green]")
