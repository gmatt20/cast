import typer
import shutil
import sys
from pathlib import Path
from jinja2 import Template
import questionary
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich import box

app = typer.Typer()
console = Console()

TEMPLATES_DIR = Path.home() / ".project_templates"


def ensure_templates_dir():
    if not TEMPLATES_DIR.exists():
        TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)


def get_templates() -> list[str]:
    ensure_templates_dir()
    return [d.name for d in TEMPLATES_DIR.iterdir() if d.is_dir()]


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

    console.print(
        Panel(
            f"[bold green]Project '{name}' is ready![/bold green]\n[dim]{target_dir}[/dim]",
            box=box.ROUNDED,
        )
    )


@app.command()
def list():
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
    source_path = Path(source).expanduser().resolve()
    destination = TEMPLATES_DIR / template_name

    if not source_path.exists() or not source_path.is_dir():
        console.print(
            f"[red]Error:[/red] Source directory '[bold]{source}[/bold]' not found."
        )
        raise typer.Exit(code=1)

    if destination.exists():
        console.print(
            f"[red]Error:[/red] Template '[bold]{template_name}[/bold]' already exists. "
            "Remove it first with [bold]remove[/bold]."
        )
        raise typer.Exit(code=1)

    ensure_templates_dir()

    ignore = shutil.ignore_patterns(
        "node_modules", ".venv", ".git", "__pycache__", "*.pyc", ".DS_Store"
    )

    try:
        with console.status(f"[bold green]Copying template...[/bold green]"):
            shutil.copytree(source_path, destination, ignore=ignore)
    except Exception as e:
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


BACK = "__back__"


def draw_header():
    console.clear()
    console.print(
        Panel(
            Text("Project CLI", style="bold white", justify="center"),
            subtitle="[dim]Spin up projects in seconds[/dim]",
            box=box.DOUBLE_EDGE,
            style="bold blue",
        )
    )


def run_template_management():
    """Submenu for managing templates."""
    while True:
        draw_header()
        templates = get_templates()

        action = questionary.select(
            "Template Management",
            choices=[
                questionary.Choice("  Add a new template", value="add"),
                questionary.Choice("  List templates", value="list"),
                questionary.Choice("  Remove a template", value="remove"),
                questionary.Choice("← Back", value=BACK),
            ],
        ).ask()

        if not action or action == BACK:
            break

        console.print()

        if action == "list":
            list()
            console.input("\n[dim]Press Enter to continue...[/dim]")

        elif action == "add":
            template_name = questionary.text("Template name: (Ctrl+C to go back)").ask()
            if not template_name:
                continue

            source = questionary.path("Source directory path: (Ctrl+C to go back)").ask()
            if not source:
                continue

            add(template_name, source)
            console.input("\n[dim]Press Enter to continue...[/dim]")

        elif action == "remove":
            if not templates:
                console.print("[yellow]No templates to remove.[/yellow]")
                console.input("\n[dim]Press Enter to continue...[/dim]")
            else:
                template_to_remove = questionary.select(
                    "Select template to remove:",
                    choices=templates + [questionary.Choice("← Back", value=BACK)],
                ).ask()
                if not template_to_remove or template_to_remove == BACK:
                    continue

                remove(template_to_remove)
                console.input("\n[dim]Press Enter to continue...[/dim]")


def run_interactive():
    """Main menu."""
    while True:
        draw_header()
        templates = get_templates()

        action = questionary.select(
            "What would you like to do?",
            choices=[
                questionary.Choice("  Create project from template", value="init"),
                questionary.Choice("  Template management", value="manage"),
                questionary.Choice("  Exit", value="exit"),
            ],
        ).ask()

        if action == "exit" or action is None:
            console.clear()
            console.print("[dim]Bye![/dim]")
            break

        if action == "manage":
            run_template_management()
            continue

        console.print()

        if action == "init":
            if not templates:
                console.print("[yellow]No templates available.[/yellow] Add one via Template Management.")
                console.input("\n[dim]Press Enter to continue...[/dim]")
            else:
                template_choice = questionary.select(
                    "Select a template:",
                    choices=templates + [questionary.Choice("← Back", value=BACK)],
                ).ask()
                if not template_choice or template_choice == BACK:
                    continue

                name = questionary.text("Project name: (Ctrl+C to go back)").ask()
                if not name:
                    continue

                init(name, template_choice)
                console.input("\n[dim]Press Enter to continue...[/dim]")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        app()
    else:
        run_interactive()
