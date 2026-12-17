import json

from claudecontrol.conversas import ler_conversa, limpar_markdown, normalizar, para_caixa


def _escrever(caminho, registros):
    with open(caminho, "w", encoding="utf-8") as f:
        for r in registros:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _usuario(texto):
    return {"type": "user", "message": {"role": "user", "content": texto}}


def _claude(blocos, fim="end_turn"):
    return {"type": "assistant", "message": {"role": "assistant", "content": blocos, "stop_reason": fim}}


def _texto(t):
    return {"type": "text", "text": t}


def test_resposta_final_sem_avisos_do_meio(tmp_path):
    arq = tmp_path / "c.jsonl"
    _escrever(arq, [
        _usuario("oi"),
        _claude([_texto("Vou olhar o código.")], fim="tool_use"),
        _claude([{"type": "tool_use", "id": "1", "name": "Bash", "input": {}}], fim="tool_use"),
        {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "1", "content": "ok"}]}},
        _claude([_texto("Pronto, feito.")]),
    ])
    respostas, terminou, andamento = ler_conversa(str(arq))
    assert respostas == ["Pronto, feito."]
    assert terminou
    assert andamento == []


def test_resposta_em_andamento_nao_conta_como_pronta(tmp_path):
    arq = tmp_path / "c.jsonl"
    _escrever(arq, [
        _usuario("primeiro"),
        _claude([_texto("Resposta um.")]),
        _usuario("segundo"),
        _claude([_texto("Estou fazendo.")], fim="tool_use"),
    ])
    respostas, terminou, andamento = ler_conversa(str(arq))
    assert respostas == ["Resposta um."]
    assert not terminou
    assert andamento == ["Estou fazendo."]


def test_saida_de_comando_vira_resposta_menos_copy(tmp_path):
    arq = tmp_path / "c.jsonl"
    _escrever(arq, [
        _usuario("<command-name>/cost</command-name>"),
        _usuario("<local-command-stdout>Custo: 1 real</local-command-stdout>"),
        _usuario("<command-name>/copy</command-name>"),
        _usuario("<local-command-stdout>Copied to clipboard</local-command-stdout>"),
    ])
    respostas, _, _ = ler_conversa(str(arq))
    assert respostas == ["Custo: 1 real"]


def test_arquivo_que_nao_existe(tmp_path):
    assert ler_conversa(str(tmp_path / "nada.jsonl")) == ([], True, [])


def test_limpar_markdown():
    assert limpar_markdown("# Título\n**negrito** e `código`") == "Título\nnegrito e código"


def test_normalizar_e_caixa():
    assert normalizar("- **Oi** mundo") == "Oimundo"
    assert para_caixa("a\nb") == "a\r\nb"


def test_conversa_pelo_numero_do_processo(tmp_path, monkeypatch):
    from claudecontrol import conversas
    pasta = tmp_path / ".claude"
    (pasta / "sessions").mkdir(parents=True)
    (pasta / "projects" / "C--pasta").mkdir(parents=True)
    (pasta / "sessions" / "123.json").write_text(json.dumps({"pid": 123, "sessionId": "abc"}), encoding="utf-8")
    monkeypatch.setattr(conversas, "pastas_das_contas", lambda cfg: [(1, str(pasta))])
    assert conversas.conversa_do_processo({}, 123) == (None, 1)   # conversa nova, ainda sem arquivo
    arq = pasta / "projects" / "C--pasta" / "abc.jsonl"
    arq.write_text("", encoding="utf-8")
    assert conversas.conversa_do_processo({}, 123) == (str(arq), 1)
    assert conversas.conversa_do_processo({}, 999) is None
