import shutil
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

try:
    VERSION = version("cast-by-matt")
except PackageNotFoundError:  # running from a checkout without an install
    VERSION = "dev"

TEMPLATES_DIR = Path.home() / ".project_templates"
CONFIG_FILE = TEMPLATES_DIR / "config.json"

# Starter templates bundled inside the package, offered on first run
STARTERS_DIR = Path(__file__).parent / "starters"

# Optional per-template manifest, read at scaffold time and never copied out
MANIFEST_FILE = "cast.json"

# Editors that run inside the terminal and must block until closed
TERMINAL_EDITORS = {"nvim", "vim", "vi", "nano", "emacs", "hx", "micro", "helix"}


IGNORE_PATTERNS = shutil.ignore_patterns(
    "node_modules", ".venv", ".git", "__pycache__", "*.pyc", ".DS_Store"
)

# Built-in add-ons — official CLI setup commands run inside the new project.
# "detect" = npm deps and "detect_files" = config files that mean the add-on
# is already part of a template, so offering to install it would be redundant.
BUILTIN_ADDONS: dict[str, dict] = {
    "tailwind": {
        "label": "Tailwind CSS",
        "ecosystem": "node",
        "cmd": "npm install tailwindcss @tailwindcss/cli",
        "detect": ["tailwindcss"],
        "detect_files": [
            "tailwind.config.js",
            "tailwind.config.ts",
            "tailwind.config.mjs",
        ],
    },
    "supabase": {
        "label": "Supabase",
        "ecosystem": "node",
        "cmd": "npm install @supabase/supabase-js @supabase/ssr && npx supabase init",
        "detect": ["supabase", "@supabase/supabase-js"],
        "detect_files": ["supabase/config.toml"],
    },
    "shadcn": {
        "label": "shadcn/ui",
        "ecosystem": "node",
        "cmd": "npx shadcn@latest init",
        "detect": [],
        "detect_files": ["components.json"],
    },
    "prisma": {
        "label": "Prisma ORM",
        "ecosystem": "node",
        "cmd": "npx prisma init",
        "detect": ["prisma", "@prisma/client"],
        "detect_files": ["prisma/schema.prisma"],
    },
    "drizzle": {
        "label": "Drizzle ORM",
        "ecosystem": "node",
        "cmd": "npx drizzle-kit generate",
        "detect": ["drizzle-orm", "drizzle-kit"],
        "detect_files": ["drizzle.config.ts"],
    },
    "eslint": {
        "label": "ESLint",
        "ecosystem": "node",
        "cmd": "npm init @eslint/config@latest",
        "detect": ["eslint"],
        "detect_files": ["eslint.config.js", "eslint.config.mjs", ".eslintrc.json"],
    },
    "husky": {
        "label": "Husky",
        "ecosystem": "node",
        "cmd": "npx husky init",
        "detect": ["husky"],
        "detect_files": [".husky"],
    },
    "biome": {
        "label": "Biome",
        "ecosystem": "node",
        "cmd": "npx @biomejs/biome init",
        "detect": ["@biomejs/biome"],
        "detect_files": ["biome.json"],
    },
}
