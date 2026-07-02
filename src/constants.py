import shutil
from pathlib import Path

TEMPLATES_DIR = Path.home() / ".project_templates"
CONFIG_FILE = TEMPLATES_DIR / "config.json"

# Editors that run inside the terminal and must block until closed
TERMINAL_EDITORS = {"nvim", "vim", "vi", "nano", "emacs", "hx", "micro", "helix"}


IGNORE_PATTERNS = shutil.ignore_patterns(
    "node_modules", ".venv", ".git", "__pycache__", "*.pyc", ".DS_Store"
)

# Maps a sentinel file to the install command to run in the project root
POST_INIT_HOOKS = [
    ("package.json", ["npm", "install"]),
    ("requirements.txt", ["pip", "install", "-r", "requirements.txt"]),
    ("pyproject.toml", ["pip", "install", "-e", "."]),
    ("go.mod", ["go", "mod", "tidy"]),
    ("Cargo.toml", ["cargo", "build"]),
    ("Gemfile", ["bundle", "install"]),
]
