import shutil
import subprocess
import tempfile
from pathlib import Path

from rich.console import Console

from .constants import IGNORE_PATTERNS, STARTERS_DIR, TEMPLATES_DIR

console = Console()


def ensure_templates_dir():
    if not TEMPLATES_DIR.exists():
        TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)


# Returns a sorted list of all available template names
def get_templates() -> list[str]:
    ensure_templates_dir()
    return sorted(d.name for d in TEMPLATES_DIR.iterdir() if d.is_dir())


def template_rows() -> list[tuple[str, str, str]]:
    """(name, stack, description) for every saved template — the one
    listing format both the CLI and the interactive menu render."""
    from .inventory import scan
    from .manifest import load_manifest

    rows = []
    for name in get_templates():
        template_dir = TEMPLATES_DIR / name
        ecosystems = scan(template_dir, include_subdirs=True).ecosystems
        stack = "·".join(sorted(ecosystems))
        rows.append((name, stack, load_manifest(template_dir)["description"]))
    return rows


def get_starters() -> list[str]:
    """Names of the starter templates bundled inside the package."""
    if not STARTERS_DIR.exists():
        return []
    return sorted(d.name for d in STARTERS_DIR.iterdir() if d.is_dir())


def install_starters() -> list[str]:
    """Copy bundled starters into the templates dir; returns the names installed.

    Existing templates with the same name are left untouched.
    """
    ensure_templates_dir()
    installed = []
    for name in get_starters():
        destination = TEMPLATES_DIR / name
        if destination.exists():
            continue
        shutil.copytree(STARTERS_DIR / name, destination)
        installed.append(name)
    return installed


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
        # Create temporary directory
        clone_path = Path(tmp) / "repo"

        # Clone the repo into the temporary directory
        with console.status(f"[bold green]Cloning {url}...[/bold green]"):
            result = subprocess.run(
                ["git", "clone", "--depth=1", url, str(clone_path)],
                capture_output=True,
                text=True,
            )

        # If cloning doesn't succeed, like in the case of network failures
        if result.returncode != 0:
            console.print(
                f"[red]Error:[/red] Git clone failed:\n{result.stderr.strip()}"
            )
            return False

        # Copy from the temporary directory and pastes it into destination
        try:
            with console.status("[bold green]Saving template...[/bold green]"):
                shutil.copytree(
                    clone_path,
                    destination,
                    ignore=IGNORE_PATTERNS,
                    symlinks=False,
                    ignore_dangling_symlinks=True,
                )
        except Exception as e:
            if destination.exists():
                shutil.rmtree(destination)
            console.print(f"[red]Error:[/red] {e}")
            return False

    console.print(
        f"[green]Template '[bold]{template_name}[/bold]' added from {url}[/green]"
    )
    return True
