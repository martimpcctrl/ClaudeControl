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


def test_lista_de_conversas_antigas(tmp_path, monkeypatch):
    from claudecontrol import conversas
    pasta = tmp_path / ".claude" / "projects" / "C--proj"
    pasta.mkdir(parents=True)
    _escrever(str(pasta / "aaa.jsonl"), [
        {"type": "user", "cwd": "C:\\proj", "message": {"content": "arruma o botão de salvar"}},
        {"type": "ai-title", "aiTitle": "Botão de salvar"}])
    _escrever(str(pasta / "bbb.jsonl"), [
        {"type": "user", "cwd": "C:\\proj", "message": {"content": "outro pedido sem título"}}])
    _escrever(str(pasta / "vazia.jsonl"), [{"type": "mode", "mode": "normal"}])
    monkeypatch.setattr(conversas, "pastas_das_contas", lambda cfg: [(2, str(tmp_path / ".claude"))])
    lista = {c["sessao"]: c for c in conversas.listar_conversas({})}
    assert set(lista) == {"aaa", "bbb"}   # a vazia fica de fora
    assert lista["aaa"]["titulo"] == "Botão de salvar"
    assert lista["bbb"]["titulo"] == "outro pedido sem título"
    assert lista["aaa"]["pasta"] == "C:\\proj" and lista["aaa"]["conta"] == 2


def test_descrever_quando():
    from claudecontrol.conversas import descrever_quando
    import time
    agora = time.mktime((2026, 12, 17, 15, 0, 0, 0, 0, -1))
    assert descrever_quando(agora - 3600, agora) == "hoje 14:00"
    assert descrever_quando(agora - 86400, agora) == "ontem 15:00"
    assert descrever_quando(agora - 5 * 86400, agora) == "12/12 15:00"


def test_interrompido_com_esc_conta_como_parado(tmp_path):
    arq = tmp_path / "c.jsonl"
    _escrever(arq, [
        _usuario("oi"),
        _claude([_texto("Olá.")]),
        _usuario("faça uma coisa longa"),
        _claude([{"type": "tool_use", "id": "1", "name": "Bash", "input": {}}], fim="tool_use"),
        {"type": "user", "message": {"content": [{"type": "text", "text": "[Request interrupted by user for tool use]"}]}},
    ])
    respostas, terminou, _ = ler_conversa(arq)
    assert terminou
    assert respostas == ["Olá."]


def test_mensagem_antiga_na_tela_nao_e_texto_novo(tmp_path):
    from claudecontrol.conversas import ler_conversa_toda, tela_tem_texto_novo
    arq = tmp_path / "c.jsonl"
    _escrever(arq, [
        _usuario("primeiro"),
        _claude([_texto("Vou procurar os arquivos de configuração do projeto agora.")], fim="tool_use"),
        _claude([{"type": "tool_use", "id": "1", "name": "Bash", "input": {}}], fim="tool_use"),
        {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "1", "content": "ok"}]}},
        _claude([_texto("Pronto.")]),
        _usuario("segundo"),
        _claude([_texto("Olhando.")], fim="tool_use"),
    ])
    respostas, terminou, andamento, todos = ler_conversa_toda(str(arq))
    assert not terminou
    # O aviso do meio do primeiro pedido não está nas respostas nem no andamento, mas é antigo.
    antiga = "Vou procurar os arquivos de configuração do projeto agora."
    assert not tela_tem_texto_novo(antiga, andamento + todos + respostas)
    assert tela_tem_texto_novo("Achei o problema no arquivo principal.", andamento + todos + respostas)
    assert not tela_tem_texto_novo("", todos)


def test_paragrafos_ja_falados_nao_repetem():
    from claudecontrol.conversas import paragrafos_novos
    falados = set()
    assert paragrafos_novos("Um.\r\n\r\nDois.", falados) == ["Um.", "Dois."]
    assert paragrafos_novos("Um.\r\n\r\nDois.\r\n\r\nTrês.", falados) == ["Três."]
    assert paragrafos_novos("Dois.", falados) == []


def test_comando_no_formato_novo_vira_resposta(tmp_path):
    # Claude Code 2.1.351 em diante: comando e saída vêm como "system" local_command, mais um "user" isMeta
    # com a mesma saída em markdown (que não pode virar pedido).
    arq = tmp_path / "c.jsonl"
    _escrever(arq, [
        {"type": "system", "subtype": "local_command", "content": "<command-name>/context</command-name>"},
        {"type": "system", "subtype": "local_command",
         "content": "<local-command-stdout> \x1b[1mContext usage\x1b[22m\n\x1b[38;2;1;1;1m⛁ ⛁ ⛶ \x1b[39m  Opus 5.5\n"
                    "   ⛶ ⛶   42k/400k tokens (10%)</local-command-stdout>"},
        {"type": "user", "isMeta": True, "message": {"content": "## Context Usage"}},
    ])
    respostas, terminou, _ = ler_conversa(str(arq))
    assert respostas == ["Context usage\nOpus 5.5\n42k/400k tokens (10%)"]
    assert terminou


def test_limpar_desenhos():
    from claudecontrol.conversas import limpar_desenhos
    assert limpar_desenhos("⛁ ⛀ ⛶   Opus\n\n\n\n  █████▌ ┃  19%") == "Opus\n\n19%"
