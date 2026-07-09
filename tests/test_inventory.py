import json
import sys

from cast.inventory import install_commands, project_description, scan


def test_scan_package_json(tmp_path):
    (tmp_path / "package.json").write_text(
        json.dumps(
            {
                "dependencies": {"next": "15.0.0"},
                "devDependencies": {"eslint": "^9.0.0"},
            }
        )
    )
    inv = scan(tmp_path)
    assert inv.ecosystems == {"node"}
    assert inv.deps == {"next", "eslint"}
    assert inv.package_managers == {"node": "npm"}


def test_scan_pyproject_pep621_and_poetry(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        "[project]\n"
        'name = "x"\n'
        'dependencies = ["Flask>=3.0", "celery[redis]"]\n'
        "[project.optional-dependencies]\n"
        'dev = ["pytest>=8"]\n'
        "[tool.poetry.dependencies]\n"
        'python = "^3.11"\n'
        'django = "^5.0"\n'
    )
    inv = scan(tmp_path)
    assert inv.ecosystems == {"python"}
    assert inv.deps == {"flask", "celery", "pytest", "django"}


def test_scan_requirements_txt(tmp_path):
    (tmp_path / "requirements.txt").write_text(
        "# comment\nfastapi==0.110\nuvicorn[standard]>=0.29\n-r other.txt\n"
    )
    assert scan(tmp_path).deps == {"fastapi", "uvicorn"}


def test_scan_cargo_toml(tmp_path):
    (tmp_path / "Cargo.toml").write_text(
        '[package]\nname = "x"\n[dependencies]\ntokio = "1"\nserde = "1"\n'
    )
    inv = scan(tmp_path)
    assert inv.ecosystems == {"rust"}
    assert inv.deps == {"tokio", "serde"}
    assert inv.package_managers == {"rust": "cargo"}


def test_scan_go_mod(tmp_path):
    (tmp_path / "go.mod").write_text(
        "module example.com/app\n\ngo 1.22\n\n"
        "require (\n\tgithub.com/gin-gonic/gin v1.10.0\n)\n"
        "require golang.org/x/sync v0.7.0\n"
    )
    assert scan(tmp_path).deps == {
        "github.com/gin-gonic/gin",
        "golang.org/x/sync",
    }


def test_scan_gemfile(tmp_path):
    (tmp_path / "Gemfile").write_text('source "https://rubygems.org"\ngem "rails"\n')
    assert scan(tmp_path).deps == {"rails"}


def test_scan_pubspec(tmp_path):
    (tmp_path / "pubspec.yaml").write_text(
        "name: app\ndependencies:\n  flutter:\n    sdk: flutter\n  http: ^1.2.0\n"
    )
    inv = scan(tmp_path)
    assert inv.deps == {"flutter", "http"}


def test_scan_merges_multiple_ecosystems(tmp_path):
    (tmp_path / "package.json").write_text('{"dependencies": {"vite": "^6"}}')
    (tmp_path / "requirements.txt").write_text("flask\n")
    inv = scan(tmp_path)
    assert inv.ecosystems == {"node", "python"}
    assert inv.deps == {"vite", "flask"}


def test_scan_never_raises_on_garbage(tmp_path):
    (tmp_path / "package.json").write_text("{not json")
    (tmp_path / "pyproject.toml").write_text("not = toml =")
    inv = scan(tmp_path)
    assert inv.ecosystems == {"node", "python"}
    assert inv.deps == set()


def test_lockfile_names_the_package_manager(tmp_path):
    (tmp_path / "package.json").write_text("{}")
    (tmp_path / "pnpm-lock.yaml").write_text("")
    assert scan(tmp_path).package_managers == {"node": "pnpm"}


def test_install_uses_declared_manager_when_available(tmp_path, monkeypatch):
    monkeypatch.setattr("cast.inventory.shutil.which", lambda name: f"/bin/{name}")
    (tmp_path / "package.json").write_text("{}")
    (tmp_path / "bun.lockb").write_bytes(b"")
    assert install_commands(tmp_path) == [["bun", "install"]]


