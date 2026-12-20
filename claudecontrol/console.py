"""Conversa com o console do Claude Code (o terminal dele), mesmo com a janela escondida:
acha o processo, lê o título e a tela, e digita nele."""
import ctypes
import ctypes.wintypes as wt
import re

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32


kernel32.CreateFileW.restype = ctypes.c_void_p
kernel32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p]
kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
kernel32.GetConsoleWindow.restype = wt.HWND
user32.GetAncestor.restype = wt.HWND
user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]

INVALIDO = ctypes.c_void_p(-1).value


class _COORD(ctypes.Structure):
    _fields_ = [("X", ctypes.c_short), ("Y", ctypes.c_short)]


class _SMALL_RECT(ctypes.Structure):
    _fields_ = [("L", ctypes.c_short), ("T", ctypes.c_short), ("R", ctypes.c_short), ("B", ctypes.c_short)]


class _CSBI(ctypes.Structure):
    _fields_ = [("size", _COORD), ("cur", _COORD), ("attr", wt.WORD), ("win", _SMALL_RECT), ("max", _COORD)]


class _KEY_EVENT(ctypes.Structure):
    _fields_ = [("bKeyDown", wt.BOOL), ("wRepeatCount", wt.WORD), ("wVirtualKeyCode", wt.WORD),
                ("wVirtualScanCode", wt.WORD), ("uChar", wt.WCHAR), ("dwControlKeyState", wt.DWORD)]


class _EV(ctypes.Union):
    _fields_ = [("Key", _KEY_EVENT)]


class _INPUT_RECORD(ctypes.Structure):
    _fields_ = [("EventType", wt.WORD), ("Event", _EV)]


kernel32.GetConsoleScreenBufferInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(_CSBI)]
kernel32.ReadConsoleOutputCharacterW.argtypes = [ctypes.c_void_p, wt.LPWSTR, wt.DWORD, _COORD, ctypes.POINTER(wt.DWORD)]
kernel32.WriteConsoleInputW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_INPUT_RECORD), wt.DWORD, ctypes.POINTER(wt.DWORD)]

VK_TAB, VK_RETURN, VK_ESC, VK_UP, VK_DOWN = 0x09, 0x0D, 0x1B, 0x26, 0x28
SHIFT_PRESSED = 0x0010
LEFT_CTRL_PRESSED = 0x0008
VK_J = 0x4A


class _Anexado:
    """Liga o app ao console do Claude enquanto dura o `with`."""

    def __init__(self, pid):
        self.pid = pid
        self.ok = False

    def __enter__(self):
        kernel32.FreeConsole()
        self.ok = bool(kernel32.AttachConsole(self.pid))
        return self

    def __exit__(self, *a):
        kernel32.FreeConsole()

    def abrir(self, nome):
        h = kernel32.CreateFileW(nome, 0xC0000000, 3, None, 3, 0, None)
        return None if h in (None, INVALIDO) else h


def pids_do_claude():
    """Processos claude.exe abertos."""
    class PE(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                    ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                    ("szExeFile", wt.WCHAR * 260)]

    kernel32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    snap = kernel32.CreateToolhelp32Snapshot(2, 0)  # TH32CS_SNAPPROCESS
    pids = []
    if snap in (None, INVALIDO):
        return pids
    pe = PE()
    pe.dwSize = ctypes.sizeof(PE)
    ok = kernel32.Process32FirstW(ctypes.c_void_p(snap), ctypes.byref(pe))
    while ok:
        if pe.szExeFile.lower() == "claude.exe":
            pids.append(pe.th32ProcessID)
        ok = kernel32.Process32NextW(ctypes.c_void_p(snap), ctypes.byref(pe))
    kernel32.CloseHandle(snap)
    return pids


def _classe(h):
    b = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(h, b, 256)
    return b.value


def _titulo_janela(h):
    n = user32.GetWindowTextLengthW(h)
    b = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(h, b, n + 1)
    return b.value


