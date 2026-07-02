import subprocess
from pathlib import Path

from rich.console import Console

from .constants import POST_INIT_HOOKS

console = Console()


def _is_node_cmd(cmd: str) -> bool:
    return cmd.split()[0] in {"npx", "npm", "pnpm", "yarn", "bun", "bunx"}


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
