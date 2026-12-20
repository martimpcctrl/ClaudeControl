from claudecontrol.console import (LEFT_CTRL_PRESSED, VK_J, achar_escolha, bloco_sendo_escrito, eventos_do_texto,
                                   limpar_titulo)


def test_quebra_de_linha_vira_ctrl_j():
    ev = eventos_do_texto("a\r\nb\nc")
    teclas = [(e.Event.Key.wVirtualKeyCode, e.Event.Key.uChar, e.Event.Key.dwControlKeyState)
              for e in ev if e.Event.Key.bKeyDown]
    assert [t[1] for t in teclas] == ["a", "\n", "b", "\n", "c"]
    assert teclas[1][0] == VK_J and teclas[1][2] & LEFT_CTRL_PRESSED


def test_permissao_numerada():
    tela = ["│ Do you want to proceed?     │",
            "│ ❯ 1. Yes                    │",
            "│   2. Yes, and don't ask again │",
            "│   3. No                     │"]
    e = achar_escolha(tela)
    assert e["opcoes"] == ["Yes", "Yes, and don't ask again", "No"]
    assert e["marcada"] == 0
    assert "proceed" in e["pergunta"]


def test_pergunta_com_descricoes():
    tela = ["  Qual fruta você prefere?",
            "  ❯ 1. Maçã",
            "       Fruta crocante",
            "    2. Banana",
            "       Fruta macia",
            "    3. Uva",
            "",
            "  ↑/↓ to navigate · enter to select · esc to cancel"]
    e = achar_escolha(tela)
    assert e["pergunta"] == "Qual fruta você prefere?"
    assert e["opcoes"] == ["Maçã", "Banana", "Uva"]


def test_menu_sem_numeros():
    tela = [" Quick safety check: Is this a project you trust?",
            "",
            " ❯ No, exit",
            "   Yes, I trust this folder",
            "",
            " enter to confirm · esc to cancel"]
    e = achar_escolha(tela)
    assert e["opcoes"] == ["No, exit", "Yes, I trust this folder"]
    assert e["marcada"] == 0


def test_campo_de_digitar_nao_e_pergunta():
    tela = ["────────", "❯\xa0Try \"fix typecheck errors\"", "────────", "  ⏵⏵ auto mode on"]
    assert achar_escolha(tela) is None
    assert achar_escolha(["● Fiz 1. isso", "  2. aquilo"]) is None
    assert achar_escolha([]) is None


def test_bloco_sendo_escrito():
    tela = ["> pedido", "", "● Primeira linha", "  segunda linha", "", "  outro parágrafo", "", "✽ Pondering… (3s)"]
    assert bloco_sendo_escrito(tela) == "Primeira linha\nsegunda linha\n\noutro parágrafo"
    tela2 = ["● Lendo arquivo", "  ⎿  conteúdo", "", "● Pronto, fiz.", "  Ran 2 shell commands"]
    assert bloco_sendo_escrito(tela2) == "Pronto, fiz."
    assert bloco_sendo_escrito(["● Bash(ls)", "  ⎿  a.txt"]) == ""


def test_limpar_titulo():
    assert limpar_titulo("✳ Minha conversa") == "Minha conversa"
    assert limpar_titulo("◑ Outra") == "Outra"
    assert limpar_titulo(None) == ""


def test_pergunta_com_marca_simples():
    tela = ["  Ask · Pergunta",
            "  Quando o Claude faz uma pergunta, o que não funciona?",
            "  > 1. Não avisa",
            "       O app não fala que tem uma pergunta.",
            "    2. Número não escolhe",
            "       Digitar o número não escolhe.",
            "    3. Type something else",
            "  ↑/↓ to navigate · enter to select · esc to cancel"]
    e = achar_escolha(tela)
    assert e["opcoes"] == ["Não avisa", "Número não escolhe", "Type something else"]
    assert e["marcada"] == 0
    assert "não funciona" in e["pergunta"]


def test_linha_do_pedido_nao_vira_pergunta():
    assert achar_escolha(["> oi tudo bem", "  ? for shortcuts"]) is None


_TELA_USO = [
    " ▝▝   ▝▝   ~\\Documents\\litezapp",
    "",
    "▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔",
    "  Settings  Status   Config   Usage   Stats",
    "",
    "  Current session",
    "  █████████▌ ┃                                       19% used",
    "  Resets 3:30pm (America/Sao_Paulo) · 1h 9m of 5h",
    "",
    "  Current week (all models)",
    "  ██████████████████████████████████████████████▌ ┃  93% used",
    "  Resets Dec 20, 6pm (America/Sao_Paulo) · day 7 of 7",
    "",
    "  MCP servers             % of usage",
    "  screenreader                   14%",
    "                                                     ↓",
]


def test_painel_do_uso():
    from claudecontrol.console import resumo_do_uso, texto_do_painel
    texto = texto_do_painel(_TELA_USO)
    assert texto.split("\n")[:3] == ["Sessão atual", "19% usado", "Renova 3:30pm (America/Sao_Paulo) · 1h 9m of 5h"]
    assert "Settings" not in texto and "█" not in texto and "↓" not in texto
    assert texto.endswith("screenreader 14%")
    assert resumo_do_uso(texto) == ("Sessão atual: 19% usado, renova 3:30pm. "
                                    "Semana atual (todos os modelos): 93% usado, renova Dec 20, 6pm.")


def test_painel_do_status_para_na_dica_do_rodape():
    from claudecontrol.console import resumo_do_uso, texto_do_painel
    tela = ["  Settings  Status   Config   Usage   Stats", "", "  Version:           2.1.351",
            "  Model:             Default", "", "  ←/→ to switch · esc to close"]
    texto = texto_do_painel(tela)
    assert texto == "Version: 2.1.351\nModel: Default"
    assert resumo_do_uso(texto) == ""


def test_sem_painel_na_tela():
    from claudecontrol.console import texto_do_painel
    assert texto_do_painel(["● Oi", "❯ "]) == ""
    assert texto_do_painel(None) == ""