def janela_por_titulo(titulo):
    achada = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, _):
        if _classe(h) in ("CASCADIA_HOSTING_WINDOW_CLASS", "ConsoleWindowClass") and _titulo_janela(h) == titulo:
            achada.append(h)
            return False
        return True

    user32.EnumWindows(cb, 0)
    return achada[0] if achada else None


def titulo_do_console(pid):
    with _Anexado(pid) as a:
        if not a.ok:
            return None
        b = ctypes.create_unicode_buffer(1024)
        kernel32.GetConsoleTitleW(b, 1024)
        return b.value


def info_do_console(pid):
    """(título do console, janela que mostra o Claude) ou (None, None)."""
    with _Anexado(pid) as a:
        if not a.ok:
            return None, None
        b = ctypes.create_unicode_buffer(1024)
        kernel32.GetConsoleTitleW(b, 1024)
        titulo = b.value
        h = kernel32.GetConsoleWindow()
        janela = None
        if h:
            if _classe(h) == "PseudoConsoleWindow":
                dono = user32.GetAncestor(h, 3)  # GA_ROOTOWNER: a janela do Terminal
                if dono and dono != h:
                    janela = dono
            else:
                janela = h
    if not janela:
        janela = janela_por_titulo(titulo)
    return titulo, janela


def ler_tela(pid):
    """Linhas visíveis agora na tela do Claude."""
    with _Anexado(pid) as a:
        if not a.ok:
            return None
        h = a.abrir("CONOUT$")
        if not h:
            return None
        try:
            c = _CSBI()
            kernel32.GetConsoleScreenBufferInfo(h, ctypes.byref(c))
            linhas = []
            n = wt.DWORD()
            for y in range(c.win.T, c.win.B + 1):
                buf = ctypes.create_unicode_buffer(c.size.X + 1)
                kernel32.ReadConsoleOutputCharacterW(h, buf, c.size.X, _COORD(0, y), ctypes.byref(n))
                linhas.append(buf.value[:n.value].rstrip())
            while linhas and not linhas[-1]:
                linhas.pop()
            return linhas
        finally:
            kernel32.CloseHandle(h)


_TECLAS_ESTENDIDAS = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E}   # setas, Home, End...
ENHANCED_KEY = 0x0100


def _evento(vk, ch, desce, ctrl=0):
    r = _INPUT_RECORD()
    r.EventType = 1  # KEY_EVENT
    scan = user32.MapVirtualKeyW(vk, 0) if vk else 0   # alguns programas leem a tecla pelo código de varredura
    if vk in _TECLAS_ESTENDIDAS:
        ctrl |= ENHANCED_KEY
    r.Event.Key = _KEY_EVENT(desce, 1, vk, scan, ch, ctrl)
    return r


def eventos_do_texto(texto):
    """Teclas para escrever `texto`. Cada quebra de linha vira Ctrl+J, que no Claude Code cria uma linha nova
    no pedido sem enviar (o Enter enviaria)."""
    eventos = []
    for ch in texto.replace("\r\n", "\n").replace("\r", "\n"):
        if ch == "\n":
            eventos.append(_evento(VK_J, "\n", True, LEFT_CTRL_PRESSED))
            eventos.append(_evento(VK_J, "\n", False, LEFT_CTRL_PRESSED))
            continue
        codigo = ch.encode("utf-16-le")
        for k in range(0, len(codigo), 2):
            u = chr(codigo[k] | (codigo[k + 1] << 8))
            eventos.append(_evento(0, u, True))
            eventos.append(_evento(0, u, False))
    return eventos


def mandar_teclas(pid, texto="", teclas=()):
    """Escreve `texto` e depois as `teclas` [(vk, caractere, ctrl)] no console do Claude."""
    eventos = eventos_do_texto(texto)
    for vk, ch, ctrl in teclas:
        eventos.append(_evento(vk, ch, True, ctrl))
        eventos.append(_evento(vk, ch, False, ctrl))
    if not eventos:
        return True
    with _Anexado(pid) as a:
        if not a.ok:
            return False
        h = a.abrir("CONIN$")
        if not h:
            return False
        try:
            arr = (_INPUT_RECORD * len(eventos))(*eventos)
            n = wt.DWORD()
            return bool(kernel32.WriteConsoleInputW(h, arr, len(eventos), ctypes.byref(n)))
        finally:
            kernel32.CloseHandle(h)


