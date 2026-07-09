import json
import shutil
import subprocess
from pathlib import Path

from rich import box
from rich.console import Console
from rich.panel import Panel

from .constants import BUILTIN_ADDONS, MANIFEST_FILE, TEMPLATES_DIR
from .inventory import has_python_manifest, install_commands, project_dirs, scan
from .manifest import load_manifest
from .templates import ensure_templates_dir

console = Console()


def scaffold_project(
    name: str,
    template_name: str,
    manifest: dict | None = None,
) -> Path | None:
    """Copy a template into ./name byte-for-byte, then run post-init.

    Returns the project directory, or None if the template doesn't exist.
    """
    ensure_templates_dir()
    blueprint_dir = TEMPLATES_DIR / template_name
    target_dir = Path.cwd() / name

    if not blueprint_dir.exists():
        console.print(
            f"[red]Error:[/red] Template '[bold]{template_name}[/bold]' not found."
        )
        return None

    if manifest is None:
        manifest = load_manifest(blueprint_dir)

    target_dir.mkdir(parents=True, exist_ok=True)

    copied = 0
    with console.status(f"[bold green]Scaffolding '{name}'...[/bold green]"):
        for blueprint_file in blueprint_dir.rglob("*"):
            relative_path = blueprint_file.relative_to(blueprint_dir)
            if any(part.startswith(".") for part in relative_path.parts):
                continue
            if "node_modules" in relative_path.parts:
                continue
            if str(relative_path) == MANIFEST_FILE:
                continue

            if blueprint_file.is_file():
                new_file_path = target_dir / relative_path
                new_file_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(blueprint_file, new_file_path)
                copied += 1

    console.print(f"  [green]✓[/green] {copied} files copied")

    run_post_init(target_dir, manifest["post_init"])

    body = f"[bold green]Project '{name}' is ready![/bold green]\n[dim]{target_dir}[/dim]"
    steps = _next_steps(name, target_dir)
    body += "\n\n[bold]Next steps[/bold]\n" + "\n".join(
        f"  [cyan]{step}[/cyan]" for step in steps
    )
    if manifest["docs"]:
        body += "\n\n[bold]Docs[/bold]\n" + "\n".join(
            f"  [link={url}]{url}[/link]" for url in manifest["docs"]
        )
    console.print(Panel(body, box=box.ROUNDED))
    return target_dir


def _is_node_cmd(cmd: str) -> bool:
    return cmd.split()[0] in {"npx", "npm", "pnpm", "yarn", "bun", "bunx"}


def _next_steps(name: str, target_dir: Path) -> list[str]:
    """What to type next: cd in, then the project's own dev command if it
    declares one (using the same package manager the installs used)."""
    for directory in project_dirs(target_dir):
        package_json = directory / "package.json"
        if not package_json.is_file():
            continue
        try:
            scripts = json.loads(package_json.read_text(encoding="utf-8")).get(
                "scripts", {}
            )
        except Exception:
            scripts = {}
        script = next((s for s in ("dev", "start") if s in scripts), None)
        if script:
            rel = name if directory == target_dir else f"{name}/{directory.name}"
            manager = scan(directory).package_managers.get("node", "npm")
            return [f"cd {rel}", f"{manager} run {script}"]

    steps = [f"cd {name}"]
    if (target_dir / ".venv").is_dir():
        steps.append("source .venv/bin/activate")
    return steps


def detect_present_addons(project_dir: Path) -> set[str]:
    """Built-in add-on keys already satisfied by a template or project.

    Checks declared dependencies across every recognized ecosystem plus
    well-known config files — in the project root and its immediate
    subdirectories, so a fullstack template's frontend/ counts too.
    """
    deps = scan(project_dir, include_subdirs=True).deps
    dirs = project_dirs(project_dir)
    present = set()
    for key, info in BUILTIN_ADDONS.items():
        if deps & set(info.get("detect", ())):
            present.add(key)
        elif any((d / f).exists() for d in dirs for f in info.get("detect_files", ())):
            present.add(key)
    return present


def run_addons(target_dir: Path, addon_cmds: list[str]):
    """Run selected add-on commands inside the project directory."""
    if not addon_cmds:
        return
    console.print()
    succeeded: list[str] = []
    failed: list[str] = []
    skipped: list[str] = []
    has_package_json = (target_dir / "package.json").exists()

    for cmd in addon_cmds:
        if _is_node_cmd(cmd) and not has_package_json:
            console.print(
                f"  [yellow]⚠ skipped[/yellow] [bold]{cmd}[/bold] "
                "[dim](no package.json in project)[/dim]"
            )
            skipped.append(cmd)
            continue
        console.print(f"\n[bold blue]▶[/bold blue] [bold]{cmd}[/bold]")
        result = subprocess.run(cmd, cwd=target_dir, shell=True)
        if result.returncode == 0:
            console.print(f"  [green]✓[/green] {cmd}")
            succeeded.append(cmd)
        else:
            console.print(f"  [red]✗ exited with code {result.returncode}[/red]")
            failed.append(cmd)

    if len(addon_cmds) > 1:
        console.rule("[bold]Add-on summary[/bold]")
        for cmd in succeeded:
            console.print(f"  [green]✓[/green] {cmd}")
        for cmd in skipped:
            console.print(f"  [yellow]⚠[/yellow] {cmd} [dim](skipped)[/dim]")
        for cmd in failed:
            console.print(f"  [red]✗[/red] {cmd}")


def _run_step(target_dir: Path, cmd: list[str] | str):
    # manifest post_init commands are shell strings; detected installs are argv lists
    use_shell = isinstance(cmd, str)
    label = cmd if use_shell else " ".join(cmd)
    try:
        with console.status(f"[bold green]Running {label}...[/bold green]"):
            result = subprocess.run(
                cmd, cwd=target_dir, shell=use_shell, capture_output=True, text=True
            )
    except FileNotFoundError:
        tool = label.split()[0]
        console.print(
            f"  [yellow]⚠ skipped[/yellow] {label} "
            f"[dim]({tool} is not installed)[/dim]"
        )
        return
    if result.returncode == 0:
        console.print(f"  [green]✓[/green] {label}")
    else:
        console.print(f"  [yellow]⚠ {label} failed:[/yellow] {result.stderr.strip()}")


def run_post_init(target_dir: Path, commands: list[str] | None = None):
    """Run git init, then the manifest's post_init commands if given,
    otherwise the installs the project's own manifests call for
    (lockfile-aware: a pnpm template gets pnpm, a uv project gets uv).

    An explicit empty list means the template opted out of installs.
    """
    console.print()

    with console.status("[bold green]Running git init...[/bold green]"):
        result = subprocess.run(
            ["git", "init"], cwd=target_dir, capture_output=True, text=True
        )
    if result.returncode == 0:
        console.print("  [green]✓[/green] git init")
    else:
        console.print(f"  [yellow]⚠ git init failed:[/yellow] {result.stderr.strip()}")

    if commands is not None:
        for cmd in commands:
            _run_step(target_dir, cmd)
        return

    dirs = project_dirs(target_dir)

    # If any subdir has its own Python project, skip root-level Python install
    # to avoid misinterpreting monorepo config files as installable packages
    subdirs_have_python = any(has_python_manifest(d) for d in dirs[1:])

    for search_dir in dirs:
        include_python = not (search_dir == target_dir and subdirs_have_python)
        for cmd in install_commands(search_dir, include_python=include_python):
            _run_step(search_dir, cmd)
