"""Janelas de ajuda (F1) e de configurações (Ctrl+vírgula)."""
import wx

from .comandos import ATALHOS, COMANDOS
from .config import CONFIG_PADRAO
from .fala import falar


def dialogo_escolha(pai, pergunta, titulo, opcoes):
    """Lista de escolha do wx com o botão Cancelar em português (o wx deixava "Cancel")."""
    dlg = wx.SingleChoiceDialog(pai, pergunta, titulo, opcoes)
    botao = dlg.FindWindow(wx.ID_CANCEL)
    if botao:
        botao.SetLabel("Cancelar")
    return dlg


class DialogoAjuda(wx.Dialog):
    def __init__(self, pai):
        super().__init__(pai, title="Ajuda do Claude Control", size=(700, 560))
        p = wx.Panel(self)
        sz = wx.BoxSizer(wx.VERTICAL)
        texto_atalhos = "\r\n".join("%s: %s" % a for a in ATALHOS)
        secoes = []
        for sec in dict.fromkeys(c[0] for c in COMANDOS):
            secoes.append(sec + ":")
            for s, nome, cmd, expl, _ in COMANDOS:
                if s == sec:
                    secoes.append("  %s (%s): %s" % (nome, cmd, expl))
        texto_cmds = "\r\n".join(secoes)
        for rotulo, texto in (("Atalhos do Claude Control", texto_atalhos), ("Comandos do Claude (menu Comandos)", texto_cmds)):
            sz.Add(wx.StaticText(p, label=rotulo), 0, wx.LEFT | wx.TOP, 8)
            caixa = wx.TextCtrl(p, value=texto, style=wx.TE_MULTILINE | wx.TE_READONLY)
            caixa.SetName(rotulo)
            sz.Add(caixa, 1, wx.EXPAND | wx.ALL, 8)
        sz.Add(wx.Button(p, wx.ID_CANCEL, "Fechar"), 0, wx.ALIGN_RIGHT | wx.ALL, 8)
        p.SetSizer(sz)
        self.SetEscapeId(wx.ID_CANCEL)


class DialogoTexto(wx.Dialog):
    """Mostra um texto longo numa caixa só de leitura (termos, privacidade, aviso)."""

    def __init__(self, pai, titulo, texto, botao="Fechar"):
        super().__init__(pai, title=titulo, size=(700, 560))
        p = wx.Panel(self)
        sz = wx.BoxSizer(wx.VERTICAL)
        # O leitor de tela tira o nome da caixa do texto que vem antes dela (sem ele, dizia só "edição").
        sz.Add(wx.StaticText(p, label=titulo), 0, wx.LEFT | wx.TOP, 8)
        caixa = wx.TextCtrl(p, value=texto.replace("\r\n", "\n").replace("\n", "\r\n"),
                            style=wx.TE_MULTILINE | wx.TE_READONLY)
        caixa.SetName(titulo)
        sz.Add(caixa, 1, wx.EXPAND | wx.ALL, 8)
        sz.Add(wx.Button(p, wx.ID_OK, botao), 0, wx.ALIGN_RIGHT | wx.ALL, 8)
        p.SetSizer(sz)
        self.SetEscapeId(wx.ID_OK)
        caixa.SetFocus()