ENTER = (VK_RETURN, "\r", 0)
ESC = (VK_ESC, "\x1b", 0)
SETA_CIMA = (VK_UP, "\0", 0)
SETA_BAIXO = (VK_DOWN, "\0", 0)
SHIFT_TAB = (VK_TAB, "\t", SHIFT_PRESSED)


def limpar_titulo(t):
    # O Claude põe um sinal no começo do título (◑, ✳, *): fica só o nome da conversa.
    return re.sub(r"^[^\w]+", "", t or "", flags=re.UNICODE).strip()


_FERRAMENTA_RESUMO = re.compile(r"^  (Ran|Read|Searched|Wrote|Updated|Edited|Listed|Fetched|Called) ")


def bloco_sendo_escrito(linhas):
    """O último texto do Claude na tela (o que ele pode estar escrevendo agora), sem as marcas da tela."""
    if not linhas:
        return ""
    inicio = None
    for i, l in enumerate(linhas):
        if l.startswith(("● ", "⏺ ")):
            prox = next((x for x in linhas[i + 1:] if x.strip()), "")
            if not prox.lstrip().startswith("⎿"):   # com ⎿ embaixo é uma ferramenta, não texto
                inicio = i
    if inicio is None:
        return ""
    bloco = [linhas[inicio][2:]]
    for l in linhas[inicio + 1:]:
        if l and not l.startswith("  "):
            break
        if _FERRAMENTA_RESUMO.match(l) or l.lstrip().startswith("⎿"):
            break
        bloco.append(l[2:] if l.startswith("  ") else l)
    while bloco and not bloco[-1].strip():
        bloco.pop()
    return "\n".join(bloco)


_DESENHO_PAINEL = re.compile(r"[█▌▍▎▏▋▊▉░▒▓┃▔─━↓↑]")
_ABAS_PAINEL = ("Settings", "Status", "Config", "Usage")
_TRADUCOES_USO = [
    (re.compile(r"^Current session$"), "Sessão atual"),
    (re.compile(r"^Current week \(all models\)$"), "Semana atual (todos os modelos)"),
    (re.compile(r"^Current week \((.+)\)$"), r"Semana atual (\1)"),
    (re.compile(r"(\d+(?:\.\d+)?)% used"), r"\1% usado"),
    (re.compile(r"^Resets "), "Renova "),
]


def texto_do_painel(linhas):
    """O painel que o /usage e o /status abrem (abas Settings, Status, Config, Usage), como texto limpo:
    sem as barras desenhadas, sem a linha das abas e sem a dica do rodapé. "" se o painel não está na tela."""
    if not linhas:
        return ""
    topo = next((i for i, l in enumerate(linhas) if all(a in l for a in _ABAS_PAINEL)), None)
    if topo is None:
        return ""
    saida = []
    for l in linhas[topo + 1:]:
        if "esc to close" in l or "to switch" in l:
            break
        l = " ".join(_DESENHO_PAINEL.sub(" ", l).split())
        for padrao, troca in _TRADUCOES_USO:
            l = padrao.sub(troca, l)
        if l or (saida and saida[-1]):
            saida.append(l)
    while saida and not saida[-1]:
        saida.pop()
    return "\n".join(saida)


_RENOVA = re.compile(r"^Renova (.+?)(?: \(|$| ·)")


def resumo_do_uso(texto):
    """Frase curta para falar: "Sessão atual: 19% usado, renova 3:30pm. ..." (só o que tem porcentagem)."""
    linhas = texto.split("\n")
    partes = []
    for i, l in enumerate(linhas):
        m = re.match(r"^(\d+(?:\.\d+)?)% usado$", l)
        if not m or i == 0:
            continue
        frase = "%s: %s%% usado" % (linhas[i - 1], m.group(1))
        renova = _RENOVA.match(linhas[i + 1]) if i + 1 < len(linhas) else None
        if renova:
            frase += ", renova " + renova.group(1)
        partes.append(frase + ".")
    return " ".join(partes)


