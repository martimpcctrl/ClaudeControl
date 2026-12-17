"""Configurações do Claude Control, guardadas em %APPDATA%\\ClaudeControl\\config.json.
No modo portátil (arquivo portatil.txt ao lado do programa), ficam na pasta "dados", junto do programa."""
import json
import os
import sys

PASTA_HOME = os.path.expanduser("~")


def pasta_do_app():
    """Onde está o programa: a pasta do exe, ou a pasta do código quando roda pelo Python."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def escolher_pasta_config(pasta_app, appdata):
    if os.path.exists(os.path.join(pasta_app, "portatil.txt")):
        return os.path.join(pasta_app, "dados")
    return os.path.join(appdata, "ClaudeControl")


PASTA_CONFIG = escolher_pasta_config(pasta_do_app(), os.environ.get("APPDATA", PASTA_HOME))
PORTATIL = PASTA_CONFIG.startswith(pasta_do_app())
ARQ_CONFIG = os.path.join(PASTA_CONFIG, "config.json")
# Pasta de quando o app se chamava Leitor do Claude: as configurações de lá são trazidas na primeira vez.
ARQ_CONFIG_ANTIGO = os.path.join(os.environ.get("APPDATA", PASTA_HOME), "LeitorClaude", "config.json")


CONFIG_PADRAO = {
    "esconder_claude": True,           # Geral
    "mostrar_ao_fechar": True,
    "procurar_atualizacao": True,
    "perguntar_abrir": True,           # ao abrir sem nenhum Claude, oferece abrir um
    "aviso_visto": False,              # o aviso de "não é oficial" já apareceu uma vez
    "tirar_markdown": True,            # Leitura
    "falar_inicio_resposta": False,
    "mostrar_andamento": True,
    "ler_andamento": False,
    "avisar_resposta": True,
    "ler_tela_apos_menu": True,        # Comandos
    "voz_enviar_sozinho": False,       # Voz
    "conta2_pasta": os.path.join(PASTA_HOME, ".claude-conta2"),   # Contas
    "pasta_trabalho": os.path.join(PASTA_HOME, "Documents"),
    "janela_escondida": 0,             # interno: janela que o app escondeu (para devolver)
}


def carregar_config():
    cfg = dict(CONFIG_PADRAO)
    arq = ARQ_CONFIG if os.path.exists(ARQ_CONFIG) or not os.path.exists(ARQ_CONFIG_ANTIGO) else ARQ_CONFIG_ANTIGO
    try:
        with open(arq, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except (OSError, ValueError):
        pass
    return cfg


def salvar_config(cfg):
    try:
        os.makedirs(PASTA_CONFIG, exist_ok=True)
        with open(ARQ_CONFIG, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)
    except OSError:
        pass


def pastas_das_contas(cfg):
    """[(número da conta, pasta de configuração do Claude)]"""
    return [(1, os.path.join(PASTA_HOME, ".claude")), (2, cfg["conta2_pasta"])]
