from claudecontrol import atualizador, config
from claudecontrol.versao import VERSAO


def test_comparar_versoes():
    assert atualizador._numeros("v1.2.0") > atualizador._numeros("1.0.9")
    assert atualizador._numeros("1.10.0") > atualizador._numeros("1.9.0")
    assert atualizador._numeros(VERSAO) == atualizador._numeros("v" + VERSAO)


def test_rodando_pelo_codigo_nao_e_compilado():
    assert not atualizador.compilado()


def test_config_salva_e_le(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PASTA_CONFIG", str(tmp_path))
    monkeypatch.setattr(config, "ARQ_CONFIG", str(tmp_path / "config.json"))
    cfg = config.carregar_config()
    assert cfg["esconder_claude"] is True
    cfg["esconder_claude"] = False
    config.salvar_config(cfg)
    assert config.carregar_config()["esconder_claude"] is False


def test_duas_contas():
    cfg = dict(config.CONFIG_PADRAO, conta2_pasta="C:/conta2")
    assert [c for c, _ in config.pastas_das_contas(cfg)] == [1, 2]
    assert config.pastas_das_contas(cfg)[1][1] == "C:/conta2"