_BORDA = re.compile(r"[│╭╮╰╯┃]")
# Algumas versões do Claude marcam a opção escolhida com ">" em vez de "❯": vira "❯" antes de procurar.
_MARCA_SIMPLES = re.compile(r"^([\s│┃]*)>(?=\s)")


def trocar_marca(linhas):
    return [_MARCA_SIMPLES.sub(lambda m: m.group(1) + "❯", l) for l in linhas]


_OPCAO = re.compile(r"^(❯\s*)?(\d+)\.\s+(.*\S)\s*$")


def achar_escolha(linhas):
    """Se o Claude está mostrando uma pergunta com opções numeradas (pergunta dele ou pedido de permissão),
    devolve {"pergunta", "opcoes", "marcada", "assinatura"}; senão None. `marcada` é o índice do ❯."""
    if not linhas:
        return None
    linhas = trocar_marca(linhas)
    limpas = [_BORDA.sub("", l).strip() for l in linhas]
    achadas = []   # (linha, número, texto, marcada)
    for i, l in enumerate(limpas):
        m = _OPCAO.match(l)
        if m:
            achadas.append((i, int(m.group(2)), m.group(3).strip(), bool(m.group(1))))
    inicio = max((k for k, a in enumerate(achadas) if a[1] == 1), default=None)
    if inicio is None:
        return _escolha_sem_numeros(linhas, limpas)
    grupo = [achadas[inicio]]
    for a in achadas[inicio + 1:]:
        if a[1] == grupo[-1][1] + 1 and a[0] - grupo[-1][0] <= 4:
            grupo.append(a)
        else:
            break
    if len(grupo) < 2 or not any(a[3] for a in grupo):
        return _escolha_sem_numeros(linhas, limpas)
    return _montar_escolha(limpas, grupo[0][0], [a[2] for a in grupo], next(k for k, a in enumerate(grupo) if a[3]))


def _escolha_sem_numeros(linhas, limpas):
    """Menus do Claude com opções sem número (como "Você confia nesta pasta?"): a marcada tem ❯ e as outras
    ficam alinhadas com ela; embaixo vem a dica "enter to confirm" ou parecida."""
    marc = max((i for i, l in enumerate(linhas) if "❯" in l), default=None)
    if marc is None:
        return None
    col = linhas[marc].index("❯")
    if linhas[marc][:col].strip(" │┃"):
        return None

    def opcao(l):
        return len(l) > col + 2 and not l[:col].strip(" │┃") and l[col:col + 2] in ("  ", "❯ ") and l[col + 2:].strip()

    ini = marc
    while ini > 0 and opcao(linhas[ini - 1]):
        ini -= 1
    fim = marc
    while fim + 1 < len(linhas) and opcao(linhas[fim + 1]):
        fim += 1
    if fim == ini:
        return None
    rodape = " ".join(linhas[fim + 1:fim + 4]).lower()
    if not any(d in rodape for d in ("enter to", "esc to", "to select", "to confirm")):
        return None
    opcoes = [_BORDA.sub("", l[col + 2:]).strip() for l in linhas[ini:fim + 1]]
    return _montar_escolha(limpas, ini, opcoes, marc - ini)


def _montar_escolha(limpas, linha_primeira, opcoes, marcada):
    pergunta = []
    for l in reversed(limpas[max(0, linha_primeira - 10):linha_primeira]):
        if not l:
            continue
        if set(l) <= set("─━-═ "):
            break
        pergunta.insert(0, l.lstrip("●⏺ "))
        if len(pergunta) == 4:
            break
    texto_pergunta = " ".join(pergunta)
    return {"pergunta": texto_pergunta, "opcoes": opcoes, "marcada": marcada,
            "assinatura": texto_pergunta + "|" + "|".join(opcoes)}
