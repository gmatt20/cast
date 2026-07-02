import json
import sys
from pathlib import Path

import questionary
from rich.console import Console

from .constants import MANIFEST_FILE

console = Console()


def load_manifest(template_dir: Path) -> dict:
    """Load and normalize a template's ol.json.

    Always returns the full normalized shape; a missing or invalid manifest
    yields the same defaults as an empty one, so callers never branch on
    presence.
    """
    path = template_dir / MANIFEST_FILE
    raw = {}
    if path.exists():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("manifest root must be a JSON object")
        except Exception as e:
            console.print(
                f"[yellow]⚠ Ignoring invalid {MANIFEST_FILE} "
                f"in '{template_dir.name}':[/yellow] {e}"
            )
            raw = {}

    addons = raw.get("addons") if isinstance(raw.get("addons"), dict) else {}
    supported = addons.get("supported")
    post_init = raw.get("post_init")

    return {
        "description": str(raw.get("description") or ""),
        "variables": [
            v
            for v in (raw.get("variables") or [])
            if isinstance(v, dict) and v.get("name")
        ],
        "recommended_addons": list(addons.get("recommended") or []),
        # None means "no filter" — distinct from an explicit empty list
        "supported_addons": list(supported) if isinstance(supported, list) else None,
        # None means "use sentinel detection" — distinct from explicit []
        "post_init": list(post_init) if isinstance(post_init, list) else None,
        "docs": [str(u) for u in (raw.get("docs") or [])],
    }


def prompt_variables(manifest: dict) -> dict:
    """Prompt for each manifest variable and return the Jinja context additions.

    Without a TTY (scripts, CI) every variable resolves to its default.
    """
    variables = manifest["variables"]
    if not variables:
        return {}

    if not sys.stdin.isatty():
        return {v["name"]: str(v.get("default", "")) for v in variables}

    console.print()
    values: dict[str, str] = {}
    for var in variables:
        default = str(var.get("default", ""))
        answer = questionary.text(
            f"{var.get('prompt') or var['name']}:", default=default
        ).ask()
        values[var["name"]] = answer if answer is not None else default
    return values
