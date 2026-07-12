from pathlib import Path

import questionary
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .commands import add, remove
from .config import load_config, save_config
from .constants import BUILTIN_ADDONS, TEMPLATES_DIR, VERSION
from .editor import open_in_editor, pick_editor_interactive
from .inventory import scan
from .manifest import load_manifest
from .scaffolding import detect_present_addons, run_addons, scaffold_project
from .templates import clone_from_git, get_templates, install_starters, template_rows
from .theme import Q_STYLE

console = Console()

BACK = "__back__"


_LOGO = """\
        == ==
     ===== =====
  ===   == ==   ===
==   ====   ====   ==
==  ==         ==  ==
==  ==         ==  ==
==  ==         ==  ==
==   ====   ====   ==
  ===   == ==   ===
     ===== =====
        == =="""

_WORDMARK = """\
 ██████╗ █████╗ ███████╗████████╗
██╔════╝██╔══██╗██╔════╝╚══██╔══╝
██║     ███████║███████╗   ██║
██║     ██╔══██║╚════██║   ██║
╚██████╗██║  ██║███████║   ██║
 ╚═════╝╚═╝  ╚═╝╚══════╝   ╚═╝"""


def draw_header():
    console.clear()
    console.print()
    logo_lines = _LOGO.splitlines()
    tagline = f"[dim]spin up projects in seconds · v{VERSION}[/dim]"
    # logo beside the name when there's room; small terminals get the slim header
    if console.width >= 70 and console.height >= len(logo_lines) + 14:
        grid = Table.grid(padding=(0, 4))
        grid.add_column()
        grid.add_column(vertical="middle")
        grid.add_row(
            Text(_LOGO, style="blue"),
            Text.from_markup(f"[bold blue]{_WORDMARK}[/bold blue]\n\n{tagline}"),
        )
        console.print(grid)
        console.print()
        console.rule(style="blue")
    else:
        console.rule(f"[bold blue]cast[/bold blue] {tagline}", style="blue")
    console.print()


def pause():
    """Let the user read output before the next screen clear."""
    console.input("\n[dim]Press Enter to continue...[/dim]")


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
            style=Q_STYLE,
        ).ask()

        if not action or action == BACK:
            break

        console.print()

        if action == "list":
            draw_header()
            rows = template_rows()
            if not rows:
                console.print("[yellow]No templates found.[/yellow] Add one first.")
            else:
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
            pause()

        elif action == "add":
            template_name = questionary.text(
                "Template name: (Ctrl+C to go back)", style=Q_STYLE
            ).ask()
            if not template_name:
                continue

            source_type = questionary.select(
                "Add from:",
                choices=[
                    questionary.Choice("  Local directory", value="local"),
                    questionary.Choice("  Git URL", value="git"),
                    questionary.Choice("← Back", value=BACK),
                ],
                style=Q_STYLE,
            ).ask()

            if not source_type or source_type == BACK:
                continue

            if source_type == "local":
                source = questionary.path(
                    "Source directory path: (Ctrl+C to go back)", style=Q_STYLE
                ).ask()
                if not source:
                    continue
                add(template_name, source)
                pause()

            elif source_type == "git":
                url = questionary.text(
                    "Git URL: (Ctrl+C to go back)", style=Q_STYLE
                ).ask()
                if not url:
                    continue
                clone_from_git(template_name, url)
                pause()

        elif action == "remove":
            if not templates:
                console.print("[yellow]No templates to remove.[/yellow]")
                pause()
            else:
                console.print(
                    "\n[bold]Select templates to remove[/bold]  [dim]SPACE=toggle   ENTER=confirm[/dim]\n"
                )
                to_remove = questionary.checkbox(
                    "Remove:",
                    choices=templates,
                    style=Q_STYLE,
                ).ask()
                if not to_remove:
                    continue
                for t in to_remove:
                    remove(t)
                pause()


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

        action = questionary.select(
            "Custom Add-ons", choices=choices, style=Q_STYLE
        ).ask()

        if not action or action == BACK:
            break

        console.print()

        if action == "add":
            label = questionary.text(
                "Add-on label (e.g. 'My Tool'): ", style=Q_STYLE
            ).ask()
            if not label:
                continue
            cmd = questionary.text(
                "Command to run (e.g. 'npx my-tool init'): ", style=Q_STYLE
            ).ask()
            if not cmd:
                continue
            key = label.lower().replace(" ", "-")
            if key in custom:
                overwrite = questionary.confirm(
                    f"An add-on named '{custom[key]['label']}' already exists. Overwrite?",
                    default=False,
                    style=Q_STYLE,
                ).ask()
                if not overwrite:
                    continue
            custom[key] = {"label": label, "cmd": cmd.strip()}
            config["custom_addons"] = custom
            save_config(config)
            console.print(f"[green]Add-on '[bold]{label}[/bold]' saved.[/green]")
            pause()

        elif action == "remove":
            to_remove = questionary.select(
                "Remove which add-on?",
                choices=[
                    questionary.Choice(info["label"], value=k)
                    for k, info in custom.items()
                ]
                + [questionary.Choice("← Back", value=BACK)],
                style=Q_STYLE,
            ).ask()
            if not to_remove or to_remove == BACK:
                continue
            removed_label = custom.pop(to_remove)["label"]
            config["custom_addons"] = custom
            save_config(config)
            console.print(f"[green]Removed '[bold]{removed_label}[/bold]'.[/green]")
            pause()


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
            style=Q_STYLE,
        ).ask()

        if not action or action == BACK:
            break

        if action == "editor":
            editor = pick_editor_interactive()
            if editor:
                config["editor"] = editor
                save_config(config)
                console.print(f"[green]Editor set to '[bold]{editor}[/bold]'.[/green]")
                pause()

        elif action == "addons":
            _manage_custom_addons(config)


