import json
import shutil
from pathlib import Path

import typer
from rich.console import Console

from .config import load_config
from .constants import BUILTIN_ADDONS, IGNORE_PATTERNS, TEMPLATES_DIR, VERSION
from .editor import open_in_editor
from .inventory import scan
from .manifest import load_manifest
from .scaffolding import detect_present_addons, run_addons, scaffold_project
from .templates import ensure_templates_dir, install_starters, template_rows

console = Console()
app = typer.Typer(
    help=(
        "Scaffold projects in seconds from your own templates. "
        "Run `cast` with no arguments for the interactive menu; every command "
        "also works headless for scripts and AI agents (use `list --json` "
        "and `info --json` to discover templates, then `init` with --addons)."
    )
)


def _show_version(value: bool):
    if value:
        print(f"cast {VERSION}")
        raise typer.Exit()


@app.callback()
def _main(
    version: bool = typer.Option(
        False,
        "--version",
        callback=_show_version,
        is_eager=True,
        help="Show the version and exit.",
    ),
):
    pass


@app.command()
def init(
    name: str,
    template_name: str,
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

    manifest = load_manifest(blueprint_dir)

    # Resolve add-on keys before scaffolding so bad input fails with no side effects
    addon_cmds: list[str] = []
    if addons:
        available = {
            **BUILTIN_ADDONS,
            **manifest["custom_addons"],
            **load_config().get("custom_addons", {}),
        }
        supported = manifest["supported_addons"]
        present = detect_present_addons(blueprint_dir)
        ecosystems = scan(blueprint_dir, include_subdirs=True).ecosystems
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
            eco = available[key].get("ecosystem")
            if eco and eco not in ecosystems:
                console.print(
                    f"  [yellow]⚠ skipped[/yellow] [bold]{key}[/bold] "
                    f"[dim](needs a {eco} project — none in this template)[/dim]"
                )
                continue
            addon_cmds.append(available[key]["cmd"])

    target_dir = scaffold_project(name, template_name, manifest)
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

    if included:
        console.print(
            f"[bold]Already included:[/bold] {', '.join(included)} "
            "[dim](won't be offered as add-ons)[/dim]"
        )
    if manifest["recommended_addons"]:
        console.print(
            f"[bold]Recommended add-ons:[/bold] {', '.join(manifest['recommended_addons'])}"
        )
    if manifest["custom_addons"]:
        console.print(
            "[bold]Template add-ons:[/bold] "
            + ", ".join(
                f"{key} [dim]({info['cmd']})[/dim]"
                for key, info in manifest["custom_addons"].items()
            )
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
    rows = template_rows()
    if as_json:
        print(
            json.dumps(
                [
                    {
                        "name": name,
                        "description": desc,
                        "stack": sorted(stack.split("·")) if stack else [],
                    }
                    for name, stack, desc in rows
                ],
                indent=2,
            )
        )
        return
    if not rows:
        console.print(
            "[yellow]No templates found.[/yellow] Add one with [bold]add[/bold]."
        )
        return

    width = max(len(name) for name, _, _ in rows)
    stack_width = max(len(stack) for _, stack, _ in rows)
    console.print()
    for name, stack, desc in rows:
        console.print(
            f"  [bold cyan]{name:<{width}}[/bold cyan]"
            f"  [blue]{stack:<{stack_width}}[/blue]"
            f"  [dim]{desc}[/dim]"
        )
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
