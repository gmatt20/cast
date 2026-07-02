import subprocess
from pathlib import Path

from rich.console import Console

from .constants import POST_INIT_HOOKS

console = Console()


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
                result = subprocess.run(
                    cmd, cwd=target_dir, capture_output=True, text=True
                )
            if result.returncode == 0:
                console.print(f"  [green]✓[/green] {label}")
            else:
                console.print(
                    f"  [yellow]⚠ {label} failed:[/yellow] {result.stderr.strip()}"
                )
