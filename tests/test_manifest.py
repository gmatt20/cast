import json

from cast.manifest import load_manifest, prompt_variables

EMPTY = {
    "description": "",
    "variables": [],
    "recommended_addons": [],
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
                "variables": [{"name": "db", "prompt": "DB?", "default": "app"}],
                "addons": {"recommended": ["tailwind"], "supported": ["tailwind", "prisma"]},
                "post_init": ["echo hi"],
                "docs": ["https://example.com"],
            }
        ),
    )
    manifest = load_manifest(tmp_path)
    assert manifest["description"] == "A starter"
    assert manifest["variables"] == [{"name": "db", "prompt": "DB?", "default": "app"}]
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
                "variables": ["not-a-dict", {"no_name": True}, {"name": "ok"}],
                "addons": {"supported": "tailwind"},
                "post_init": "npm install",
            }
        ),
    )
    manifest = load_manifest(tmp_path)
    assert manifest["description"] == ""
    assert manifest["variables"] == [{"name": "ok"}]
    assert manifest["supported_addons"] is None
    assert manifest["post_init"] is None


def test_empty_post_init_list_is_preserved(tmp_path):
    write_manifest(tmp_path, json.dumps({"post_init": []}))
    assert load_manifest(tmp_path)["post_init"] == []


def test_prompt_variables_without_variables():
    assert prompt_variables({"variables": []}) == {}


def test_prompt_variables_non_tty_uses_defaults(monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    manifest = {"variables": [{"name": "db", "default": "app"}, {"name": "port"}]}
    assert prompt_variables(manifest) == {"db": "app", "port": ""}


def test_prompt_variables_tty_asks_and_falls_back_on_cancel(monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)

    class FakePrompt:
        def __init__(self, answer):
            self.answer = answer

        def ask(self):
            return self.answer

    answers = iter(["custom_db", None])
    prompts = []

    def fake_text(message, default=""):
        prompts.append((message, default))
        return FakePrompt(next(answers))

    monkeypatch.setattr("cast.manifest.questionary.text", fake_text)
    manifest = {
        "variables": [
            {"name": "db", "prompt": "Database name", "default": "app"},
            {"name": "port", "default": "3000"},
        ]
    }
    # answered prompt is used; cancelled prompt (None) falls back to the default
    assert prompt_variables(manifest) == {"db": "custom_db", "port": "3000"}
    assert prompts == [("Database name:", "app"), ("port:", "3000")]
