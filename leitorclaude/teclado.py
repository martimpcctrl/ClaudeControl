"""Teclas mandadas para o Windows (a digitação por voz)."""
import ctypes
import ctypes.wintypes as wt

user32 = ctypes.windll.user32


def tecla_win_h():
    """Abre a digitação por voz do Windows (Win+H) onde estiver o foco."""
    class KI(ctypes.Structure):
        _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                    ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class MI(ctypes.Structure):
        _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD), ("dwFlags", wt.DWORD),
                    ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class U(ctypes.Union):
        _fields_ = [("ki", KI), ("mi", MI)]

    class INP(ctypes.Structure):
        _fields_ = [("type", wt.DWORD), ("u", U)]

    def k(vk, up):
        i = INP(type=1)
        i.u.ki = KI(vk, 0, 2 if up else 0, 0, 0)
        return i

    seq = [k(0x5B, False), k(0x48, False), k(0x48, True), k(0x5B, True)]
    arr = (INP * len(seq))(*seq)
    user32.SendInput(len(seq), arr, ctypes.sizeof(INP))
