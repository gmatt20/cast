import subprocess
from pathlib import Path

import questionary
from rich.console import Console

from .config import load_config, save_config
from .constants import TERMINAL_EDITORS
from .theme import Q_STYLE

console = Console()


KNOWN_EDITORS = [
    questionary.Choice("VS Code", value="code"),
    questionary.Choice("Cursor", value="cursor"),
    questionary.Choice("Neovim", value="nvim"),
    questionary.Choice("Vim", value="vim"),
    questionary.Choice("Zed", value="zed"),
    questionary.Choice("Sublime Text", value="subl"),
    questionary.Choice("WebStorm", value="webstorm"),
    questionary.Choice("PyCharm", value="pycharm"),
    questionary.Choice("Emacs", value="emacs"),
    questionary.Choice("Custom…", value="__custom__"),
    questionary.Choice("← Back", value="__back__"),
]


def pick_editor_interactive() -> str | None:
    """Prompt the user to pick an editor. Returns the command string or None."""
    choice = questionary.select(
        "Choose your editor:", choices=KNOWN_EDITORS, style=Q_STYLE
    ).ask()
    if not choice or choice == "__back__":
        return None
    if choice == "__custom__":
        custom = questionary.text(
            "Enter the editor command (e.g. hx, nano, subl):", style=Q_STYLE
        ).ask()
        return custom.strip() if custom else None
    return choice


def open_in_editor(project_dir: Path):
    """Offer to open the project in the configured editor."""
    config = load_config()
    editor = config.get("editor")

    if editor:
        if not questionary.confirm(f"Open in {editor}?", default=True, style=Q_STYLE).ask():
            return
    else:
        if not questionary.confirm("Open in an editor?", default=True, style=Q_STYLE).ask():
            return
        editor = pick_editor_interactive()
        if not editor:
            return
        config["editor"] = editor
        save_config(config)
        console.print(
            f"[dim]Editor saved as '[bold]{editor}[/bold]' — you can change it in Preferences.[/dim]"
        )

    try:
        if editor in TERMINAL_EDITORS:
            # Terminal editors take over stdin/stdout — block until the user exits
            subprocess.run([editor, str(project_dir)])
        else:
            # GUI editors open in their own window — don't block
            subprocess.Popen([editor, str(project_dir)])
    except FileNotFoundError:
        console.print(
            f"[red]Could not launch '[bold]{editor}[/bold]'. Is it installed and on your PATH?[/red]"
        )
