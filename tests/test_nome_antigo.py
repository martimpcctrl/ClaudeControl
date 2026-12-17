import json

from claudecontrol import config


def test_traz_config_da_pasta_antiga(tmp_path, monkeypatch):
    antigo = tmp_path / "antigo.json"
    antigo.write_text(json.dumps({"esconder_claude": False}), encoding="utf-8")
    monkeypatch.setattr(config, "ARQ_CONFIG", str(tmp_path / "novo" / "config.json"))
    monkeypatch.setattr(config, "ARQ_CONFIG_ANTIGO", str(antigo))
    assert config.carregar_config()["esconder_claude"] is False


def test_modo_portatil(tmp_path):
    app = tmp_path / "app"
    app.mkdir()
    normal = config.escolher_pasta_config(str(app), "C:/AppData")
    assert normal.startswith("C:/AppData") and normal.endswith("ClaudeControl")
    (app / "portatil.txt").write_text("", encoding="utf-8")
    assert config.escolher_pasta_config(str(app), "C:/AppData") == str(app / "dados")
