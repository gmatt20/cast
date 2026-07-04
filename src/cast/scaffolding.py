import json
import shutil
import subprocess
import sys
from pathlib import Path

from jinja2 import Template
from rich import box
from rich.console import Console
from rich.panel import Panel

from .constants import BUILTIN_ADDONS, MANIFEST_FILE, POST_INIT_HOOKS, TEMPLATES_DIR
from .manifest import load_manifest
from .templates import ensure_templates_dir

console = Console()

# Extensions that are copied verbatim instead of rendered through Jinja
CONFIG_EXTENSIONS = {".json", ".mjs", ".ts", ".js", ".css"}


def scaffold_project(
    name: str,
    template_name: str,
    variables: dict | None = None,
    manifest: dict | None = None,
) -> Path | None:
    """Copy and render a template into ./name, then run post-init.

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
    context = {"project_name": name, **(variables or {})}

    target_dir.mkdir(parents=True, exist_ok=True)

    rendered_count = 0
    copied_count = 0
    raw_copies: list[str] = []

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

                if relative_path.suffix in CONFIG_EXTENSIONS:
                    shutil.copy2(blueprint_file, new_file_path)
                    copied_count += 1
                else:
                    try:
                        content = blueprint_file.read_text(encoding="utf-8")
                        rendered = Template(content).render(**context)
                        new_file_path.write_text(rendered, encoding="utf-8")
                        rendered_count += 1
                    except Exception:
                        shutil.copy2(blueprint_file, new_file_path)
                        raw_copies.append(str(relative_path))

    total = rendered_count + copied_count + len(raw_copies)
    console.print(
        f"  [green]✓[/green] {total} files "
        f"[dim]({rendered_count} rendered, {copied_count + len(raw_copies)} copied)[/dim]"
    )
    # raw copies are the only per-file lines worth reading — they may need attention
    for path in raw_copies:
        console.print(
            f"  [yellow]⚠ raw copy[/yellow] {path} [dim](couldn't render; copied unchanged)[/dim]"
        )

    run_post_init(target_dir, manifest["post_init"])

    body = f"[bold green]Project '{name}' is ready![/bold green]\n[dim]{target_dir}[/dim]"
    if manifest["docs"]:
        body += "\n\n[bold]Docs[/bold]\n" + "\n".join(
            f"  [link={url}]{url}[/link]" for url in manifest["docs"]
        )
    console.print(Panel(body, box=box.ROUNDED))
    return target_dir


def _is_node_cmd(cmd: str) -> bool:
    return cmd.split()[0] in {"npx", "npm", "pnpm", "yarn", "bun", "bunx"}


def detect_present_addons(project_dir: Path) -> set[str]:
    """Built-in add-on keys already satisfied by a template or project.

    Checks package.json dependencies and well-known config files, so
    e.g. a Next.js template that ships Tailwind isn't offered Tailwind again.
    """
    deps: set[str] = set()
    package_json = project_dir / "package.json"
    if package_json.exists():
        try:
            data = json.loads(package_json.read_text(encoding="utf-8"))
            for section in ("dependencies", "devDependencies"):
                if isinstance(data.get(section), dict):
                    deps.update(data[section])
        except Exception:
            pass

    present = set()
    for key, info in BUILTIN_ADDONS.items():
        if deps & set(info.get("detect", ())):
            present.add(key)
        elif any((project_dir / f).exists() for f in info.get("detect_files", ())):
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
        console.rule(f"[bold blue]{cmd}[/bold blue]")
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


def _run_step(target_dir: Path, cmd: list[str]):
    label = " ".join(cmd)
    with console.status(f"[bold green]Running {label}...[/bold green]"):
        result = subprocess.run(cmd, cwd=target_dir, capture_output=True, text=True)
    if result.returncode == 0:
        console.print(f"  [green]✓[/green] {label}")
    else:
        console.print(f"  [yellow]⚠ {label} failed:[/yellow] {result.stderr.strip()}")


def run_post_init(target_dir: Path, commands: list[str] | None = None):
    """Run git init, then the manifest's post_init commands if given,
    otherwise any install commands detected via sentinel files.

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
            _run_step(target_dir, cmd.split())
        return

    is_python = (target_dir / "requirements.txt").exists() or (
        target_dir / "pyproject.toml"
    ).exists()

    if is_python:
        _run_step(target_dir, [sys.executable, "-m", "venv", ".venv"])
        venv_bin = target_dir / ".venv" / ("Scripts" if sys.platform == "win32" else "bin")
        venv_pip = str(venv_bin / "pip")

    for sentinel, cmd in POST_INIT_HOOKS:
        if (target_dir / sentinel).exists():
            # Redirect pip calls into the venv
            if is_python and cmd[0] == "pip":
                cmd = [venv_pip] + cmd[1:]
            _run_step(target_dir, cmd)
