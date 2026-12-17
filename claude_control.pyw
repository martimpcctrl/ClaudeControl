# Abre o Claude Control. O código fica na pasta claudecontrol.
import wx

from claudecontrol.atualizador import limpar_antigo
from claudecontrol.janela import ClaudeControl

if __name__ == "__main__":
    limpar_antigo()
    app = wx.App()
    ClaudeControl()
    app.MainLoop()
