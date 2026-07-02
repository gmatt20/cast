from pathlib import Path

import questionary
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from .commands import add, list_templates, remove
from .config import load_config, save_config
from .constants import BUILTIN_ADDONS, TEMPLATES_DIR, TERMINAL_EDITORS
from .editor import open_in_editor, pick_editor_interactive
from .manifest import load_manifest, prompt_variables
from .scaffolding import run_addons, scaffold_project
from .templates import clone_from_git, get_templates

console = Console()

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
            list_templates()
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
                source = questionary.path(
                    "Source directory path: (Ctrl+C to go back)"
                ).ask()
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


def _manage_custom_addons(config: dict):
    """Add or remove user-defined custom add-ons."""
    while True:
        draw_header()
        custom = config.get("custom_addons", {})

        choices = [
            questionary.Choice("  Add custom add-on", value="add"),
        ]
        if custom:
            choices.append(questionary.Choice("  Remove custom add-on", value="remove"))
        choices.append(questionary.Choice("← Back", value=BACK))

        action = questionary.select("Custom Add-ons", choices=choices).ask()

        if not action or action == BACK:
            break

        console.print()

        if action == "add":
            label = questionary.text("Add-on label (e.g. 'My Tool'): ").ask()
            if not label:
                continue
            cmd = questionary.text("Command to run (e.g. 'npx my-tool init'): ").ask()
            if not cmd:
                continue
            key = label.lower().replace(" ", "-")
            if key in custom:
                overwrite = questionary.confirm(
                    f"An add-on named '{custom[key]['label']}' already exists. Overwrite?",
                    default=False,
                ).ask()
                if not overwrite:
                    continue
            custom[key] = {"label": label, "cmd": cmd.strip()}
            config["custom_addons"] = custom
            save_config(config)
            console.print(f"[green]Add-on '[bold]{label}[/bold]' saved.[/green]")
            console.input("\n[dim]Press Enter to continue...[/dim]")

        elif action == "remove":
            to_remove = questionary.select(
                "Remove which add-on?",
                choices=[
                    questionary.Choice(info["label"], value=k)
                    for k, info in custom.items()
                ]
                + [questionary.Choice("← Back", value=BACK)],
            ).ask()
            if not to_remove or to_remove == BACK:
                continue
            removed_label = custom.pop(to_remove)["label"]
            config["custom_addons"] = custom
            save_config(config)
            console.print(f"[green]Removed '[bold]{removed_label}[/bold]'.[/green]")
            console.input("\n[dim]Press Enter to continue...[/dim]")


def run_preferences():
    """Preferences submenu."""
    while True:
        draw_header()
        config = load_config()
        current = config.get("editor", "[dim]not set[/dim]")

        action = questionary.select(
            f"Preferences  (editor: {current})",
            choices=[
                questionary.Choice("  Set editor", value="editor"),
                questionary.Choice("  Manage custom add-ons", value="addons"),
                questionary.Choice("← Back", value=BACK),
            ],
        ).ask()

        if not action or action == BACK:
            break

        if action == "editor":
            editor = pick_editor_interactive()
            if editor:
                config["editor"] = editor
                save_config(config)
                console.print(f"[green]Editor set to '[bold]{editor}[/bold]'.[/green]")
                console.input("\n[dim]Press Enter to continue...[/dim]")

        elif action == "addons":
            _manage_custom_addons(config)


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
                questionary.Choice("  Preferences", value="prefs"),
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

        if action == "prefs":
            run_preferences()
            continue

        console.print()

        if action == "init":
            if not templates:
                console.print(
                    "[yellow]No templates available.[/yellow] Add one via Template Management."
                )
                console.input("\n[dim]Press Enter to continue...[/dim]")
            else:
                template_choices = []
                for t in templates:
                    desc = load_manifest(TEMPLATES_DIR / t)["description"]
                    template_choices.append(
                        questionary.Choice(f"{t} — {desc}" if desc else t, value=t)
                    )

                template_choice = questionary.select(
                    "Select a template:",
                    choices=template_choices
                    + [questionary.Choice("← Back", value=BACK)],
                ).ask()
                if not template_choice or template_choice == BACK:
                    continue

                name = questionary.text("Project name: (Ctrl+C to go back)").ask()
                if not name:
                    continue

                manifest = load_manifest(TEMPLATES_DIR / template_choice)
                variables = prompt_variables(manifest)

                config = load_config()
                custom = config.get("custom_addons", {})

                supported = manifest["supported_addons"]
                builtins = (
                    BUILTIN_ADDONS
                    if supported is None
                    else {k: v for k, v in BUILTIN_ADDONS.items() if k in supported}
                )
                recommended = set(manifest["recommended_addons"])

                all_addon_choices = [
                    questionary.Choice(
                        info["label"], value=info["cmd"], checked=key in recommended
                    )
                    for key, info in builtins.items()
                ] + [
                    questionary.Choice(info["label"], value=info["cmd"])
                    for info in custom.values()
                ]

                selected_cmds: list[str] = []
                if all_addon_choices:
                    console.print(
                        "\n[bold]Select add-ons[/bold]  "
                        "[dim]SPACE[/dim] [bold white]=toggle[/bold white]   "
                        "[dim]ENTER[/dim] [bold white]=confirm[/bold white]\n"
                    )
                    selected_cmds = questionary.checkbox(
                        "Add-ons:",
                        choices=all_addon_choices,
                    ).ask() or []
                    console.print()

                if scaffold_project(name, template_choice, variables, manifest) is None:
                    console.input("\n[dim]Press Enter to continue...[/dim]")
                    continue
                run_addons(Path.cwd() / name, selected_cmds)
                console.print()
                open_in_editor(Path.cwd() / name)
                if config.get("editor") not in TERMINAL_EDITORS:
                    console.input("\n[dim]Press Enter to continue...[/dim]")
