# Abre o Leitor do Claude. O código fica na pasta leitorclaude.
import wx

from leitorclaude.atualizador import limpar_antigo
from leitorclaude.janela import Leitor

if __name__ == "__main__":
    limpar_antigo()
    app = wx.App()
    Leitor()
    app.MainLoop()
