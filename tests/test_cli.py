import json
from pathlib import Path

from typer.testing import CliRunner

from cast.commands import app

runner = CliRunner()


def test_init_copies_template(make_template):
    make_template("demo", {"README.md": "# hello", "src/app.py": "print('hi')"})
    result = runner.invoke(app, ["init", "myapp", "demo"])
    assert result.exit_code == 0
    assert (Path.cwd() / "myapp" / "README.md").read_text() == "# hello"
    assert (Path.cwd() / "myapp" / "src" / "app.py").read_text() == "print('hi')"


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


def test_init_runs_template_shipped_addon(make_template):
    make_template(
        "demo",
        {"a.txt": "x"},
        manifest={
            "post_init": [],
            "addons": {
                "custom": {"marker": {"label": "Marker", "cmd": "echo ran > addon.txt"}}
            },
        },
    )
    result = runner.invoke(app, ["init", "myapp", "demo", "--addons", "marker"])
    assert result.exit_code == 0
    assert (Path.cwd() / "myapp" / "addon.txt").read_text().strip() == "ran"


def test_init_skips_addon_when_stack_does_not_fit(make_template):
    # tailwind is a node add-on; this template has no node project anywhere
    make_template("demo", {"main.py": "print('hi')"}, manifest={"post_init": []})
    result = runner.invoke(app, ["init", "myapp", "demo", "--addons", "tailwind"])
    assert result.exit_code == 0
    assert "skipped" in result.output
    assert "node" in result.output


def test_list_json_infers_description_from_package_json(make_template):
    make_template("demo", {"package.json": '{"description": "From pkg"}'})
    result = runner.invoke(app, ["list", "--json"])
    assert json.loads(result.output) == [
        {"name": "demo", "description": "From pkg", "stack": ["node"]}
    ]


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
        {"name": "bare", "description": "", "stack": []},
        {"name": "demo", "description": "A demo", "stack": []},
    ]


def test_info_json_exposes_manifest(make_template):
    make_template(
        "demo",
        {"a.txt": "x"},
        manifest={
            "description": "A demo",
            "addons": {"recommended": ["tailwind"]},
            "docs": ["https://example.com"],
        },
    )
    result = runner.invoke(app, ["info", "demo", "--json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["name"] == "demo"
    assert data["recommended_addons"] == ["tailwind"]
    assert data["supported_addons"] is None
    assert data["docs"] == ["https://example.com"]


def test_info_missing_template_exits_nonzero(templates_dir):
    result = runner.invoke(app, ["info", "nope", "--json"])
    assert result.exit_code == 1
