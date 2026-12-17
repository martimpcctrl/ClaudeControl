"""Fala pelo leitor de tela (NVDA) ou pela voz do Windows."""
try:
    from accessible_output2.outputs.auto import Auto
    _voz = Auto()
except Exception:
    _voz = None


def falar(texto, interromper=True):
    if _voz is not None:
        try:
            _voz.output(texto, interrupt=interromper)
        except Exception:
            pass
