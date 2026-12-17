"""Configurações do Claude Control, guardadas em %APPDATA%\\ClaudeControl\\config.json."""
import json
import os

PASTA_HOME = os.path.expanduser("~")
PASTA_CONFIG = os.path.join(os.environ.get("APPDATA", PASTA_HOME), "ClaudeControl")
ARQ_CONFIG = os.path.join(PASTA_CONFIG, "config.json")
# Pasta de quando o app se chamava Leitor do Claude: as configurações de lá são trazidas na primeira vez.
ARQ_CONFIG_ANTIGO = os.path.join(os.environ.get("APPDATA", PASTA_HOME), "LeitorClaude", "config.json")


CONFIG_PADRAO = {
    "esconder_claude": True,           # Geral
    "mostrar_ao_fechar": True,
    "procurar_atualizacao": True,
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
