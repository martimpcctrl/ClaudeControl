"""Procura e instala a versão oficial mais nova, publicada nas versões (releases) do GitHub.
Só funciona no programa compilado (ClaudeControl.exe); rodando pelo código, use o git."""
import json
import os
import subprocess
import sys
import urllib.request

from .versao import REPOSITORIO, VERSAO

NOME_EXE = "ClaudeControl.exe"


def compilado():
    return bool(getattr(sys, "frozen", False))


def _numeros(v):
    partes = []
    for p in v.lstrip("vV").split("."):
        try:
            partes.append(int(p))
        except ValueError:
            partes.append(0)
    return tuple(partes)


def versao_mais_nova():
    """(versão, endereço do exe) se tiver uma versão oficial mais nova que esta; senão None.
    Dá erro (OSError/ValueError) se não conseguir perguntar ao GitHub."""
    pedido = urllib.request.Request(
        "https://api.github.com/repos/%s/releases/latest" % REPOSITORIO,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "ClaudeControl"})
    with urllib.request.urlopen(pedido, timeout=15) as r:
        dados = json.load(r)
    tag = dados.get("tag_name", "")
    if _numeros(tag) <= _numeros(VERSAO):
        return None
    for a in dados.get("assets", []):
        if a.get("name") == NOME_EXE:
            return tag.lstrip("vV"), a["browser_download_url"]
    return None


def limpar_antigo():
    """Apaga o exe antigo que sobrou da última atualização."""
    if compilado():
        try:
            os.remove(sys.executable + ".antigo")
        except OSError:
            pass


def instalar(endereco):
    """Baixa o exe novo, troca pelo atual e abre o novo. Quem chama fecha o programa depois."""
    atual = sys.executable
    novo = atual + ".novo"
    antigo = atual + ".antigo"
    pedido = urllib.request.Request(endereco, headers={"User-Agent": "ClaudeControl"})
    with urllib.request.urlopen(pedido, timeout=120) as r, open(novo, "wb") as f:
        while True:
            pedaco = r.read(65536)
            if not pedaco:
                break
            f.write(pedaco)
    if os.path.getsize(novo) < 1024 * 1024:
        os.remove(novo)
        raise OSError("o arquivo baixado veio incompleto")
    if os.path.exists(antigo):
        os.remove(antigo)
    os.rename(atual, antigo)   # o Windows deixa renomear o exe que está aberto
    try:
        os.rename(novo, atual)
    except OSError:
        os.rename(antigo, atual)
        raise
    # Sem isto o exe novo achava que era parte deste e usava a mesma pasta temporária (_MEI...): o antigo,
    # ao fechar, não conseguia apagá-la e mostrava o aviso "Failed to remove temporary directory".
    ambiente = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    subprocess.Popen([atual], env=ambiente, close_fds=True)
