"""Lê as conversas que o Claude Code guarda (arquivos .jsonl) e separa as respostas."""
import glob
import json
import os
import re
import time

from .config import pastas_das_contas

DIAS_RECENTES = 3


def arquivos_recentes(cfg):
    """[(arquivo, conta)] das conversas mexidas nos últimos dias, a mais nova primeiro."""
    limite = time.time() - DIAS_RECENTES * 86400
    arqs = []
    for conta, pasta in pastas_das_contas(cfg):
        for a in glob.glob(os.path.join(pasta, "projects", "*", "*.jsonl")):
            try:
                if os.path.getmtime(a) >= limite:
                    arqs.append((a, conta))
            except OSError:
                pass
    arqs.sort(key=lambda x: os.path.getmtime(x[0]), reverse=True)
    return arqs


def conversa_do_processo(cfg, pid):
    """(arquivo, conta) da conversa do Claude com este número de processo, pelo arquivo sessions/<pid>.json que o
    Claude Code guarda. O arquivo vem None se a conversa ainda não tem nada escrito. None se não achou o processo."""
    for conta, pasta in pastas_das_contas(cfg):
        try:
            with open(os.path.join(pasta, "sessions", "%d.json" % pid), encoding="utf-8") as f:
                sessao = json.load(f).get("sessionId")
        except (OSError, ValueError, AttributeError):
            continue
        if not sessao:
            continue
        achados = glob.glob(os.path.join(pasta, "projects", "*", sessao + ".jsonl"))
        return (achados[0] if achados else None), conta
    return None


def titulo_da_conversa(arq):
    titulo = ""
    try:
        with open(arq, encoding="utf-8", errors="replace") as f:
            for linha in f:
                if '"ai-title"' in linha or '"custom-title"' in linha:
                    try:
                        d = json.loads(linha)
                    except ValueError:
                        continue
                    titulo = d.get("customTitle") or d.get("aiTitle") or titulo
    except OSError:
        pass
    return titulo


def mapa_de_titulos(cfg):
    """{título da conversa: (arquivo, conta)}"""
    mapa = {}
    for arq, conta in arquivos_recentes(cfg):
        t = titulo_da_conversa(arq)
        if t and t not in mapa:
            mapa[t] = (arq, conta)
    return mapa


_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_NOME_CMD = re.compile(r"<command-name>\s*(/[\w-]+)")
CMDS_IGNORADOS = {"/copy", "/exit", "/clear", "/rename", "/theme", "/vim"}   # saída que não interessa ler
_SAIDA_CMD = re.compile(r"<local-command-stdout>(.*?)</local-command-stdout>", re.S)


def _texto_usuario(d):
    c = (d.get("message") or {}).get("content")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "\n".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
    return ""


def _eh_pedido_real(d):
    if d.get("isMeta") or d.get("isSidechain"):
        return False
    c = (d.get("message") or {}).get("content")
    if isinstance(c, str):
        return not c.lstrip().startswith(("<local-command", "<command-name", "<command-message"))
    if isinstance(c, list):
        tem_texto = any(isinstance(b, dict) and b.get("type") == "text" for b in c)
        tem_resultado = any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c)
        return tem_texto and not tem_resultado
    return False


def ler_conversa(arq):
    """(respostas, terminou, andamento).
    respostas: a resposta final de cada pedido seu (a saída de comandos como /cost também conta);
    terminou: o Claude parou de trabalhar; andamento: todos os textos do pedido atual, com os avisos."""
    respostas, atual, andamento = [], [], []
    terminou = True
    ultimo_cmd = ""
    try:
        with open(arq, encoding="utf-8", errors="replace") as f:
            for linha in f:
                try:
                    d = json.loads(linha)
                except ValueError:
                    continue
                tipo = d.get("type")
                if tipo == "user" and not d.get("isSidechain"):
                    texto = _texto_usuario(d)
                    nome_cmd = _NOME_CMD.search(texto)
                    if nome_cmd:
                        ultimo_cmd = nome_cmd.group(1)
                    saida = _SAIDA_CMD.search(texto)
                    if saida and ultimo_cmd in CMDS_IGNORADOS:
                        pass
                    elif saida:
                        s = _ANSI.sub("", saida.group(1)).strip()
                        if s:
                            if atual:
                                respostas.append("\n\n".join(atual))
                            respostas.append(s)
                            atual, andamento = [], []
                    elif _eh_pedido_real(d):
                        if atual:
                            respostas.append("\n\n".join(atual))
                        atual, andamento = [], []
                        terminou = False
                elif tipo == "assistant" and not d.get("isSidechain"):
                    msg = d.get("message") or {}
                    for b in msg.get("content") or []:
                        if not isinstance(b, dict):
                            continue
                        if b.get("type") == "text" and b.get("text", "").strip():
                            atual.append(b["text"].strip())
                            andamento.append(b["text"].strip())
                        elif b.get("type") == "tool_use":
                            atual = []   # o texto antes de uma ferramenta era só aviso de andamento
                    terminou = msg.get("stop_reason") == "end_turn"
    except OSError:
        return [], True, []
    if atual and terminou:   # com o Claude ainda trabalhando, o texto do pedido atual não é resposta pronta
        respostas.append("\n\n".join(atual))
    return respostas, terminou, ([] if terminou else andamento)


def limpar_markdown(t):
    t = re.sub(r"```[^\n]*\n?", "", t)
    t = t.replace("**", "").replace("`", "")
    t = re.sub(r"^#{1,6}\s*", "", t, flags=re.M)
    return t


def normalizar(t):
    return re.sub(r"[\s*`#_>-]", "", t)


def para_caixa(t):
    return t.replace("\r\n", "\n").replace("\n", "\r\n")
