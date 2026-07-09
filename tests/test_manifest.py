import json

from cast.manifest import load_manifest

EMPTY = {
    "description": "",
    "recommended_addons": [],
    "custom_addons": {},
    "supported_addons": None,
    "post_init": None,
    "docs": [],
}


def write_manifest(tmp_path, content: str):
    (tmp_path / "cast.json").write_text(content, encoding="utf-8")


def test_missing_manifest_returns_defaults(tmp_path):
    assert load_manifest(tmp_path) == EMPTY


def test_full_manifest_is_parsed(tmp_path):
    write_manifest(
        tmp_path,
        json.dumps(
            {
                "description": "A starter",
                "addons": {"recommended": ["tailwind"], "supported": ["tailwind", "prisma"]},
                "post_init": ["echo hi"],
                "docs": ["https://example.com"],
            }
        ),
    )
    manifest = load_manifest(tmp_path)
    assert manifest["description"] == "A starter"
    assert manifest["recommended_addons"] == ["tailwind"]
    assert manifest["supported_addons"] == ["tailwind", "prisma"]
    assert manifest["post_init"] == ["echo hi"]
    assert manifest["docs"] == ["https://example.com"]


def test_invalid_json_falls_back_to_defaults(tmp_path):
    write_manifest(tmp_path, "{not valid json")
    assert load_manifest(tmp_path) == EMPTY


def test_non_object_root_falls_back_to_defaults(tmp_path):
    write_manifest(tmp_path, '["a", "b"]')
    assert load_manifest(tmp_path) == EMPTY


def test_wrong_types_are_normalized(tmp_path):
    write_manifest(
        tmp_path,
        json.dumps(
            {
                "description": None,
                "addons": {"supported": "tailwind"},
                "post_init": "npm install",
            }
        ),
    )
    manifest = load_manifest(tmp_path)
    assert manifest["description"] == ""
    assert manifest["supported_addons"] is None
    assert manifest["post_init"] is None


def test_empty_post_init_list_is_preserved(tmp_path):
    write_manifest(tmp_path, json.dumps({"post_init": []}))
    assert load_manifest(tmp_path)["post_init"] == []


def test_template_custom_addons_are_normalized(tmp_path):
    write_manifest(
        tmp_path,
        json.dumps(
            {
                "addons": {
                    "custom": {
                        "seed-db": {"label": "Seed database", "cmd": "npm run seed"},
                        "bare": {"cmd": " npx thing init "},
                        "no-cmd": {"label": "Broken"},
                        "not-a-dict": "npm run x",
                    }
                }
            }
        ),
    )
    assert load_manifest(tmp_path)["custom_addons"] == {
        "seed-db": {"label": "Seed database", "cmd": "npm run seed"},
        "bare": {"label": "bare", "cmd": "npx thing init"},
    }


def test_description_falls_back_to_project_metadata(tmp_path):
    (tmp_path / "package.json").write_text('{"description": "From the repo"}')
    assert load_manifest(tmp_path)["description"] == "From the repo"
    # an authored description always wins
    write_manifest(tmp_path, json.dumps({"description": "Authored"}))
    assert load_manifest(tmp_path)["description"] == "Authored"


def test_unknown_fields_are_dropped(tmp_path):
    # e.g. manifests written for cast < 0.2 that still carry "variables"
    write_manifest(tmp_path, json.dumps({"variables": [{"name": "db"}]}))
    assert load_manifest(tmp_path) == EMPTY
