from cast.constants import STARTERS_DIR
from cast.manifest import load_manifest
from cast.scaffolding import scaffold_project
from cast.templates import get_starters, install_starters


def test_bundled_starters_exist():
    assert get_starters() == ["starter", "web"]
    for name in get_starters():
        assert (STARTERS_DIR / name / "cast.json").exists()


def test_install_starters_copies_into_templates_dir(templates_dir):
    installed = install_starters()
    assert installed == ["starter", "web"]
    assert (templates_dir / "starter" / "cast.json").exists()
    assert (templates_dir / "web" / "package.json").exists()


def test_install_starters_never_overwrites_existing(templates_dir):
    existing = templates_dir / "starter"
    existing.mkdir()
    (existing / "mine.txt").write_text("do not touch")

    installed = install_starters()
    assert installed == ["web"]
    assert (existing / "mine.txt").read_text() == "do not touch"
    assert not (existing / "cast.json").exists()

    # a second run is a no-op
    assert install_starters() == []


def test_starter_template_scaffolds_without_installs(templates_dir):
    install_starters()
    manifest = load_manifest(templates_dir / "starter")
    assert manifest["post_init"] == []
    assert manifest["supported_addons"] == []

    target = scaffold_project(
        "demo", "starter", {"author": "Ada", "tagline": "Hello"}, manifest
    )
    readme = (target / "README.md").read_text()
    assert "# demo" in readme
    assert "Ada" in readme
    assert not (target / "cast.json").exists()
    # verbatim css keeps its braces, rendered html gets the project name
    assert "{" in (target / "styles.css").read_text()
    assert "<title>demo</title>" in (target / "index.html").read_text()


def test_web_starter_manifest_uses_auto_detection():
    manifest = load_manifest(STARTERS_DIR / "web")
    assert manifest["post_init"] is None  # npm install comes from sentinel detection
    assert manifest["recommended_addons"] == ["tailwind"]
    assert manifest["supported_addons"] is None
