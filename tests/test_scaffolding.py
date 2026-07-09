import json
from pathlib import Path

from cast.scaffolding import (
    _is_node_cmd,
    detect_present_addons,
    run_addons,
    scaffold_project,
)


def test_renders_project_name_and_variables(make_template):
    make_template("demo", {"README.md": "# {{ project_name }} on {{ db }}"})
    target = scaffold_project("myapp", "demo", {"db": "postgres"})
    assert target == Path.cwd() / "myapp"
    assert (target / "README.md").read_text() == "# myapp on postgres"


def test_config_extensions_are_copied_verbatim(make_template):
    make_template("demo", {"config.json": '{"name": "{{ project_name }}"}'})
    target = scaffold_project("myapp", "demo")
    assert (target / "config.json").read_text() == '{"name": "{{ project_name }}"}'


def test_manifest_is_not_copied_into_project(make_template):
    make_template("demo", {"a.txt": "hi"}, manifest={"description": "x"})
    target = scaffold_project("myapp", "demo")
    assert not (target / "cast.json").exists()
    assert (target / "a.txt").exists()


def test_hidden_and_node_modules_are_excluded(make_template):
    make_template(
        "demo",
        {
            "a.txt": "hi",
            ".env": "SECRET=1",
            "node_modules/pkg/index.js": "x",
            "sub/.hidden/f.txt": "x",
        },
    )
    target = scaffold_project("myapp", "demo")
    assert (target / "a.txt").exists()
    assert not (target / ".env").exists()
    assert not (target / "node_modules").exists()
    assert not (target / "sub" / ".hidden").exists()


def test_missing_template_returns_none(templates_dir):
    assert scaffold_project("myapp", "nope") is None
    assert not (Path.cwd() / "myapp").exists()


def test_git_init_runs(make_template):
    make_template("demo", {"a.txt": "hi"})
    target = scaffold_project("myapp", "demo")
    assert (target / ".git").is_dir()


def _fake_install_commands(project_dir, include_python=True):
    return [["touch", "detected.txt"]]


def test_post_init_override_replaces_detection(make_template, monkeypatch):
    monkeypatch.setattr("cast.scaffolding.install_commands", _fake_install_commands)
    make_template(
        "demo",
        {"a.txt": "x"},
        manifest={"post_init": ["echo ran > marker.txt"]},
    )
    target = scaffold_project("myapp", "demo")
    assert (target / "marker.txt").read_text().strip() == "ran"
    assert not (target / "detected.txt").exists()


def test_empty_post_init_skips_detection(make_template, monkeypatch):
    monkeypatch.setattr("cast.scaffolding.install_commands", _fake_install_commands)
    make_template("demo", {"a.txt": "x"}, manifest={"post_init": []})
    target = scaffold_project("myapp", "demo")
    assert not (target / "detected.txt").exists()


def test_install_detection_without_manifest(make_template, monkeypatch):
    monkeypatch.setattr("cast.scaffolding.install_commands", _fake_install_commands)
    make_template("demo", {"a.txt": "x"})
    target = scaffold_project("myapp", "demo")
    assert (target / "detected.txt").exists()


def test_missing_tool_is_skipped_not_fatal(make_template, monkeypatch):
    monkeypatch.setattr(
        "cast.scaffolding.install_commands",
        lambda d, include_python=True: [["definitely-not-a-real-tool", "install"]],
    )
    make_template("demo", {"a.txt": "x"})
    target = scaffold_project("myapp", "demo")
    assert target is not None
    assert (target / "a.txt").exists()


def test_unrenderable_file_falls_back_to_raw_copy(make_template):
    make_template("demo", {"weird.txt": "{{ unclosed"})
    target = scaffold_project("myapp", "demo")
    assert (target / "weird.txt").read_text() == "{{ unclosed"


def test_binary_files_copied_silently(make_template, capsys):
    png = b"\x89PNG\r\n\x1a\n" + bytes(range(256))
    tdir = make_template("demo", {"a.txt": "hi"})
    (tdir / "logo.png").write_bytes(png)
    target = scaffold_project("myapp", "demo")
    assert (target / "logo.png").read_bytes() == png
    assert "raw copy" not in capsys.readouterr().out


def test_run_addons_skips_node_cmds_without_package_json(tmp_path):
    run_addons(tmp_path, ["npx sometool init", "echo ok > ran.txt"])
    assert not (tmp_path / "node_modules").exists()
    assert (tmp_path / "ran.txt").read_text().strip() == "ok"


def test_detect_present_addons_from_package_json(tmp_path):
    (tmp_path / "package.json").write_text(
        json.dumps(
            {
                "dependencies": {"tailwindcss": "^4.0.0"},
                "devDependencies": {"eslint": "^9.0.0"},
            }
        )
    )
    assert detect_present_addons(tmp_path) == {"tailwind", "eslint"}


def test_detect_present_addons_from_config_files(tmp_path):
    (tmp_path / "components.json").write_text("{}")
    assert detect_present_addons(tmp_path) == {"shadcn"}


def test_detect_present_addons_handles_bad_package_json(tmp_path):
    (tmp_path / "package.json").write_text("{not json")
    assert detect_present_addons(tmp_path) == set()


def test_detect_present_addons_sees_subdirs(tmp_path):
    frontend = tmp_path / "frontend"
    frontend.mkdir()
    (frontend / "package.json").write_text(
        '{"devDependencies": {"tailwindcss": "^4.0.0"}}'
    )
    (frontend / "components.json").write_text("{}")
    assert detect_present_addons(tmp_path) == {"tailwind", "shadcn"}


def test_detect_present_addons_works_across_ecosystems(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "cast.scaffolding.BUILTIN_ADDONS",
        {"celery": {"label": "Celery", "cmd": "true", "detect": ["celery"]}},
    )
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "x"\ndependencies = ["celery>=5.0"]\n'
    )
    assert detect_present_addons(tmp_path) == {"celery"}


def test_is_node_cmd_classification():
    assert _is_node_cmd("npx shadcn@latest init")
    assert _is_node_cmd("npm init @eslint/config@latest")
    assert _is_node_cmd("bunx sometool")
    assert not _is_node_cmd("pip install -r requirements.txt")
    assert not _is_node_cmd("cargo build")
