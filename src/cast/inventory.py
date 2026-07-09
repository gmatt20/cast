"""Project inventory: what a directory declares about itself.

Packages are unbounded but manifest formats aren't — each parser below
reads one ecosystem's manifest and returns the dependency names it
declares. A single scan feeds add-on presence detection, post-init
install commands, and the `stack` block in `cast info --json`.
Supporting a new ecosystem means adding one parser here; nothing else
changes.
"""

import json
import re
import shutil
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib  # type: ignore[no-redef]

# Matches the package name at the start of a PEP 508 spec like "flask>=3.0"
_PEP508_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
_GEM_LINE = re.compile(r"""^\s*gem\s+['"]([^'"]+)['"]""", re.MULTILINE)


def _parse_package_json(path: Path) -> set[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    deps: set[str] = set()
    for section in ("dependencies", "devDependencies"):
        if isinstance(data.get(section), dict):
            deps.update(data[section])
    return deps


def _parse_pyproject(path: Path) -> set[str]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    specs = list(data.get("project", {}).get("dependencies", []))
    for group in data.get("project", {}).get("optional-dependencies", {}).values():
        specs.extend(group)
    deps: set[str] = set()
    for spec in specs:
        match = _PEP508_NAME.match(spec)
        if match:
            deps.add(match.group(1).lower())
    poetry_deps = data.get("tool", {}).get("poetry", {}).get("dependencies", {})
    deps.update(k.lower() for k in poetry_deps if k.lower() != "python")
    return deps


def _parse_requirements(path: Path) -> set[str]:
    deps: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith(("#", "-")):
            continue
        match = _PEP508_NAME.match(line)
        if match:
            deps.add(match.group(1).lower())
    return deps


def _parse_toml_tables(path: Path, tables: tuple[str, ...]) -> set[str]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    deps: set[str] = set()
    for table in tables:
        section = data.get(table)
        if isinstance(section, dict):
            deps.update(section)
    return deps


def _parse_cargo(path: Path) -> set[str]:
    return _parse_toml_tables(
        path, ("dependencies", "dev-dependencies", "build-dependencies")
    )


def _parse_pipfile(path: Path) -> set[str]:
    return {d.lower() for d in _parse_toml_tables(path, ("packages", "dev-packages"))}


def _parse_go_mod(path: Path) -> set[str]:
    deps: set[str] = set()
    in_block = False
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("require ("):
            in_block = True
        elif in_block:
            if line == ")":
                in_block = False
            elif line and not line.startswith("//"):
                deps.add(line.split()[0])
        elif line.startswith("require "):
            parts = line.split()
            if len(parts) >= 2:
                deps.add(parts[1])
    return deps


def _parse_gemfile(path: Path) -> set[str]:
    return set(_GEM_LINE.findall(path.read_text(encoding="utf-8")))


def _parse_composer(path: Path) -> set[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    deps: set[str] = set()
    for section in ("require", "require-dev"):
        if isinstance(data.get(section), dict):
            deps.update(data[section])
    deps.discard("php")
    return deps


def _parse_pubspec(path: Path) -> set[str]:
    deps: set[str] = set()
    in_deps = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if re.match(r"^(dev_)?dependencies\s*:", line):
            in_deps = True
            continue
        if in_deps:
            if line and not line[0].isspace():
                in_deps = False
                continue
            match = re.match(r"^\s{2}([A-Za-z0-9_]+)\s*:", line)
            if match:
                deps.add(match.group(1))
    return deps


# manifest filename -> (ecosystem, parser)
MANIFESTS: list[tuple[str, str, Callable[[Path], set[str]]]] = [
    ("package.json", "node", _parse_package_json),
    ("pyproject.toml", "python", _parse_pyproject),
    ("requirements.txt", "python", _parse_requirements),
    ("Pipfile", "python", _parse_pipfile),
    ("Cargo.toml", "rust", _parse_cargo),
    ("go.mod", "go", _parse_go_mod),
    ("Gemfile", "ruby", _parse_gemfile),
    ("composer.json", "php", _parse_composer),
    ("pubspec.yaml", "dart", _parse_pubspec),
]

_PYTHON_MANIFESTS = ("pyproject.toml", "requirements.txt", "Pipfile")

# The first lockfile found names the package manager the project was
# built with; without one, the ecosystem default applies.
_NODE_LOCKFILES = [
    ("pnpm-lock.yaml", "pnpm"),
    ("yarn.lock", "yarn"),
    ("bun.lockb", "bun"),
    ("bun.lock", "bun"),
]
_PYTHON_LOCKFILES = [
    ("uv.lock", "uv"),
    ("poetry.lock", "poetry"),
    ("Pipfile.lock", "pipenv"),
    ("Pipfile", "pipenv"),
]

_FIXED_MANAGERS = {
    "rust": "cargo",
    "go": "go",
    "ruby": "bundler",
    "php": "composer",
    "dart": "pub",
}


@dataclass
class Inventory:
    ecosystems: set[str]
    deps: set[str]
    package_managers: dict[str, str]


_SKIP_DIRS = {"node_modules", ".venv", ".git", "__pycache__", "dist", "build"}


def project_dirs(root: Path) -> list[Path]:
    """The root plus its immediate subdirectories — every place a fullstack
    template might keep a manifest (frontend/, backend/, ...). Installs,
    detection, and `cast info` all walk this same list."""
    subdirs = [
        d
        for d in root.iterdir()
        if d.is_dir() and d.name not in _SKIP_DIRS and not d.name.startswith(".")
    ]
    return [root] + sorted(subdirs)


def _declared_manager(
    project_dir: Path, lockfiles: list[tuple[str, str]], default: str
) -> str:
    for lockfile, manager in lockfiles:
        if (project_dir / lockfile).exists():
            return manager
    return default


def _scan_one(project_dir: Path) -> Inventory:
    ecosystems: set[str] = set()
    deps: set[str] = set()
    for filename, ecosystem, parser in MANIFESTS:
        path = project_dir / filename
        if not path.is_file():
            continue
        ecosystems.add(ecosystem)
        try:
            deps.update(parser(path))
        except Exception:
            pass  # a malformed manifest should never break detection

    managers: dict[str, str] = {}
    if "node" in ecosystems:
        managers["node"] = _declared_manager(project_dir, _NODE_LOCKFILES, "npm")
    if "python" in ecosystems:
        managers["python"] = _declared_manager(project_dir, _PYTHON_LOCKFILES, "pip")
    for ecosystem, manager in _FIXED_MANAGERS.items():
        if ecosystem in ecosystems:
            managers[ecosystem] = manager
    return Inventory(ecosystems=ecosystems, deps=deps, package_managers=managers)


def scan(project_dir: Path, include_subdirs: bool = False) -> Inventory:
    """Read every recognized manifest in a directory. Never raises.

    With include_subdirs, aggregates over the same root-plus-subdirs walk
    installs use, so a fullstack template (frontend/ + backend/) reports
    its whole stack. The root's package manager wins on conflicts.
    """
    if not include_subdirs:
        return _scan_one(project_dir)

    ecosystems: set[str] = set()
    deps: set[str] = set()
    managers: dict[str, str] = {}
    for directory in project_dirs(project_dir):
        inv = _scan_one(directory)
        ecosystems |= inv.ecosystems
        deps |= inv.deps
        for ecosystem, manager in inv.package_managers.items():
            managers.setdefault(ecosystem, manager)
    return Inventory(ecosystems=ecosystems, deps=deps, package_managers=managers)


def project_description(project_dir: Path) -> str:
    """A template can describe itself — read the description straight from
    its own project metadata when no manifest provides one."""
    sources: list[tuple[str, Callable[[Path], object]]] = [
        (
            "package.json",
            lambda p: json.loads(p.read_text(encoding="utf-8")).get("description"),
        ),
        (
            "pyproject.toml",
            lambda p: tomllib.loads(p.read_text(encoding="utf-8"))
            .get("project", {})
            .get("description"),
        ),
        (
            "Cargo.toml",
            lambda p: tomllib.loads(p.read_text(encoding="utf-8"))
            .get("package", {})
            .get("description"),
        ),
        (
            "composer.json",
            lambda p: json.loads(p.read_text(encoding="utf-8")).get("description"),
        ),
    ]
    for filename, read in sources:
        path = project_dir / filename
        if not path.is_file():
            continue
        try:
            description = read(path)
        except Exception:
            continue
        if isinstance(description, str) and description.strip():
            return description.strip()
    return ""


def has_python_manifest(project_dir: Path) -> bool:
    return any((project_dir / f).is_file() for f in _PYTHON_MANIFESTS)


def _runnable(preferred: str, default: str) -> str:
    """The declared manager if it's installed, else the ecosystem default."""
    if preferred != default and shutil.which(preferred) is None:
        return default
    return preferred


def _project_python() -> str:
    """The user's own python3 from PATH. cast's interpreter is the last
    resort only — under pipx that's a private venv the user never chose."""
    return shutil.which("python3") or shutil.which("python") or sys.executable


def install_commands(project_dir: Path, include_python: bool = True) -> list[list[str]]:
    """Ready-to-run install commands for one directory, lockfile-aware."""
    inv = scan(project_dir)
    cmds: list[list[str]] = []

    if "node" in inv.ecosystems:
        manager = _runnable(inv.package_managers["node"], "npm")
        cmds.append([manager, "install"])

    if "python" in inv.ecosystems and include_python:
        manager = _runnable(inv.package_managers["python"], "pip")
        if manager == "uv":
            cmds.append(["uv", "sync"])
        elif manager == "poetry":
            cmds.append(["poetry", "install"])
        elif manager == "pipenv":
            cmds.append(["pipenv", "install"])
        else:
            has_requirements = (project_dir / "requirements.txt").is_file()
            has_pyproject = (project_dir / "pyproject.toml").is_file()
            if has_requirements or has_pyproject:
                cmds.append([_project_python(), "-m", "venv", ".venv"])
                bin_dir = "Scripts" if sys.platform == "win32" else "bin"
                pip = str(project_dir / ".venv" / bin_dir / "pip")
                if has_requirements:
                    cmds.append([pip, "install", "-r", "requirements.txt"])
                else:
                    cmds.append([pip, "install", "-e", "."])

    if "go" in inv.ecosystems:
        cmds.append(["go", "mod", "tidy"])
    if "rust" in inv.ecosystems:
        cmds.append(["cargo", "build"])
    if "ruby" in inv.ecosystems:
        cmds.append(["bundle", "install"])
    if "php" in inv.ecosystems:
        cmds.append(["composer", "install"])
    if "dart" in inv.ecosystems:
        tool = "flutter" if "flutter" in inv.deps else "dart"
        cmds.append([tool, "pub", "get"])
    return cmds
