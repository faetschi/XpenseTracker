import json

from app.core import config


def test_save_user_settings_merges_and_writes_utf8(tmp_path, monkeypatch):
    path = tmp_path / "data" / "user_settings.json"
    path.parent.mkdir()
    rules = [{"contains": "OSTERR. KONTROLL", "category": "Frisör"}]
    path.write_text(json.dumps({"BANK_RECURRING_MAPPINGS": rules, "THEME_MODE": "dark"}), encoding="utf-8")
    monkeypatch.setattr(config, "USER_SETTINGS_PATH", str(path))

    config.save_user_settings({"THEME_MODE": "light", "EXPENSE_CATEGORIES": ["Frisör"]})

    raw = path.read_bytes()
    assert "Frisör".encode("utf-8") in raw
    assert json.loads(raw.decode("utf-8")) == {
        "BANK_RECURRING_MAPPINGS": rules,
        "THEME_MODE": "light",
        "EXPENSE_CATEGORIES": ["Frisör"],
    }
    assert not (path.parent / "user_settings.json.tmp").exists()


def test_save_user_settings_creates_missing_file(tmp_path, monkeypatch):
    path = tmp_path / "new" / "user_settings.json"
    monkeypatch.setattr(config, "USER_SETTINGS_PATH", str(path))

    config.save_user_settings({"BANK_AI_AUTO_MAPPING": True})

    assert json.loads(path.read_text(encoding="utf-8")) == {"BANK_AI_AUTO_MAPPING": True}
