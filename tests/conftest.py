import json

import pytest


@pytest.fixture
def templates_dir(tmp_path, monkeypatch):
    """Redirect TEMPLATES_DIR to a temp dir and chdir into a scratch workspace."""
    tdir = tmp_path / "templates"
    tdir.mkdir()
    monkeypatch.setattr("cast.scaffolding.TEMPLATES_DIR", tdir)
    monkeypatch.setattr("cast.templates.TEMPLATES_DIR", tdir)
    monkeypatch.setattr("cast.commands.TEMPLATES_DIR", tdir)
    monkeypatch.setattr("cast.config.CONFIG_FILE", tdir / "config.json")

    workdir = tmp_path / "work"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    return tdir


@pytest.fixture
def make_template(templates_dir):
    """Create a template directory with the given files (manifest as dict)."""

    def _make(name: str, files: dict[str, str], manifest: dict | None = None):
        tdir = templates_dir / name
        tdir.mkdir()
        for relpath, content in files.items():
            path = tdir / relpath
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        if manifest is not None:
            (tdir / "cast.json").write_text(json.dumps(manifest), encoding="utf-8")
        return tdir

    return _make
