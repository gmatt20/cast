from pathlib import Path

import questionary
from rich import box
from rich.align import Align
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from .commands import add, list_templates, remove
from .config import load_config, save_config
from .constants import BUILTIN_ADDONS, TEMPLATES_DIR, TERMINAL_EDITORS
from .editor import open_in_editor, pick_editor_interactive
from .manifest import load_manifest, prompt_variables
from .scaffolding import detect_present_addons, run_addons, scaffold_project
from .templates import clone_from_git, get_templates, install_starters

console = Console()

BACK = "__back__"


def draw_header():
    console.clear()
    console.print(
        Panel(
            Text("ol — outline", style="bold white", justify="center"),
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


def _install_starters_verbose() -> None:
    """Install bundled starters and show what arrived."""
    for name in install_starters():
        desc = load_manifest(TEMPLATES_DIR / name)["description"]
        console.print(f"  [green]✓[/green] [bold]{name}[/bold] — {desc}")


def run_onboarding() -> bool:
    """First-run flow when no templates exist yet. Returns True if it handled setup."""
    console.print(
        Align.center(
            Panel(
                "Welcome! [bold]ol[/bold] stamps out new projects from [bold]templates[/bold] — "
                f"ordinary folders saved in [dim]{TEMPLATES_DIR}[/dim].\n"
                "You don't have any templates yet.",
                title="[bold]First run[/bold]",
                box=box.ROUNDED,
                style="blue",
                width=APP_WIDTH,
            )
        )
    )

    action = questionary.select(
        "How would you like to start?",
        choices=[
            questionary.Choice(
                "  Install the starter templates (recommended)", value="starters"
            ),
            questionary.Choice("  Add my own template", value="manage"),
            questionary.Choice("  Skip for now", value="skip"),
        ],
    ).ask()

    if action == "starters":
        _install_starters_verbose()
        console.print(
            "\nNow pick [bold]Create project from template[/bold] and try one."
        )
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return True

    if action == "manage":
        run_template_management()
        return True

    return False


def run_interactive():
    """Main menu."""
    offered_onboarding = False
    last_created: tuple[str, Path, list[str]] | None = None
    while True:
        draw_header()
        if last_created:
            # keep the docs links around — the screen clear would otherwise eat them
            created_name, created_path, docs = last_created
            console.print(
                Align.center(
                    f"[dim]Last project:[/dim] [bold]{created_name}[/bold]  [dim]{created_path}[/dim]"
                )
            )
            if docs:
                console.print(
                    Align.center("[dim]docs:[/dim] " + "  ".join(docs))
                )
            console.print()
        templates = get_templates()

        if not templates and not offered_onboarding:
            offered_onboarding = True
            if run_onboarding():
                continue
            draw_header()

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
                console.print("[yellow]No templates available.[/yellow]")
                if questionary.confirm(
                    "Install the bundled starter templates?", default=True
                ).ask():
                    _install_starters_verbose()
                    console.print(
                        "\n[dim]Pick 'Create project from template' again to use one.[/dim]"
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
                present = detect_present_addons(TEMPLATES_DIR / template_choice)
                builtins = {k: v for k, v in builtins.items() if k not in present}
                if present:
                    console.print(
                        f"\n[dim]Already in this template: {', '.join(sorted(present))}[/dim]"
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
                last_created = (name, Path.cwd() / name, manifest["docs"])
                run_addons(Path.cwd() / name, selected_cmds)
                console.print()
                open_in_editor(Path.cwd() / name)
                if config.get("editor") not in TERMINAL_EDITORS:
                    console.input("\n[dim]Press Enter to continue...[/dim]")
