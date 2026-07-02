import json

from .constants import CONFIG_FILE
from .templates import ensure_templates_dir


def load_config() -> dict:
    if CONFIG_FILE.exists():
        try:
            return json.loads(CONFIG_FILE.read_text())
        except Exception:
            return {}
    return {}


def save_config(config: dict):
    ensure_templates_dir()
    CONFIG_FILE.write_text(json.dumps(config, indent=2))
