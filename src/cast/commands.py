import json
import shutil
from pathlib import Path

import typer
from rich import box
from rich.console import Console
from rich.table import Table

from .config import load_config
from .constants import BUILTIN_ADDONS, IGNORE_PATTERNS, TEMPLATES_DIR
from .editor import open_in_editor
from .inventory import scan
from .manifest import load_manifest, prompt_variables
from .scaffolding import detect_present_addons, run_addons, scaffold_project
from .templates import ensure_templates_dir, get_templates, install_starters

console = Console()
app = typer.Typer(
    help=(
        "Scaffold projects in seconds from your own templates. "
        "Run `cast` with no arguments for the interactive menu; every command "
        "also works headless for scripts and AI agents (use `list --json` "
        "and `info --json` to discover templates, then `init` with --var/--addons)."
    )
)


@app.command()
def init(
    name: str,
    template_name: str,
    var: list[str] = typer.Option(
        [],
        "--var",
        help="Set a template variable as KEY=VALUE (repeatable). "
        "Unset variables are prompted, or fall back to their defaults without a TTY.",
    ),
    addons: str = typer.Option(
        "",
        "--addons",
        help="Comma-separated add-on keys to run after scaffolding "
        "(see `cast info <template>` for supported keys).",
    ),
    open_editor: bool = typer.Option(
        False, "--open", help="Open the new project in your configured editor."
    ),
):
    """Initialize a new project from a managed template."""
    blueprint_dir = TEMPLATES_DIR / template_name
    if not blueprint_dir.exists():
        console.print(
            f"[red]Error:[/red] Template '[bold]{template_name}[/bold]' not found."
        )
        raise typer.Exit(code=1)

    overrides: dict[str, str] = {}
    for item in var:
        key, sep, value = item.partition("=")
        if not sep or not key.strip():
            console.print(f"[red]Error:[/red] --var expects KEY=VALUE, got '{item}'.")
            raise typer.Exit(code=1)
        overrides[key.strip()] = value

    manifest = load_manifest(blueprint_dir)

    # Resolve add-on keys before scaffolding so bad input fails with no side effects
    addon_cmds: list[str] = []
    if addons:
        available = {**BUILTIN_ADDONS, **load_config().get("custom_addons", {})}
        supported = manifest["supported_addons"]
        present = detect_present_addons(blueprint_dir)
        for key in [k.strip() for k in addons.split(",") if k.strip()]:
            if key not in available:
                console.print(
                    f"[red]Error:[/red] Unknown add-on '[bold]{key}[/bold]'. "
                    f"Available: {', '.join(available)}"
                )
                raise typer.Exit(code=1)
            if key in present:
                console.print(
                    f"  [yellow]⚠ skipped[/yellow] [bold]{key}[/bold] "
                    "[dim](already in this template)[/dim]"
                )
                continue
            if key in BUILTIN_ADDONS and supported is not None and key not in supported:
                console.print(
                    f"  [yellow]⚠ skipped[/yellow] [bold]{key}[/bold] "
                    "[dim](not supported by this template)[/dim]"
                )
                continue
            addon_cmds.append(available[key]["cmd"])

    variables = prompt_variables(manifest, overrides)
    target_dir = scaffold_project(name, template_name, variables, manifest)
    if target_dir is None:
        raise typer.Exit(code=1)
    run_addons(target_dir, addon_cmds)
    if open_editor:
        open_in_editor(target_dir)


@app.command()
def info(
    template_name: str,
    as_json: bool = typer.Option(
        False, "--json", help="Machine-readable output for scripts and AI agents."
    ),
):
    """Show a template's manifest: description, variables, add-ons, docs."""
    blueprint_dir = TEMPLATES_DIR / template_name
    if not blueprint_dir.exists():
        console.print(
            f"[red]Error:[/red] Template '[bold]{template_name}[/bold]' not found."
        )
        raise typer.Exit(code=1)

    manifest = load_manifest(blueprint_dir)
    included = sorted(detect_present_addons(blueprint_dir))
    inventory = scan(blueprint_dir, include_subdirs=True)
    stack = {
        "ecosystems": sorted(inventory.ecosystems),
        "package_managers": inventory.package_managers,
        "dependencies": sorted(inventory.deps),
    }
    if as_json:
        print(
            json.dumps(
                {
                    "name": template_name,
                    **manifest,
                    "included_addons": included,
                    "stack": stack,
                },
                indent=2,
            )
        )
        return

    console.print(f"\n[bold cyan]{template_name}[/bold cyan]")
    if manifest["description"]:
        console.print(f"  {manifest['description']}")
    if inventory.ecosystems:
        parts = [
            f"{eco} ({inventory.package_managers[eco]})"
            for eco in sorted(inventory.ecosystems)
        ]
        console.print(f"  [bold]Stack:[/bold] {', '.join(parts)}")

    if manifest["variables"]:
        table = Table(title="Variables", box=box.SIMPLE_HEAVY)
        table.add_column("Name", style="bold")
        table.add_column("Prompt", style="dim")
        table.add_column("Default")
        for v in manifest["variables"]:
            table.add_row(v["name"], str(v.get("prompt", "")), str(v.get("default", "")))
        console.print(table)

    if included:
        console.print(
            f"[bold]Already included:[/bold] {', '.join(included)} "
            "[dim](won't be offered as add-ons)[/dim]"
        )
    if manifest["recommended_addons"]:
        console.print(
            f"[bold]Recommended add-ons:[/bold] {', '.join(manifest['recommended_addons'])}"
        )
    if manifest["supported_addons"] is not None:
        console.print(
            "[bold]Supported add-ons:[/bold] "
            + (", ".join(manifest["supported_addons"]) or "[dim]none[/dim]")
        )
    if manifest["post_init"] is not None:
        console.print(
            "[bold]Post-init:[/bold] "
            + ("; ".join(manifest["post_init"]) or "[dim]installs disabled[/dim]")
        )
    if manifest["docs"]:
        console.print("[bold]Docs:[/bold]")
        for url in manifest["docs"]:
            console.print(f"  [link={url}]{url}[/link]")


@app.command("list")
def list_templates(
    as_json: bool = typer.Option(
        False, "--json", help="Machine-readable output for scripts and AI agents."
    ),
):
    """List all available templates."""
    templates = get_templates()
    if as_json:
        print(
            json.dumps(
                [
                    {
                        "name": t,
                        "description": load_manifest(TEMPLATES_DIR / t)["description"],
                    }
                    for t in templates
                ],
                indent=2,
            )
        )
        return
    if not templates:
        console.print(
            "[yellow]No templates found.[/yellow] Add one with [bold]add[/bold]."
        )
        return

    width = max(len(t) for t in templates)
    console.print()
    for t in templates:
        desc = load_manifest(TEMPLATES_DIR / t)["description"] or ""
        console.print(f"  [bold cyan]{t:<{width}}[/bold cyan]  [dim]{desc}[/dim]")
    console.print()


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
    console.print("\nTry: [bold]cast init myapp starter[/bold]")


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
