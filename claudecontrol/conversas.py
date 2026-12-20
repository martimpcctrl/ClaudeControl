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


def _inicio_da_conversa(arq, max_linhas=400):
    """(pasta onde o Claude trabalhava, primeiro pedido) lendo só o começo do arquivo."""
    pasta, pedido = "", ""
    try:
        with open(arq, encoding="utf-8", errors="replace") as f:
            for n, linha in enumerate(f):
                if n >= max_linhas or (pasta and pedido):
                    break
                if '"cwd"' not in linha and '"user"' not in linha:
                    continue
                try:
                    d = json.loads(linha)
                except ValueError:
                    continue
                pasta = pasta or d.get("cwd") or ""
                if not pedido and d.get("type") == "user" and _eh_pedido_real(d):
                    pedido = " ".join(_texto_usuario(d).split())[:80]
    except OSError:
        pass
    return pasta, pedido


def _titulo_no_fim(arq, tamanho=262144):
    """O título mais novo, lendo só o fim do arquivo (o Claude escreve o título de novo de tempos em tempos)."""
    try:
        with open(arq, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - tamanho))
            fim = f.read().decode("utf-8", errors="replace")
    except OSError:
        return ""
    titulo = ""
    for linha in fim.splitlines():
        if '"ai-title"' in linha or '"custom-title"' in linha:
            try:
                d = json.loads(linha)
            except ValueError:
                continue
            titulo = d.get("customTitle") or d.get("aiTitle") or titulo
    return titulo


def listar_conversas(cfg, dias=30, limite=100):
    """Conversas guardadas pelo Claude Code, a mais nova primeiro: [{arquivo, conta, sessao, titulo, pasta, quando}].
    Fica de fora a conversa que só tem o começo (sem nenhum pedido seu)."""
    corte = time.time() - dias * 86400
    achadas = []
    for conta, pasta_conta in pastas_das_contas(cfg):
        for a in glob.glob(os.path.join(pasta_conta, "projects", "*", "*.jsonl")):
            try:
                quando = os.path.getmtime(a)
            except OSError:
                continue
            if quando >= corte:
                achadas.append((quando, a, conta))
    achadas.sort(reverse=True)
    conversas = []
    for quando, a, conta in achadas:
        pasta, pedido = _inicio_da_conversa(a)
        titulo = _titulo_no_fim(a) or pedido
        if not titulo:
            continue
        conversas.append({"arquivo": a, "conta": conta, "sessao": os.path.splitext(os.path.basename(a))[0],
                          "titulo": titulo, "pasta": pasta, "quando": quando})
        if len(conversas) >= limite:
            break
    return conversas


def descrever_quando(quando, agora=None):
    agora = agora or time.time()
    dia = time.localtime(quando)
    hoje = time.localtime(agora)
    ontem = time.localtime(agora - 86400)
    hora = time.strftime("%H:%M", dia)
    if dia[:3] == hoje[:3]:
        return "hoje " + hora
    if dia[:3] == ontem[:3]:
        return "ontem " + hora
    return time.strftime("%d/%m", dia) + " " + hora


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
    return ler_conversa_toda(arq)[:3]


def ler_conversa_toda(arq):
    """Como ler_conversa, mais um quarto item: todos os textos que o Claude já escreveu na conversa (também os
    avisos do meio de pedidos antigos), para reconhecer uma mensagem antiga que o terminal mostra de novo."""
    respostas, atual, andamento, todos = [], [], [], []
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
                # O Claude Code novo guarda os comandos (/context, /cost...) e a saída deles como "system"
                # local_command; o antigo guardava como "user". Os dois são lidos do mesmo jeito.
                comando = tipo == "system" and d.get("subtype") == "local_command"
                if (tipo == "user" or comando) and not d.get("isSidechain"):
                    texto = (d.get("content") or "") if comando else _texto_usuario(d)
                    nome_cmd = _NOME_CMD.search(texto)
                    if nome_cmd:
                        ultimo_cmd = nome_cmd.group(1)
                    saida = _SAIDA_CMD.search(texto)
                    if saida and ultimo_cmd in CMDS_IGNORADOS:
                        pass
                    elif saida:
                        s = limpar_desenhos(_ANSI.sub("", saida.group(1)))
                        if s:
                            if atual:
                                respostas.append("\n\n".join(atual))
                            respostas.append(s)
                            atual, andamento = [], []
                    elif texto.lstrip().startswith("[Request interrupted"):
                        terminou = True   # você interrompeu (Esc): o Claude parou, mesmo sem a resposta final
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
                            todos.append(b["text"].strip())
                            andamento.append(b["text"].strip())
                        elif b.get("type") == "tool_use":
                            atual = []   # o texto antes de uma ferramenta era só aviso de andamento
                    terminou = msg.get("stop_reason") == "end_turn"
    except OSError:
        return [], True, [], []
    if atual and terminou:   # com o Claude ainda trabalhando, o texto do pedido atual não é resposta pronta
        respostas.append("\n\n".join(atual))
    return respostas, terminou, ([] if terminou else andamento), todos


def tela_tem_texto_novo(tela, conhecidos):
    """O bloco da tela do Claude é texto ainda não lido na conversa? Mensagem antiga repetida pelo terminal não é."""
    n = normalizar(tela)
    if not n:
        return False
    return n[:40] not in normalizar("\n".join(conhecidos))


def paragrafos_novos(texto, falados):
    """Os parágrafos de `texto` que ainda não foram falados; guarda os novos em `falados` (um set)."""
    novos = []
    for p in re.split(r"(?:\r?\n){2,}", texto):
        n = normalizar(p)
        if n and n not in falados:
            falados.add(n)
            novos.append(p.strip())
    return novos


_DESENHOS = re.compile(r"[⛁⛀⛶⛝█▌▍▎▏▋▊▉░▒▓┃▔]")


def limpar_desenhos(t):
    """Tira os quadradinhos e as barras que o Claude desenha (como no /context e no /usage): o leitor de tela
    lia cada um. Cada linha fica sem os espaços que sobram, e linhas vazias seguidas viram uma só."""
    linhas = [" ".join(_DESENHOS.sub("", l).split()) for l in t.splitlines()]
    t = "\n".join(linhas).strip()
    return re.sub(r"\n{3,}", "\n\n", t)


def limpar_markdown(t):
    t = re.sub(r"```[^\n]*\n?", "", t)
    t = t.replace("**", "").replace("`", "")
    t = re.sub(r"^#{1,6}\s*", "", t, flags=re.M)
    return t


def normalizar(t):
    return re.sub(r"[\s*`#_>-]", "", t)


def para_caixa(t):
    return t.replace("\r\n", "\n").replace("\n", "\r\n")