def test_install_falls_back_when_manager_missing(tmp_path, monkeypatch):
    monkeypatch.setattr("cast.inventory.shutil.which", lambda name: None)
    (tmp_path / "package.json").write_text("{}")
    (tmp_path / "pnpm-lock.yaml").write_text("")
    assert install_commands(tmp_path) == [["npm", "install"]]


def test_install_python_uses_uv_when_locked(tmp_path, monkeypatch):
    monkeypatch.setattr("cast.inventory.shutil.which", lambda name: f"/bin/{name}")
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\n')
    (tmp_path / "uv.lock").write_text("")
    assert install_commands(tmp_path) == [["uv", "sync"]]


def test_install_plain_python_gets_a_venv(tmp_path):
    (tmp_path / "requirements.txt").write_text("flask\n")
    cmds = install_commands(tmp_path)
    assert cmds[0][1:] == ["-m", "venv", ".venv"]
    assert cmds[1][1:] == ["install", "-r", "requirements.txt"]
    assert ".venv" in cmds[1][0]


def test_venv_uses_path_python_not_casts_own(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "cast.inventory.shutil.which",
        lambda name: "/usr/local/bin/python3" if name == "python3" else None,
    )
    (tmp_path / "requirements.txt").write_text("flask\n")
    cmds = install_commands(tmp_path)
    assert cmds[0] == ["/usr/local/bin/python3", "-m", "venv", ".venv"]


def test_venv_falls_back_to_own_interpreter(tmp_path, monkeypatch):
    monkeypatch.setattr("cast.inventory.shutil.which", lambda name: None)
    (tmp_path / "requirements.txt").write_text("flask\n")
    assert install_commands(tmp_path)[0] == [sys.executable, "-m", "venv", ".venv"]


def test_install_python_skipped_when_excluded(tmp_path):
    (tmp_path / "requirements.txt").write_text("flask\n")
    assert install_commands(tmp_path, include_python=False) == []


def test_project_description_reads_metadata(tmp_path):
    assert project_description(tmp_path) == ""
    (tmp_path / "pyproject.toml").write_text('[project]\ndescription = "Py app"\n')
    assert project_description(tmp_path) == "Py app"
    (tmp_path / "package.json").write_text('{"description": "Node app"}')
    assert project_description(tmp_path) == "Node app"  # package.json wins
    (tmp_path / "package.json").write_text("{broken")
    assert project_description(tmp_path) == "Py app"  # garbage falls through


def _make_fullstack(tmp_path):
    frontend = tmp_path / "frontend"
    backend = tmp_path / "backend"
    frontend.mkdir()
    backend.mkdir()
    (frontend / "package.json").write_text(
        '{"dependencies": {"next": "15.0.0"}, "devDependencies": {"tailwindcss": "^4"}}'
    )
    (frontend / "pnpm-lock.yaml").write_text("")
    (backend / "go.mod").write_text(
        "module example.com/api\n\nrequire github.com/gin-gonic/gin v1.10.0\n"
    )
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "package.json").write_text(
        '{"dependencies": {"left-pad": "1.0.0"}}'
    )


def test_scan_with_subdirs_sees_the_whole_stack(tmp_path):
    _make_fullstack(tmp_path)
    inv = scan(tmp_path, include_subdirs=True)
    assert inv.ecosystems == {"node", "go"}
    assert inv.deps == {"next", "tailwindcss", "github.com/gin-gonic/gin"}
    assert inv.package_managers == {"node": "pnpm", "go": "go"}
    assert scan(tmp_path).ecosystems == set()  # shallow scan unchanged


def test_scan_with_subdirs_ignores_vendored_dirs(tmp_path):
    _make_fullstack(tmp_path)
    assert "left-pad" not in scan(tmp_path, include_subdirs=True).deps
