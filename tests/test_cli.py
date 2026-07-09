import json
from pathlib import Path

from typer.testing import CliRunner

from cast.commands import app

runner = CliRunner()


def test_init_var_overrides_render(make_template):
    make_template(
        "demo",
        {"README.md": "# {{ project_name }} on {{ db }}"},
        manifest={"variables": [{"name": "db", "default": "app"}]},
    )
    result = runner.invoke(app, ["init", "myapp", "demo", "--var", "db=postgres"])
    assert result.exit_code == 0
    assert (Path.cwd() / "myapp" / "README.md").read_text() == "# myapp on postgres"


def test_init_unset_vars_fall_back_to_defaults(make_template):
    make_template(
        "demo",
        {"a.txt": "{{ db }}/{{ port }}"},
        manifest={
            "variables": [
                {"name": "db", "default": "app"},
                {"name": "port", "default": "3000"},
            ]
        },
    )
    result = runner.invoke(app, ["init", "myapp", "demo", "--var", "db=pg"])
    assert result.exit_code == 0
    assert (Path.cwd() / "myapp" / "a.txt").read_text() == "pg/3000"


def test_init_malformed_var_fails_cleanly(make_template):
    make_template("demo", {"a.txt": "x"})
    result = runner.invoke(app, ["init", "myapp", "demo", "--var", "nodelimiter"])
    assert result.exit_code == 1
    assert not (Path.cwd() / "myapp").exists()


def test_init_unknown_addon_fails_before_scaffolding(make_template):
    make_template("demo", {"a.txt": "x"})
    result = runner.invoke(app, ["init", "myapp", "demo", "--addons", "nope"])
    assert result.exit_code == 1
    assert not (Path.cwd() / "myapp").exists()


def test_init_runs_selected_addons(make_template, monkeypatch):
    monkeypatch.setattr(
        "cast.commands.BUILTIN_ADDONS",
        {"marker": {"label": "Marker", "cmd": "echo ran > addon.txt"}},
    )
    make_template("demo", {"a.txt": "x"})
    result = runner.invoke(app, ["init", "myapp", "demo", "--addons", "marker"])
    assert result.exit_code == 0
    assert (Path.cwd() / "myapp" / "addon.txt").read_text().strip() == "ran"


def test_init_skips_addon_unsupported_by_template(make_template, monkeypatch):
    monkeypatch.setattr(
        "cast.commands.BUILTIN_ADDONS",
        {"marker": {"label": "Marker", "cmd": "echo ran > addon.txt"}},
    )
    make_template("demo", {"a.txt": "x"}, manifest={"addons": {"supported": []}})
    result = runner.invoke(app, ["init", "myapp", "demo", "--addons", "marker"])
    assert result.exit_code == 0
    assert not (Path.cwd() / "myapp" / "addon.txt").exists()


def test_init_skips_addon_already_in_template(make_template):
    make_template(
        "demo",
        {"package.json": '{"dependencies": {"tailwindcss": "^4.0.0"}}'},
        manifest={"post_init": []},
    )
    result = runner.invoke(app, ["init", "myapp", "demo", "--addons", "tailwind"])
    assert result.exit_code == 0
    assert "already in this template" in result.output


def test_info_json_reports_included_addons(make_template):
    make_template(
        "demo",
        {"package.json": '{"dependencies": {"tailwindcss": "^4.0.0"}}'},
        manifest={"post_init": []},
    )
    result = runner.invoke(app, ["info", "demo", "--json"])
    assert json.loads(result.output)["included_addons"] == ["tailwind"]


def test_info_json_reports_stack(make_template):
    make_template(
        "demo",
        {
            "package.json": '{"dependencies": {"next": "15.0.0"}}',
            "pnpm-lock.yaml": "",
        },
        manifest={"post_init": []},
    )
    result = runner.invoke(app, ["info", "demo", "--json"])
    stack = json.loads(result.output)["stack"]
    assert stack["ecosystems"] == ["node"]
    assert stack["package_managers"] == {"node": "pnpm"}
    assert stack["dependencies"] == ["next"]


def test_list_json(make_template):
    make_template("demo", {"a.txt": "x"}, manifest={"description": "A demo"})
    make_template("bare", {"a.txt": "x"})
    result = runner.invoke(app, ["list", "--json"])
    assert result.exit_code == 0
    assert json.loads(result.output) == [
        {"name": "bare", "description": ""},
        {"name": "demo", "description": "A demo"},
    ]


def test_info_json_exposes_manifest(make_template):
    make_template(
        "demo",
        {"a.txt": "x"},
        manifest={
            "description": "A demo",
            "variables": [{"name": "db", "prompt": "DB?", "default": "app"}],
            "addons": {"recommended": ["tailwind"]},
            "docs": ["https://example.com"],
        },
    )
    result = runner.invoke(app, ["info", "demo", "--json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["name"] == "demo"
    assert data["variables"] == [{"name": "db", "prompt": "DB?", "default": "app"}]
    assert data["supported_addons"] is None
    assert data["docs"] == ["https://example.com"]


def test_info_missing_template_exits_nonzero(templates_dir):
    result = runner.invoke(app, ["info", "nope", "--json"])
    assert result.exit_code == 1