def _install_starters_verbose() -> None:
    """Install bundled starters and show what arrived."""
    for name in install_starters():
        desc = load_manifest(TEMPLATES_DIR / name)["description"]
        console.print(f"  [green]✓[/green] [bold]{name}[/bold] — {desc}")


def run_onboarding():
    """First-run flow when no templates exist yet."""
    console.print(
        Panel(
            "Welcome! [bold]cast[/bold] stamps out new projects from [bold]templates[/bold] — "
            f"ordinary folders saved in [dim]{TEMPLATES_DIR}[/dim].\n"
            "You don't have any templates yet.",
            title="[bold]First run[/bold]",
            box=box.ROUNDED,
            style="blue",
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
        style=Q_STYLE,
    ).ask()

    if action == "starters":
        _install_starters_verbose()
        pause()
    elif action == "manage":
        run_template_management()


Created = tuple[str, Path, list[str]]


def run_create_project() -> tuple[str, Created | None]:
    """One create-project pass.

    Returns ('again' | 'menu' | 'exit', created project info or None).
    """
    templates = get_templates()
    if not templates:
        console.print("[yellow]No templates available.[/yellow]")
        if questionary.confirm(
            "Install the bundled starter templates?", default=True, style=Q_STYLE
        ).ask():
            _install_starters_verbose()
            return "again", None
        return "menu", None

    template_choices = []
    for t in templates:
        desc = load_manifest(TEMPLATES_DIR / t)["description"]
        template_choices.append(
            questionary.Choice(f"{t} — {desc}" if desc else t, value=t)
        )

    template_choice = questionary.select(
        "Select a template:",
        choices=template_choices + [questionary.Choice("← Back", value=BACK)],
        style=Q_STYLE,
    ).ask()
    if not template_choice or template_choice == BACK:
        return "menu", None

    name = questionary.text("Project name: (Ctrl+C to go back)", style=Q_STYLE).ask()
    if not name:
        return "menu", None

    manifest = load_manifest(TEMPLATES_DIR / template_choice)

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
    # only offer add-ons that fit the template's stack (a python API
    # template shouldn't list npm tools)
    ecosystems = scan(TEMPLATES_DIR / template_choice, include_subdirs=True).ecosystems
    builtins = {
        k: v
        for k, v in builtins.items()
        if not v.get("ecosystem") or v["ecosystem"] in ecosystems
    }
    if present:
        console.print(
            f"\n[dim]Already in this template: {', '.join(sorted(present))}[/dim]"
        )
    recommended = set(manifest["recommended_addons"])

    all_addon_choices = (
        [
            questionary.Choice(
                f"{info['label']}  (recommended)"
                if key in recommended
                else info["label"],
                value=info["cmd"],
                checked=key in recommended,
            )
            for key, info in builtins.items()
        ]
        + [
            questionary.Choice(f"{info['label']}  (from template)", value=info["cmd"])
            for info in manifest["custom_addons"].values()
        ]
        + [
            questionary.Choice(info["label"], value=info["cmd"])
            for info in custom.values()
        ]
    )

    selected_cmds: list[str] = []
    if all_addon_choices:
        console.print(
            "\n[bold]Select add-ons[/bold]  "
            "[dim]SPACE[/dim] [bold white]=toggle[/bold white]   "
            "[dim]ENTER[/dim] [bold white]=confirm[/bold white]\n"
        )
        selected_cmds = (
            questionary.checkbox(
                "Add-ons:",
                choices=all_addon_choices,
                style=Q_STYLE,
            ).ask()
            or []
        )
        console.print()

    if scaffold_project(name, template_choice, manifest) is None:
        return "menu", None
    created: Created = (name, Path.cwd() / name, manifest["docs"])
    run_addons(Path.cwd() / name, selected_cmds)
    console.print()
    open_in_editor(Path.cwd() / name)

    console.print()
    next_action = questionary.select(
        "What next?",
        choices=[
            questionary.Choice("  Create another project", value="again"),
            questionary.Choice("  Back to menu", value="menu"),
            questionary.Choice("  Exit", value="exit"),
        ],
        style=Q_STYLE,
    ).ask()
    return next_action or "menu", created


def run_interactive():
    """Main menu."""
    offered_onboarding = False
    last_created: Created | None = None
    while True:
        draw_header()
        if last_created:
            # keep the docs links around — the screen clear would otherwise eat them
            created_name, created_path, docs = last_created
            console.print(
                f"[dim]Last project:[/dim] [bold]{created_name}[/bold]  [dim]{created_path}[/dim]"
            )
            if docs:
                console.print("[dim]docs:[/dim] " + "  ".join(docs))
            console.print()

        if not get_templates() and not offered_onboarding:
            offered_onboarding = True
            run_onboarding()

        action = questionary.select(
            "What would you like to do?",
            choices=[
                questionary.Choice("  Create project from template", value="init"),
                questionary.Choice("  Template management", value="manage"),
                questionary.Choice("  Preferences", value="prefs"),
                questionary.Choice("  Exit", value="exit"),
            ],
            style=Q_STYLE,
        ).ask()

        if action == "exit" or action is None:
            console.print("[dim]Bye![/dim]")
            break

        if action == "manage":
            run_template_management()
            continue

        if action == "prefs":
            run_preferences()
            continue

        if action == "init":
            while True:
                next_action, created = run_create_project()
                if created:
                    last_created = created
                if next_action != "again":
                    break
            if next_action == "exit":
                console.print("[dim]Bye![/dim]")
                break
