import json
from pathlib import Path

from rich.console import Console

from .constants import MANIFEST_FILE
from .inventory import project_description

console = Console()


def load_manifest(template_dir: Path) -> dict:
    """Load and normalize a template's cast.json.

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
        # authored description wins; otherwise the template describes itself
        # via its own package.json / pyproject.toml / Cargo.toml metadata
        "description": str(raw.get("description") or "")
        or project_description(template_dir),
        "recommended_addons": list(addons.get("recommended") or []),
        # None means "no filter" — distinct from an explicit empty list
        "supported_addons": list(supported) if isinstance(supported, list) else None,
        # None means "use sentinel detection" — distinct from explicit []
        "post_init": list(post_init) if isinstance(post_init, list) else None,
        "docs": [str(u) for u in (raw.get("docs") or [])],
    }