class DialogoConfig(wx.Dialog):
    CAIXAS = {
        "Geral": [
            ("esconder_claude", "Esconder a janela do Claude enquanto o Claude Control está aberto"),
            ("mostrar_ao_fechar", "Mostrar a janela do Claude de volta ao fechar o Claude Control"),
            ("procurar_atualizacao", "Procurar uma versão nova do Claude Control ao abrir"),
            ("perguntar_abrir", "Se não tiver nenhum Claude aberto, perguntar se quer abrir um ao iniciar"),
        ],
        "Leitura": [
            ("tirar_markdown", "Tirar asteriscos, crases e marcas de título das respostas"),
            ("mostrar_andamento", "Mostrar a resposta enquanto o Claude escreve"),
            ("ler_andamento", "Ler em voz alta o que for chegando enquanto o Claude escreve"),
            ("avisar_resposta", "Avisar quando a resposta ficar pronta"),
            ("falar_inicio_resposta", "Ao mostrar uma resposta, ler o começo dela em voz alta"),
        ],
        "Comandos": [
            ("ler_tela_apos_menu", "Mostrar a tela do Claude sozinho depois de comandos que abrem menus (como Ver o uso)"),
        ],
        "Voz": [
            ("voz_enviar_sozinho", "Depois de ditar (Ctrl+D), enviar sozinho quando você parar de falar por 3 segundos"),
        ],
        "Contas": [],
    }

    def __init__(self, pai, cfg):
        super().__init__(pai, title="Configurações do Claude Control", size=(680, 460))
        self.caixas = {}
        p = wx.Panel(self)
        sz = wx.BoxSizer(wx.VERTICAL)
        self.abas = wx.Notebook(p)
        for nome, itens in self.CAIXAS.items():
            pg = wx.Panel(self.abas)
            s2 = wx.BoxSizer(wx.VERTICAL)
            for chave, rotulo in itens:
                cb = wx.CheckBox(pg, label=rotulo)
                cb.SetValue(bool(cfg.get(chave)))
                self.caixas[chave] = cb
                s2.Add(cb, 0, wx.ALL, 8)
            if nome == "Voz":
                s2.Add(wx.StaticText(pg, label="Ditar usa a digitação por voz do próprio Windows (Win+H). "
                                                "A chamada (Ctrl+Shift+D) usa a voz do próprio Claude."), 0, wx.ALL, 8)
            if nome == "Contas":
                s2.Add(wx.StaticText(pg, label="A conta 1 é a do Claude que você já usa."), 0, wx.ALL, 8)
                self.conta2 = self._campo_pasta(pg, s2, "Pasta da conta 2 do Claude", cfg["conta2_pasta"],
                                                "Procurar a pasta da conta 2...")
                self.trabalho = self._campo_pasta(pg, s2, "Pasta onde o Claude novo abre", cfg["pasta_trabalho"],
                                                  "Procurar a pasta do Claude novo...")
            pg.SetSizer(s2)
            self.abas.AddPage(pg, nome)
        sz.Add(self.abas, 1, wx.EXPAND | wx.ALL, 8)
        botoes = wx.StdDialogButtonSizer()
        botoes.AddButton(wx.Button(p, wx.ID_OK, "OK"))
        botoes.AddButton(wx.Button(p, wx.ID_CANCEL, "Cancelar"))
        botoes.Realize()
        sz.Add(botoes, 0, wx.ALIGN_RIGHT | wx.ALL, 8)
        p.SetSizer(sz)
        self.Bind(wx.EVT_CHAR_HOOK, self._tecla)

    def _campo_pasta(self, pg, s2, rotulo, valor, rotulo_botao):
        s2.Add(wx.StaticText(pg, label=rotulo), 0, wx.LEFT | wx.TOP, 8)
        linha = wx.BoxSizer(wx.HORIZONTAL)
        campo = wx.TextCtrl(pg, value=valor)
        campo.SetName(rotulo)
        # O leitor de tela fala o texto do botão (o SetName não chega a ele): cada botão diz de qual pasta é.
        botao = wx.Button(pg, label=rotulo_botao)

        def procurar(e):
            dlg = wx.DirDialog(self, rotulo, campo.GetValue())
            if dlg.ShowModal() == wx.ID_OK:
                campo.SetValue(dlg.GetPath())
            dlg.Destroy()
            campo.SetFocus()

        botao.Bind(wx.EVT_BUTTON, procurar)
        linha.Add(campo, 1, wx.EXPAND | wx.RIGHT, 6)
        linha.Add(botao, 0)
        s2.Add(linha, 0, wx.EXPAND | wx.ALL, 8)
        return campo

    def _tecla(self, e):
        # Ctrl+Tab e Ctrl+Shift+Tab trocam de seção, de qualquer lugar.
        if e.GetKeyCode() == wx.WXK_TAB and e.ControlDown():
            n = self.abas.GetPageCount()
            passo = -1 if e.ShiftDown() else 1
            self.abas.SetSelection((self.abas.GetSelection() + passo) % n)
            falar(self.abas.GetPageText(self.abas.GetSelection()))
            return
        e.Skip()

    def valores(self):
        v = {k: cb.GetValue() for k, cb in self.caixas.items()}
        v["conta2_pasta"] = self.conta2.GetValue().strip() or CONFIG_PADRAO["conta2_pasta"]
        v["pasta_trabalho"] = self.trabalho.GetValue().strip() or CONFIG_PADRAO["pasta_trabalho"]
        return v
