import typer
import shutil
import sys
import subprocess
import tempfile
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

IGNORE_PATTERNS = shutil.ignore_patterns(
    "node_modules", ".venv", ".git", "__pycache__", "*.pyc", ".DS_Store"
)

# Maps a sentinel file to the install command to run in the project root
POST_INIT_HOOKS = [
    ("package.json",      ["npm", "install"]),
    ("requirements.txt",  ["pip", "install", "-r", "requirements.txt"]),
    ("pyproject.toml",    ["pip", "install", "-e", "."]),
    ("go.mod",            ["go", "mod", "tidy"]),
    ("Cargo.toml",        ["cargo", "build"]),
    ("Gemfile",           ["bundle", "install"]),
]


def ensure_templates_dir():
    if not TEMPLATES_DIR.exists():
        TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)


def get_templates() -> list[str]:
    ensure_templates_dir()
    return [d.name for d in TEMPLATES_DIR.iterdir() if d.is_dir()]


def run_post_init(target_dir: Path):
    """Run git init and any detected install commands in the new project."""
    console.print()

    with console.status("[bold green]Running git init...[/bold green]"):
        result = subprocess.run(
            ["git", "init"], cwd=target_dir, capture_output=True, text=True
        )
    if result.returncode == 0:
        console.print("  [green]✓[/green] git init")
    else:
        console.print(f"  [yellow]⚠ git init failed:[/yellow] {result.stderr.strip()}")

    for sentinel, cmd in POST_INIT_HOOKS:
        if (target_dir / sentinel).exists():
            label = " ".join(cmd)
            with console.status(f"[bold green]Running {label}...[/bold green]"):
                result = subprocess.run(cmd, cwd=target_dir, capture_output=True, text=True)
            if result.returncode == 0:
                console.print(f"  [green]✓[/green] {label}")
            else:
                console.print(f"  [yellow]⚠ {label} failed:[/yellow] {result.stderr.strip()}")


@app.command()
def init(name: str, template_name: str):
    """Initialize a new project from a managed template."""
    ensure_templates_dir()
    blueprint_dir = TEMPLATES_DIR / template_name
    target_dir = Path.cwd() / name

    if not blueprint_dir.exists():
        console.print(f"[red]Error:[/red] Template '[bold]{template_name}[/bold]' not found.")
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


@app.command()
def list():
    """List all available templates."""
    templates = get_templates()
    if not templates:
        console.print("[yellow]No templates found.[/yellow] Add one with [bold]add[/bold].")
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
        console.print(f"[red]Error:[/red] Source directory '[bold]{source}[/bold]' not found.")
        raise typer.Exit(code=1)

    if destination.exists():
        console.print(
            f"[red]Error:[/red] Template '[bold]{template_name}[/bold]' already exists. "
            "Remove it first with [bold]remove[/bold]."
        )
        raise typer.Exit(code=1)

    ensure_templates_dir()

    try:
        with console.status("[bold green]Copying template...[/bold green]"):
            shutil.copytree(source_path, destination, ignore=IGNORE_PATTERNS)
    except Exception as e:
        if destination.exists():
            shutil.rmtree(destination)
        console.print(f"[red]Error:[/red] Failed to copy template: {e}")
        raise typer.Exit(code=1)

    console.print(f"[green]Template '[bold]{template_name}[/bold]' added.[/green]")


def clone_from_git(template_name: str, url: str):
    """Clone a Git repo and save it as a template."""
    destination = TEMPLATES_DIR / template_name

    if destination.exists():
        console.print(
            f"[red]Error:[/red] Template '[bold]{template_name}[/bold]' already exists. "
            "Remove it first."
        )
        return False

    ensure_templates_dir()

    with tempfile.TemporaryDirectory() as tmp:
        clone_path = Path(tmp) / "repo"

        with console.status(f"[bold green]Cloning {url}...[/bold green]"):
            result = subprocess.run(
                ["git", "clone", "--depth=1", url, str(clone_path)],
                capture_output=True,
                text=True,
            )

        if result.returncode != 0:
            console.print(f"[red]Error:[/red] Git clone failed:\n{result.stderr.strip()}")
            return False

        try:
            with console.status("[bold green]Saving template...[/bold green]"):
                shutil.copytree(clone_path, destination, ignore=IGNORE_PATTERNS)
        except Exception as e:
            if destination.exists():
                shutil.rmtree(destination)
            console.print(f"[red]Error:[/red] {e}")
            return False

    console.print(f"[green]Template '[bold]{template_name}[/bold]' added from {url}[/green]")
    return True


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

            source_type = questionary.select(
                "Add from:",
                choices=[
                    questionary.Choice("  Local directory", value="local"),
                    questionary.Choice("  Git URL", value="git"),
                    questionary.Choice("← Back", value=BACK),
                ],
            ).ask()

            if not source_type or source_type == BACK:
                continue

            if source_type == "local":
                source = questionary.path("Source directory path: (Ctrl+C to go back)").ask()
                if not source:
                    continue
                add(template_name, source)

            elif source_type == "git":
                url = questionary.text("Git URL: (Ctrl+C to go back)").ask()
                if not url:
                    continue
                clone_from_git(template_name, url)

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
