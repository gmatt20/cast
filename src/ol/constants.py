import shutil
from pathlib import Path

TEMPLATES_DIR = Path.home() / ".project_templates"
CONFIG_FILE = TEMPLATES_DIR / "config.json"

# Starter templates bundled inside the package, offered on first run
STARTERS_DIR = Path(__file__).parent / "starters"

# Optional per-template manifest, read at scaffold time and never copied out
MANIFEST_FILE = "ol.json"

# Editors that run inside the terminal and must block until closed
TERMINAL_EDITORS = {"nvim", "vim", "vi", "nano", "emacs", "hx", "micro", "helix"}


IGNORE_PATTERNS = shutil.ignore_patterns(
    "node_modules", ".venv", ".git", "__pycache__", "*.pyc", ".DS_Store"
)

# Built-in add-ons — official CLI setup commands run inside the new project
BUILTIN_ADDONS: dict[str, dict[str, str]] = {
    "tailwind": {"label": "Tailwind CSS",  "cmd": "npx tailwindcss@latest init"},
    "supabase": {"label": "Supabase",      "cmd": "npx supabase init"},
    "shadcn":   {"label": "shadcn/ui",     "cmd": "npx shadcn@latest init"},
    "prisma":   {"label": "Prisma ORM",    "cmd": "npx prisma init"},
    "drizzle":  {"label": "Drizzle ORM",   "cmd": "npx drizzle-kit generate"},
    "eslint":   {"label": "ESLint",        "cmd": "npm init @eslint/config@latest"},
    "husky":    {"label": "Husky",         "cmd": "npx husky init"},
    "biome":    {"label": "Biome",         "cmd": "npx @biomejs/biome init"},
}

# Maps a sentinel file to the install command to run in the project root
POST_INIT_HOOKS = [
    ("package.json", ["npm", "install"]),
    ("requirements.txt", ["pip", "install", "-r", "requirements.txt"]),
    ("pyproject.toml", ["pip", "install", "-e", "."]),
    ("go.mod", ["go", "mod", "tidy"]),
    ("Cargo.toml", ["cargo", "build"]),
    ("Gemfile", ["bundle", "install"]),
]
