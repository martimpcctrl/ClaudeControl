"""Janela principal do Claude Control."""
import os
import shutil
import subprocess
import threading
import time
import winsound
from ctypes import wintypes as wt

import wx

from . import atualizador
from .comandos import COMANDOS
from .config import PASTA_CONFIG, carregar_config, salvar_config
from .console import (ENTER, ESC, SETA_BAIXO, SETA_CIMA, SHIFT_TAB, achar_escolha, trocar_marca, bloco_sendo_escrito, info_do_console,
                      ler_tela, limpar_titulo, mandar_teclas, pids_do_claude, resumo_do_uso, texto_do_painel,
                      titulo_do_console, user32)
from .conversas import (arquivos_recentes, conversa_do_processo, descrever_quando, ler_conversa, ler_conversa_toda, listar_conversas, limpar_markdown,
                        mapa_de_titulos, para_caixa, paragrafos_novos, tela_tem_texto_novo)
from . import legal
from .dialogos import DialogoAjuda, DialogoConfig, DialogoTexto, dialogo_escolha
from .fala import falar
from .teclado import tecla_win_h
from .versao import VERSAO


class ClaudeControl(wx.Frame):
    def __init__(self):
        super().__init__(None, title="Claude Control", size=(820, 640))
        self.cfg = carregar_config()
        self.pid = None
        self.conta = 1
        self.janela_claude = None
        self.escondida = False
        self.arquivo = None
        self.arquivo_limpo = None        # conversa deixada pelo Ctrl+N: não volta para ela
        self.nome_conversa = ""
        self.respostas = []
        self.indice = -1
        self.vendo_vivo = False       # a caixa mostra a resposta sendo escrita
        self.texto_vivo = ""
        self.falados = set()          # parágrafos já falados enquanto acompanha (não fala de novo)
        self.viu_trabalhando = False  # o Claude já esteve trabalhando desde o começo do acompanhamento
        self.esperando_desde = 0
        self.qtd_ao_enviar = 0
        self.mtime_visto = None          # última mudança da conversa que o Claude Control já olhou
        self.ditando = False
        self.chamada = False
        self.mudo = False
        self.escolha = None              # pergunta do Claude esperando você digitar o número
        self.escolha_respondida = ""     # a que você já respondeu (não avisa de novo enquanto some da tela)
        self.limpando = False            # /clear ainda sendo processado pelo Claude: segura o próximo envio
        self.pedido_pendente = None      # pedido digitado durante esse instante, mandado assim que ele passar
        self.timer_limpeza = None        # o fim desse instante (só um por vez)

        p = wx.Panel(self)
        sz = wx.BoxSizer(wx.VERTICAL)
        sz.Add(wx.StaticText(p, label="Resposta do Claude"), 0, wx.LEFT | wx.TOP, 6)
        # Caixa de edição comum do Windows (sem TE_RICH2): o leitor de tela a trata como as outras caixas de texto.
        self.caixa = wx.TextCtrl(p, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_PROCESS_ENTER)
        self.caixa.SetName("Resposta do Claude")
        sz.Add(self.caixa, 1, wx.EXPAND | wx.ALL, 6)
        sz.Add(wx.StaticText(p, label="Pedido para o Claude (Enter envia, Shift+Enter pula linha)"), 0, wx.LEFT, 6)
        # Várias linhas: colar um texto com quebras mantém as quebras, e Shift+Enter cria linha nova.
        # TE_PROCESS_ENTER: o Enter vai para o campo (sem ele, a janela pegava o Enter e o Windows dava o som de erro).
        self.campo = wx.TextCtrl(p, style=wx.TE_MULTILINE | wx.TE_PROCESS_ENTER, size=(-1, 90))
        self.campo.SetName("Pedido para o Claude")
        sz.Add(self.campo, 0, wx.EXPAND | wx.ALL, 6)
        p.SetSizer(sz)
        self.CreateStatusBar()
        self.campo.Bind(wx.EVT_KEY_DOWN, self._tecla_no_campo)
        self.caixa.Bind(wx.EVT_KEY_DOWN, self._tecla_na_caixa)
        self.caixa.Bind(wx.EVT_CHAR, self._letra_na_caixa)
        self.Bind(wx.EVT_ACTIVATE, self._ao_ativar)
        self.campo.Bind(wx.EVT_TEXT, self._texto_mudou)

        self.timer = wx.Timer(self)          # acompanha a resposta (só depois de um envio)
        self.Bind(wx.EVT_TIMER, self._ao_timer, self.timer)
        self.timer_voz = wx.Timer(self)      # espera você parar de ditar
        self.timer_pergunta = wx.Timer(self)  # vê se o Claude fez uma pergunta, mesmo sem você ter enviado nada
        self.Bind(wx.EVT_TIMER, self._ao_timer_pergunta, self.timer_pergunta)
        self.timer_pergunta.Start(2000)
        self.Bind(wx.EVT_TIMER, self._ao_timer_voz, self.timer_voz)
        self.Bind(wx.EVT_CLOSE, self._ao_fechar)

        self._montar_menu()
        self.Centre()
        self.Show()
        self.campo.SetFocus()
        wx.CallAfter(self._devolver_janela_antiga)
        wx.CallAfter(self.conectar, True, True)
        if not self.cfg.get("aviso_visto"):
            wx.CallAfter(self._aviso_primeira_vez)
        if self.cfg["procurar_atualizacao"] and atualizador.compilado():
            wx.CallLater(3000, self.procurar_atualizacao, False)

    # ----- menu -----

    def _item(self, menu, rotulo, acao):
        it = menu.Append(wx.ID_ANY, rotulo)
        self.Bind(wx.EVT_MENU, acao, it)

    def _montar_menu(self):
        barra = wx.MenuBar()

        m = wx.Menu()
        self._item(m, "&Atualizar\tF5", lambda e: self.atualizar())
        self._item(m, "Resposta a&nterior\tCtrl+Up", lambda e: self.mover(-1))
        self._item(m, "&Próxima resposta\tCtrl+Down", lambda e: self.mover(1))
        self._item(m, "Ú&ltima resposta\tCtrl+End", lambda e: self.ir_ultima())
        self._item(m, "&Copiar a resposta inteira\tCtrl+Shift+C", lambda e: self.copiar())
        m.AppendSeparator()
        self._item(m, "Ir para a &resposta\tCtrl+R", lambda e: self._focar(self.caixa, "Resposta."))
        self._item(m, "Ir para o campo de p&edido\tCtrl+E", lambda e: self._focar(self.campo, "Pedido."))
        self._item(m, "&Falar por voz\tCtrl+D", lambda e: self.ditar())
        self._item(m, "C&hamada com o Claude\tCtrl+Shift+D", lambda e: self.alternar_chamada())
        self._item(m, "&Microfone mudo na chamada\tCtrl+Shift+M", lambda e: self.alternar_mudo())
        m.AppendSeparator()
        self._item(m, "C&onfigurações\tCtrl+,", lambda e: self.configurar())
        self._item(m, "&Sair\tAlt+F4", lambda e: self.Close())
        barra.Append(m, "&Respostas")

        mc = wx.Menu()
        for sec in dict.fromkeys(c[0] for c in COMANDOS):
            sub = wx.Menu()
            for s, nome, cmd, _, menu in COMANDOS:
                if s == sec:
                    self._item(sub, nome, lambda e, c=cmd, n=nome, mm=menu: self.mandar(c, n, mm))
            mc.AppendSubMenu(sub, sec)
        barra.Append(mc, "&Comandos")

        mt = wx.Menu()
        self._item(mt, "&Ler a tela do Claude\tCtrl+L", lambda e: self.mostrar_tela())
        # Nada de Alt aqui: Alt+Up, Alt+Down e Alt+Enter brigavam com a navegação do próprio menu do Windows
        # (Alt é a tecla que abre o menu, então Alt+seta ia direto para o item em vez de deixar a seta navegar
        # entre as categorias com Alt sozinho).
        self._item(mt, "Opção &acima\tCtrl+Shift+Up", lambda e: self.tecla_menu(SETA_CIMA))
        self._item(mt, "Opção a&baixo\tCtrl+Shift+Down", lambda e: self.tecla_menu(SETA_BAIXO))
        self._item(mt, "&Confirmar (Enter)\tCtrl+Shift+Enter", lambda e: self.tecla_menu(ENTER))
        self._item(mt, "&Fechar ou interromper (Esc)\tShift+Esc", lambda e: self.esc())
        self._item(mt, "Trocar o &modo do Claude\tAlt+M", lambda e: self.tecla_menu(SHIFT_TAB))
        barra.Append(mt, "&Tela do Claude")

        mj = wx.Menu()
        self._item(mj, "&Nova conversa\tCtrl+N", lambda e: self.nova_conversa())
        self._item(mj, "Nova conversa em outra &pasta...\tCtrl+O", lambda e: self.abrir_em_outra_pasta())
        self._item(mj, "Continuar uma conversa &antiga...\tCtrl+Shift+O", lambda e: self.conversa_antiga())
        self._item(mj, "&Mostrar ou esconder a janela do Claude\tCtrl+J", lambda e: self.alternar_janela())
        self._item(mj, "P&rocurar o Claude de novo", lambda e: self.conectar(True))
        self._item(mj, "&Escolher outro Claude aberto...", lambda e: self.escolher_claude())
        mj.AppendSeparator()
        self._item(mj, "Abrir um Claude novo com a conta &1\tCtrl+1", lambda e: self.abrir_claude(1))
        self._item(mj, "Abrir um Claude novo com a conta &2\tCtrl+2", lambda e: self.abrir_claude(2))
        self._item(mj, "Abrir um Claude novo com a conta 1 em &outra pasta...\tCtrl+Shift+1",
                   lambda e: self.abrir_em_outra_pasta(1))
        self._item(mj, "Abrir um Claude novo com a conta 2 em o&utra pasta...\tCtrl+Shift+2",
                   lambda e: self.abrir_em_outra_pasta(2))
        barra.Append(mj, "C&onversa")

        ma = wx.Menu()
        self._item(ma, "&Ajuda\tF1", lambda e: self.ajuda())
        self._item(ma, "&Procurar atualização", lambda e: self.procurar_atualizacao(True))
        ma.AppendSeparator()
        self._item(ma, "&Termos de uso", lambda e: self._mostrar_texto("Termos de uso", legal.ler("termos-de-uso")))
        self._item(ma, "Política de pri&vacidade",
                   lambda e: self._mostrar_texto("Política de privacidade", legal.ler("privacidade")))
        self._item(ma, "&Sobre", lambda e: self._mostrar_texto(
            "Sobre o Claude Control", "Claude Control, versão " + VERSAO + ".\n\n" + legal.AVISO_NAO_OFICIAL +
            "\n\nPágina do projeto: https://github.com/martimpcctrl/ClaudeControl"))
        barra.Append(ma, "A&juda")
        self.SetMenuBar(barra)

    def _focar(self, ctrl, aviso):
        ctrl.SetFocus()
        falar(aviso)

    # ----- achar, abrir e esconder o Claude -----

    def _arquivo_do_titulo(self, titulo, mapa=None, pid=None):
        # O jeito certo: o Claude Code diz qual conversa cada processo usa. O título é só para Claude antigo.
        achado = conversa_do_processo(self.cfg, pid) if pid else None
        if achado:
            return achado
        mapa = mapa if mapa is not None else mapa_de_titulos(self.cfg)
        achado = mapa.get(limpar_titulo(titulo))
        if achado:
            return achado
        recentes = arquivos_recentes(self.cfg)
        return recentes[0] if recentes else (None, 1)

    def _claudes(self):
        """[(pid, nome, janela, arquivo, conta)] de cada Claude aberto."""
        mapa = mapa_de_titulos(self.cfg)
        achados = []
        for pid in pids_do_claude():
            titulo, janela = info_do_console(pid)
            if titulo is None:
                continue
            arq, conta = self._arquivo_do_titulo(titulo, mapa, pid)
            achados.append((pid, limpar_titulo(titulo) or "Claude", janela, arq, conta))
        return achados

    def conectar(self, anunciar, inicio=False):
        achados = self._claudes()
        if not achados:
            self.pid = None
            self.arquivo = None
            self.respostas = []
            self.caixa.SetValue("")
            self.SetStatusText("Nenhum Claude aberto.")
            if inicio and self.cfg["perguntar_abrir"]:
                self.perguntar_abrir()
            else:
                falar("Nenhum Claude aberto. Use o menu Conversa para abrir um, com a conta 1 ou a 2.")
            return
        if len(achados) > 1:
            self.escolher_claude(achados)
            return
        self._usar(*achados[0])
        self.atualizar(anunciar_conversa=anunciar)

    def escolher_claude(self, achados=None):
        if achados is None:
            achados = self._claudes()
        if not achados:
            self.conectar(True)
            return
        nomes = ["%s (conta %d)" % (a[1], a[4]) for a in achados]
        dlg = dialogo_escolha(self, "Qual Claude você quer usar?", "Escolher Claude", nomes)
        if dlg.ShowModal() == wx.ID_OK:
            self._usar(*achados[dlg.GetSelection()])
            self.atualizar(anunciar_conversa=True)
        else:
            falar("Cancelado.")
        dlg.Destroy()

    def _usar(self, pid, nome, janela, arq, conta):
        if self.janela_claude and self.janela_claude != janela and self.escondida:
            self._mostrar_janela(True)
        self.pid, self.nome_conversa, self.janela_claude, self.arquivo, self.conta = pid, nome, janela, arq, conta
        self.SetTitle("Claude Control - %s (conta %d)" % (nome, conta))
        if self.cfg["esconder_claude"]:
            self._mostrar_janela(False)

    def _rever_arquivo(self):
        # Conversa nova só ganha arquivo depois do primeiro pedido, e o /clear troca de arquivo: procura de novo.
        if not self.pid:
            return
        pela_sessao = conversa_do_processo(self.cfg, self.pid)
        if pela_sessao or self.arquivo:
            arq, conta = pela_sessao or (None, self.conta)
            if arq and arq != self.arquivo and arq != self.arquivo_limpo:
                self.arquivo, self.conta = arq, conta
                self.nome_conversa = limpar_titulo(titulo_do_console(self.pid) or "") or self.nome_conversa
                self.SetTitle("Claude Control - %s (conta %d)" % (self.nome_conversa, conta))
            return
        titulo = titulo_do_console(self.pid)
        if titulo:
            arq, conta = self._arquivo_do_titulo(titulo)
            if arq and arq != self.arquivo:
                self.arquivo, self.conta = arq, conta
                self.nome_conversa = limpar_titulo(titulo)
                self.SetTitle("Claude Control - %s (conta %d)" % (self.nome_conversa, conta))

    def perguntar_abrir(self):
        """Ao abrir o Claude Control sem nenhum Claude aberto: oferece abrir um, sem precisar do terminal."""
        pasta = self.cfg["pasta_trabalho"]
        opcoes = [("Conta 1, na pasta %s" % pasta, 1, False),
                  ("Conta 2, na pasta %s" % pasta, 2, False),
                  ("Conta 1, escolher outra pasta...", 1, True),
                  ("Conta 2, escolher outra pasta...", 2, True),
                  ("Continuar uma conversa antiga...", 0, False)]
        dlg = dialogo_escolha(self, "Nenhum Claude aberto. Quer abrir um agora?", "Abrir o Claude",
                                    [o[0] for o in opcoes])
        escolheu = dlg.ShowModal() == wx.ID_OK
        _, conta, outra = opcoes[dlg.GetSelection()]
        dlg.Destroy()
        if not escolheu:
            falar("Nenhum Claude aberto. Use o menu Conversa para abrir um, com a conta 1 ou a 2.")
        elif conta == 0:
            self.conversa_antiga()
        elif outra:
            self.abrir_em_outra_pasta(conta)
        else:
            self.abrir_claude(conta)

    def abrir_em_outra_pasta(self, conta=None):
        """Abre um Claude novo na pasta escolhida. Sem conta (Ctrl+O), pergunta se é a conta 1 ou a 2."""
        rotulo = "Pasta onde o Claude vai trabalhar" + (" (conta %d)" % conta if conta else "")
        dlg = wx.DirDialog(self, rotulo, self.cfg["pasta_trabalho"])
        pasta = dlg.GetPath() if dlg.ShowModal() == wx.ID_OK else None
        dlg.Destroy()
        if not pasta:
            falar("Cancelado.")
            return
        if conta is None:
            dlg = dialogo_escolha(self, "Com qual conta?", "Conta do Claude", ["Conta 1", "Conta 2"])
            dlg.SetSelection(1 if self.conta == 2 else 0)
            conta = dlg.GetSelection() + 1 if dlg.ShowModal() == wx.ID_OK else None
            dlg.Destroy()
            if conta is None:
                falar("Cancelado.")
                return
        self.abrir_claude(conta, pasta)

    def conversa_antiga(self):
        """Lista as conversas dos últimos 30 dias e abre um Claude novo continuando a escolhida (claude --resume)."""
        wx.BeginBusyCursor()
        try:
            conversas = listar_conversas(self.cfg)
        finally:
            wx.EndBusyCursor()
        if not conversas:
            falar("Não achei nenhuma conversa dos últimos 30 dias.")
            return
        nomes = ["%s. %s, pasta %s (conta %d)" % (c["titulo"], descrever_quando(c["quando"]),
                                                   os.path.basename(c["pasta"]) or c["pasta"] or "?", c["conta"])
                 for c in conversas]
        dlg = dialogo_escolha(self, "Qual conversa você quer continuar? A mais nova vem primeiro.",
                                    "Continuar uma conversa antiga", nomes)
        escolhida = conversas[dlg.GetSelection()] if dlg.ShowModal() == wx.ID_OK else None
        dlg.Destroy()
        if not escolhida:
            falar("Cancelado.")
            return
        pasta = escolhida["pasta"]
        if not os.path.isdir(pasta):
            falar("A pasta dessa conversa não existe mais: %s." % (pasta or "desconhecida"))
            return
        self.abrir_claude(escolhida["conta"], pasta, retomar=escolhida["sessao"])

    def abrir_claude(self, conta, pasta=None, retomar=None):
        pasta = pasta or self.cfg["pasta_trabalho"]
        if not os.path.isdir(pasta):
            falar("A pasta onde o Claude abre não existe. Arrume nas configurações, seção Contas.")
            return
        os.makedirs(PASTA_CONFIG, exist_ok=True)
        lancador = os.path.join(PASTA_CONFIG, "abrir_conta%d.cmd" % conta)
        linhas = ["@echo off", 'cd /d "%s"' % pasta]
        if conta == 2:
            os.makedirs(self.cfg["conta2_pasta"], exist_ok=True)
            linhas.append('set "CLAUDE_CONFIG_DIR=%s"' % self.cfg["conta2_pasta"])
        linhas.append("claude --resume %s" % retomar if retomar else "claude")
        with open(lancador, "w", encoding="mbcs") as f:
            f.write("\r\n".join(linhas) + "\r\n")
        try:
            if shutil.which("wt.exe"):
                subprocess.Popen(["wt.exe", "-w", "new", "cmd", "/k", lancador])
            else:
                subprocess.Popen(["cmd", "/k", lancador], creationflags=subprocess.CREATE_NEW_CONSOLE)
        except OSError as erro:
            falar("Não consegui abrir o Claude: %s" % erro)
            return
        falar(("Abrindo a conversa antiga" if retomar else "Abrindo o Claude") +
              " com a conta %d na pasta %s. Espere uns segundos." % (conta, os.path.basename(pasta) or pasta) +
              (" Se for a primeira vez, ele pede para entrar na conta: use Ctrl+L para ler a tela." if conta == 2 else ""))
        antes = set(pids_do_claude())
        wx.CallLater(6000, self._depois_de_abrir, antes, conta, bool(retomar))

    def _depois_de_abrir(self, antes, conta, retomada=False):
        novos = [p for p in pids_do_claude() if p not in antes]
        if not novos:
            falar("O Claude ainda não abriu. Use o menu Conversa, Procurar o Claude de novo.")
            return
        pid = novos[0]
        titulo, janela = info_do_console(pid)
        recentes = [a for a in arquivos_recentes(self.cfg) if a[1] == conta]
        self._usar(pid, limpar_titulo(titulo) or "Claude", janela, recentes[0][0] if recentes else None, conta)
        self.respostas = []
        self.caixa.SetValue("")
        self.arquivo = None   # conversa nova: o arquivo aparece depois do primeiro pedido
        if retomada:
            self.arquivo_limpo = None
            self._rever_arquivo()   # pega o arquivo da conversa continuada, pelo processo do Claude
            if self.arquivo:
                falar("Conversa antiga aberta.")
                self.atualizar(anunciar_conversa=True)
                return
        falar("Claude da conta %d pronto." % conta)

    def nova_conversa(self):
        """Começa uma conversa nova no Claude aberto (/clear). Sem nenhum Claude aberto, abre um."""
        if not (self.pid and self.pid in pids_do_claude()):
            self.conectar(False)
        if not self.pid:
            self.abrir_claude(self.conta or 1)
            return
        if not mandar_teclas(self.pid, "/clear"):
            falar("Não consegui falar com o Claude.")
            return
        time.sleep(0.3)
        mandar_teclas(self.pid, teclas=[ENTER])
        self.timer.Stop()
        self.escolha = None
        self.respostas = []
        self.indice = -1
        self.vendo_vivo = False
        self.texto_vivo = ""
        self.arquivo_limpo = self.arquivo
        self.arquivo = None   # o arquivo da conversa nova aparece depois do primeiro pedido
        self.caixa.SetValue("")
        self.SetStatusText("Conversa nova")
        self.campo.SetValue("")
        self.campo.SetFocus()
        # O Claude ainda está processando o /clear por um instante: um pedido enviado rápido demais (leitor de
        # tela, ditado) podia chegar no console durante essa transição e se perder, sem nenhum aviso de erro.
        # Por isso o envio real fica seguro por um instante (sem atrasar a fala nem travar o campo).
        self.limpando = True
        self.pedido_pendente = None
        if self.timer_limpeza:
            self.timer_limpeza.Stop()    # Ctrl+N de novo: o tempo do anterior não pode liberar o envio antes da hora
        self.timer_limpeza = wx.CallLater(900, self._fim_da_limpeza)
        falar("Conversa nova. Pode fazer o pedido.")

    def _fim_da_limpeza(self):
        if not self:
            return   # a janela fechou nesse meio tempo
        self.limpando = False
        if self.pedido_pendente is not None:
            texto, self.pedido_pendente = self.pedido_pendente, None
            if not self.mandar(texto, "pedido"):
                # Não foi: o pedido volta para o campo, antes do que você já tiver digitado depois dele.
                depois = self.campo.GetValue()
                self.campo.SetValue(texto + "\n" + depois if depois else texto)
                self.campo.SetInsertionPointEnd()

    def _mostrar_janela(self, mostrar):
        if not self.janela_claude or not user32.IsWindow(self.janela_claude):
            return False
        if mostrar:
            # SW_SHOWNA: mostra sem ativar. Com SW_SHOW a janela do Claude roubava o foco por um instante e o NVDA
            # anunciava a troca de janela por cima do aviso. Depois ela vai para trás do Claude Control.
            user32.ShowWindow(self.janela_claude, 8)
            user32.SetWindowPos(wt.HWND(self.janela_claude), wt.HWND(self.GetHandle()), 0, 0, 0, 0,
                                0x0001 | 0x0002 | 0x0010)  # SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE
        else:
            user32.ShowWindow(self.janela_claude, 0)  # SW_HIDE
        self.escondida = not mostrar
        self.cfg["janela_escondida"] = 0 if mostrar else int(self.janela_claude)
        salvar_config(self.cfg)
        return True

    def _devolver_janela_antiga(self):
        # Se o app fechou sem devolver (travou), a janela escondida volta agora.
        antiga = self.cfg.get("janela_escondida") or 0
        if antiga and user32.IsWindow(antiga) and not user32.IsWindowVisible(antiga):
            user32.ShowWindow(antiga, 5)
        self.cfg["janela_escondida"] = 0
        salvar_config(self.cfg)

    def alternar_janela(self):
        if not self._mostrar_janela(self.escondida):
            falar("Não achei a janela do Claude.")
            return
        if not self.escondida:
            self.Raise()
        # Fala um pouco depois: o que o NVDA anuncia ao mostrar ou esconder a janela não corta mais o aviso.
        aviso = ("Janela do Claude escondida." if self.escondida
                 else "Janela do Claude visível. Ela fica atrás do Claude Control.")
        wx.CallLater(350, falar, aviso)

    def _ao_fechar(self, e):
        for t in (self.timer, self.timer_voz, self.timer_pergunta):
            t.Stop()
        if self.escondida and self.cfg["mostrar_ao_fechar"]:
            self._mostrar_janela(True)
        e.Skip()

    # ----- ler -----

    def atualizar(self, anunciar_conversa=False, silencioso=False):
        self._rever_arquivo()
        if not self.arquivo:
            if not self.pid:
                self.conectar(True)
            elif not silencioso:
                falar("Conversa nova, ainda sem resposta.")
            return
        antes = len(self.respostas)
        brutas, terminou, _ = ler_conversa(self.arquivo)
        self.respostas = [para_caixa(limpar_markdown(r) if self.cfg["tirar_markdown"] else r) for r in brutas]
        if not terminou:
            # O Claude está trabalhando: mostra o que ele está fazendo agora (antes, com o acompanhamento já ligado,
            # o F5 voltava para a resposta antiga e a caixa parava de se atualizar).
            if not self.timer.IsRunning():
                self._comecar_a_acompanhar(len(brutas))
            elif self.cfg["mostrar_andamento"]:
                self.vendo_vivo = True
                self.texto_vivo = ""
                self.SetStatusText("Claude escrevendo...")
                self._ao_timer(None)
            if not silencioso:
                falar("O Claude ainda está trabalhando.")
            return
        if self.timer.IsRunning() and self.viu_trabalhando:
            self.timer.Stop()   # o Claude já parou: o F5 mostra a resposta e encerra o acompanhamento
        if not self.respostas:
            self.caixa.SetValue("")
            self.SetStatusText("Ainda não tem resposta nesta conversa.")
            if not silencioso:
                falar("Ainda não tem resposta nesta conversa.")
            return
        self.vendo_vivo = False
        self.indice = len(self.respostas) - 1
        self._mostrar(falar_numero=False)
        if silencioso:
            return
        if anunciar_conversa:
            aviso = "Conversa " + self.nome_conversa + ". "
        elif len(self.respostas) > antes:
            aviso = "Resposta nova. "
        else:
            aviso = "Nada novo. "
        self._falar_resposta(aviso)

    def _falar_resposta(self, prefixo):
        aviso = prefixo + "Resposta %d de %d." % (self.indice + 1, len(self.respostas))
        if self.cfg["falar_inicio_resposta"]:
            aviso += " " + self.respostas[self.indice][:300]
        falar(aviso)

    def _mostrar(self, falar_numero=True):
        self.caixa.SetValue(self.respostas[self.indice])
        self.caixa.SetInsertionPoint(0)
        self.caixa.ShowPosition(0)
        self.SetStatusText("Resposta %d de %d" % (self.indice + 1, len(self.respostas)))
        if falar_numero:
            self._falar_resposta("")

    def mover(self, passo):
        if not self.respostas:
            falar("Nenhuma resposta.")
            return
        base = len(self.respostas) if self.vendo_vivo else self.indice
        novo = base + passo
        if novo < 0:
            falar("Esta é a primeira.")
        elif novo >= len(self.respostas):
            if self.timer.IsRunning() and not self.vendo_vivo:
                self.ir_ultima()
            else:
                falar("Esta é a última. Aperte F5 para ver se chegou outra.")
        else:
            self.vendo_vivo = False
            self.indice = novo
            self._mostrar()

    def ir_ultima(self):
        if self.timer.IsRunning():
            self.vendo_vivo = True
            self.texto_vivo = ""
            self._ao_timer(None)
            falar("Resposta sendo escrita.")
        elif self.respostas:
            self.indice = len(self.respostas) - 1
            self._mostrar()

    def copiar(self):
        texto = self.caixa.GetValue() if self.vendo_vivo else (self.respostas[self.indice] if self.respostas else "")
        if not texto:
            falar("Nenhuma resposta.")
            return
        if wx.TheClipboard.Open():
            wx.TheClipboard.SetData(wx.TextDataObject(texto))
            wx.TheClipboard.Close()
            falar("Resposta copiada.")

    # ----- acompanhar a resposta enquanto é escrita -----

    def _comecar_a_acompanhar(self, qtd):
        self.qtd_ao_enviar = qtd
        self.esperando_desde = time.time()
        self.texto_vivo = ""
        self.falados = set()
        self.viu_trabalhando = False
        self.vendo_vivo = self.cfg["mostrar_andamento"]
        if self.vendo_vivo:
            self.caixa.SetValue("")
            self.SetStatusText("Claude escrevendo...")
        self.timer.Start(1000)

    def _ao_timer(self, e):
        # Só roda depois de um envio (ou se o Claude já estava trabalhando) e para quando a resposta fica pronta.
        if time.time() - self.esperando_desde > 3 * 3600:
            self.timer.Stop()
            return
        self._rever_arquivo()
        if not self.arquivo:
            return
        brutas, terminou, andamento, todos = ler_conversa_toda(self.arquivo)
        if not terminou:
            self.viu_trabalhando = True
        nova = len(brutas) > self.qtd_ao_enviar
        # Para quando chega a resposta, e também quando o Claude parou sem resposta nova (Esc, ou terminou só com
        # ferramentas). Antes ficava acompanhando por horas, preso no último texto da tela, que podia ser antigo.
        if terminou and (nova or self.viu_trabalhando or time.time() - self.esperando_desde > 120):
            self.timer.Stop()
            self.mtime_visto = None   # a vigia olha a conversa de novo: o Claude pode voltar a trabalhar
            self.respostas = [para_caixa(limpar_markdown(r) if self.cfg["tirar_markdown"] else r) for r in brutas]
            self.indice = len(self.respostas) - 1
            if self.vendo_vivo:
                self.vendo_vivo = False
                if self.respostas:
                    self._mostrar(falar_numero=False)
                else:
                    self.caixa.SetValue("")
                    self.SetStatusText("Ainda não tem resposta nesta conversa.")
            if self.cfg["avisar_resposta"] and not self.chamada:
                if nova:
                    self._falar_resposta("Resposta pronta. ")
                elif self.viu_trabalhando:
                    falar("O Claude parou, sem resposta nova.", interromper=False)
            return
        linhas = ler_tela(self.pid) if self.pid else None
        escolha = achar_escolha(linhas)
        if escolha and escolha["assinatura"] != self.escolha_respondida:
            if not self.escolha or self.escolha["assinatura"] != escolha["assinatura"]:
                self._anunciar_escolha(escolha)
            else:
                self.escolha["marcada"] = escolha["marcada"]
            return
        self.escolha = None
        if not escolha:
            self.escolha_respondida = ""
        if not self.vendo_vivo:
            return
        partes = [limpar_markdown(t) if self.cfg["tirar_markdown"] else t for t in andamento]
        tela = bloco_sendo_escrito(linhas)
        # O terminal do Claude às vezes mostra de novo mensagens antigas enquanto ele trabalha: o bloco da tela só
        # entra se não é nada que o Claude já escreveu na conversa (antes só comparava com a última resposta).
        if tela and tela_tem_texto_novo(tela, partes + andamento + todos + brutas):
            partes.append(tela)
        self._por_texto_vivo("\n\n".join(partes))

    def _vigiar_conversa(self):
        """Sem nenhum envio pelo Claude Control, o Claude também pode trabalhar: depois de uma tarefa em segundo
        plano, na chamada de voz ou com um pedido digitado direto nele. Antes a caixa ficava na resposta antiga;
        agora, se a conversa mudou, o Claude Control começa a acompanhar ou mostra a resposta nova."""
        self._rever_arquivo()
        if not self.arquivo:
            return False
        try:
            mtime = os.path.getmtime(self.arquivo)
        except OSError:
            return False
        if mtime == self.mtime_visto:
            return False
        self.mtime_visto = mtime
        brutas, terminou, _ = ler_conversa(self.arquivo)
        if not terminou:
            self._comecar_a_acompanhar(len(brutas))
            if not self.chamada:
                falar("O Claude está escrevendo.", interromper=False)
            return True
        if len(brutas) > len(self.respostas):
            self.atualizar(silencioso=self.chamada)
            return True
        return False

    # ----- perguntas do Claude (escolha pelo número) -----

    def _anunciar_escolha(self, escolha):
        self.escolha = escolha
        numeradas = ["%d. %s" % (i + 1, o) for i, o in enumerate(escolha["opcoes"])]
        self.caixa.SetValue(para_caixa("Pergunta do Claude:\n" + escolha["pergunta"] + "\n\n" + "\n".join(numeradas) +
                                       "\n\nDigite o número no campo de pedido: escolhe na hora, sem Enter. Shift+Esc cancela."))
        self.caixa.SetInsertionPoint(0)
        self.texto_vivo = ""
        self.SetStatusText("O Claude está esperando a sua escolha")
        winsound.MessageBeep(winsound.MB_ICONASTERISK)
        self.campo.SetValue("")
        self.campo.SetFocus()
        falar("Pergunta do Claude: " + escolha["pergunta"] + ". Opções: " +
              " ".join("%d, %s." % (i + 1, o) for i, o in enumerate(escolha["opcoes"])) +
              " Digite o número.")

    def _responder_escolha(self, texto):
        escolha = self.escolha
        n = int(texto) if texto.isdigit() else 0
        if not 1 <= n <= len(escolha["opcoes"]):
            falar("Digite um número de 1 a %d e aperte Enter. Shift+Esc cancela a pergunta." % len(escolha["opcoes"]))
            return
        passos = n - 1 - escolha["marcada"]
        setas = [SETA_BAIXO] * passos if passos > 0 else [SETA_CIMA] * (-passos)
        if setas and not mandar_teclas(self.pid, teclas=setas):
            falar("Não consegui falar com o Claude.")
            return
        time.sleep(0.3)
        mandar_teclas(self.pid, teclas=[ENTER])
        self.escolha_respondida = escolha["assinatura"]
        self.escolha = None
        self.campo.SetValue("")
        if not self.timer.IsRunning():
            self._comecar_a_acompanhar(len(ler_conversa(self.arquivo)[0]) if self.arquivo else 0)
        self.SetStatusText("Claude escrevendo...")
        if self.vendo_vivo:
            self.caixa.SetValue("")
        falar("Escolhido: %d, %s." % (n, escolha["opcoes"][n - 1]))

    def _por_texto_vivo(self, texto):
        texto = para_caixa(texto)
        if texto == self.texto_vivo:
            return
        pos = self.caixa.GetInsertionPoint()
        if texto.startswith(self.texto_vivo) and self.texto_vivo:
            novo = texto[len(self.texto_vivo):]
            self.caixa.AppendText(novo)
        else:
            novo = texto
            self.caixa.SetValue(texto)
        self.caixa.SetInsertionPoint(min(pos, self.caixa.GetLastPosition()))
        self.texto_vivo = texto
        # Fala só os parágrafos que ainda não falou: quando a caixa é refeita, não repete tudo desde o começo.
        falta = paragrafos_novos(novo, self.falados)
        if self.cfg["ler_andamento"] and falta and not self.chamada:
            falar("\n\n".join(falta), interromper=False)

    # ----- tela do Claude (menus dele) -----

    def mostrar_tela(self, falar_opcao=False):
        if not self._tem_claude():
            return
        linhas = ler_tela(self.pid)
        if linhas is None:
            falar("Não consegui ler a tela do Claude.")
            return
        self.vendo_vivo = False
        self.caixa.SetValue("\r\n".join(linhas))
        self.caixa.SetInsertionPoint(0)
        self.SetStatusText("Tela do Claude")
        escolhida = next((l.strip() for l in trocar_marca(linhas) if "❯" in l), "").replace("❯", "").strip()
        if falar_opcao:
            falar(escolhida or "Tela do Claude atualizada.")
        else:
            falar("Tela do Claude." + (" Escolhida: " + escolhida if escolhida else ""))
            self.caixa.SetFocus()

    def mostrar_painel(self, nome, tentativa=1):
        """Depois do /usage ou do /status: lê o painel na tela do Claude, mostra limpo na caixa de resposta,
        fala o resumo e fecha o painel (Esc), para o Claude ficar pronto para o próximo pedido."""
        if not self._tem_claude():
            return
        texto = texto_do_painel(ler_tela(self.pid))
        if not texto:
            if tentativa < 3:   # o painel pode demorar a abrir
                wx.CallLater(1500, self.mostrar_painel, nome, tentativa + 1)
            else:
                self.mostrar_tela()   # não reconheci o painel: mostra a tela como está
            return
        mandar_teclas(self.pid, teclas=[ESC])
        self.vendo_vivo = False
        self.caixa.SetValue(para_caixa(nome + "\n\n" + texto))
        self.caixa.SetInsertionPoint(0)
        self.SetStatusText(nome)
        self.caixa.SetFocus()
        resumo = resumo_do_uso(texto)
        falar(nome + ". " + (resumo or "Está na caixa de resposta."))

    def tecla_menu(self, tecla, aviso=None):
        if not self._tem_claude():
            return
        if not mandar_teclas(self.pid, teclas=[tecla]):
            falar("Não consegui falar com o Claude.")
            return
        if aviso:
            falar(aviso)
        wx.CallLater(400, self.mostrar_tela, aviso is None)

    def esc(self):
        if self.escolha:
            if mandar_teclas(self.pid, teclas=[ESC]):
                self.escolha_respondida = self.escolha["assinatura"]
                self.escolha = None
                if self.vendo_vivo:
                    self.caixa.SetValue("")
                falar("Pergunta cancelada.")
            return
        if self.chamada:
            self.alternar_chamada()
            return
        self.tecla_menu(ESC, "Esc enviado.")

    # ----- mandar -----

    def _tem_claude(self):
        if self.pid and self.pid in pids_do_claude():
            return True
        self.conectar(False)
        return bool(self.pid)

    def _texto_mudou(self, e):
        # Numa pergunta do Claude, o número escolhe na hora, como no próprio Claude (até 9 opções).
        e.Skip()
        texto = self.campo.GetValue().strip()
        if self.escolha and len(self.escolha["opcoes"]) <= 9 and len(texto) == 1 and texto.isdigit():
            wx.CallAfter(self._enter_no_campo, None)

    def _ao_timer_pergunta(self, e):
        # Enquanto acompanha uma resposta, o outro timer já cuida das perguntas.
        if self.timer.IsRunning() or not self.pid or self.ditando:
            return
        if self._vigiar_conversa():
            return
        linhas = ler_tela(self.pid)
        if linhas is None:
            return
        escolha = achar_escolha(linhas)
        if not escolha:
            self.escolha = None
            self.escolha_respondida = ""
            return
        if escolha["assinatura"] == self.escolha_respondida:
            return
        if not self.escolha or self.escolha["assinatura"] != escolha["assinatura"]:
            self._anunciar_escolha(escolha)
        else:
            self.escolha["marcada"] = escolha["marcada"]

    def _tecla_na_caixa(self, e):
        # Enter na caixa de resposta (só leitura) não faz nada: sem isto o Windows dava o som de erro.
        if e.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            return
        e.Skip()

    def _letra_na_caixa(self, e):
        # A caixa de resposta é só de leitura: a letra é ignorada, sem o som de erro e sem tirar você da caixa.
        # (Antes a letra ia para o campo de pedido, e a caixa não parecia uma caixa de leitura.)
        codigo = e.GetUnicodeKey()
        if codigo >= 32 and not (e.ControlDown() or e.AltDown()):
            return
        e.Skip()

    def _ao_ativar(self, e):
        # Ao voltar para o Claude Control (Alt+Tab, ou depois de uma janelinha), o foco às vezes ficava na janela,
        # sem nenhum campo: aí toda tecla fazia o som de erro. Agora ele volta para o campo de pedido.
        e.Skip()
        if e.GetActive():
            wx.CallAfter(self._garantir_foco)

    def _garantir_foco(self):
        if not self:
            return
        foco = wx.Window.FindFocus()
        if foco not in (self.campo, self.caixa):
            self.campo.SetFocus()

    def _tecla_no_campo(self, e):
        tecla = e.GetKeyCode()
        if tecla in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and not (e.ControlDown() or e.AltDown()):
            # Tratado aqui, sem passar adiante: o campo não recebe este Enter (nem envia duas vezes, nem põe
            # a quebra "mole" dele). Enter envia; Shift+Enter pula linha.
            if e.ShiftDown():
                self.campo.WriteText("\n")
            else:
                self._enter_no_campo(None)
            return
        if tecla == wx.WXK_TAB and not e.ControlDown():
            # No campo de várias linhas o Tab escreveria um Tab: aqui ele continua passando para o próximo controle.
            self.campo.Navigate(not e.ShiftDown())
            return
        e.Skip()

    def _enter_no_campo(self, e):
        texto = self.campo.GetValue().strip()
        if self.escolha:
            self._responder_escolha(texto)
            return
        if not texto:
            self.tecla_menu(ENTER, "Enter enviado.")
            return
        if self.limpando:
            # Ainda na janela do /clear: guarda o pedido e manda assim que ela passar, em vez de arriscar que
            # essas teclas se percam no meio da transição do Claude. O campo fica livre, como num envio comum:
            # o que você digitar depois não se mistura com o pedido guardado nem é apagado.
            if self.pedido_pendente is None:
                self.pedido_pendente = texto
            else:
                self.pedido_pendente += "\n" + texto
            self.campo.SetValue("")
            falar("Só um instante, já envio.")
            return
        if self.mandar(texto, "pedido"):
            self.campo.SetValue("")

    def mandar(self, texto, nome=None, abre_menu=False):
        if not self._tem_claude():
            return False
        # Mantém as linhas (viram linhas novas no pedido do Claude); só tira espaços sobrando.
        texto = texto.replace("\r\n", "\n").replace("\r", "\n").replace("\x0b", "\n")
        linhas = [" ".join(l.split()) for l in texto.split("\n")]
        texto = "\n".join(linhas).strip("\n")
        qtd = len(ler_conversa(self.arquivo)[0]) if self.arquivo else 0
        if not mandar_teclas(self.pid, texto):
            falar("Não consegui falar com o Claude. Nada foi enviado.")
            return False
        time.sleep(0.3)   # Enter separado: junto do texto, o Claude podia achar que era parte de uma colagem
        mandar_teclas(self.pid, teclas=[ENTER])
        if abre_menu == "painel":
            falar("Lendo " + (nome or texto) + "...")
            wx.CallLater(2500, self.mostrar_painel, nome or texto)
            return True
        if abre_menu and self.cfg["ler_tela_apos_menu"]:
            falar("Enviado: " + (nome or texto) + ".")
            wx.CallLater(1500, self.mostrar_tela)
            return True
        self._comecar_a_acompanhar(qtd)
        if self.cfg["mostrar_andamento"]:
            falar("Enviado. A resposta vai aparecendo na caixa de resposta.")
        else:
            falar("Enviado: " + (nome or texto) + ".")
        return True

    # ----- voz -----

    def ditar(self, enviar_sozinho=None):
        if self.chamada:
            falar("Na chamada é só falar. O Claude está ouvindo.")
            return
        self.campo.SetFocus()
        self.Raise()
        user32.SetForegroundWindow(self.GetHandle())
        wx.CallLater(150, tecla_win_h)
        if enviar_sozinho is None:
            enviar_sozinho = self.cfg["voz_enviar_sozinho"]
        if enviar_sozinho:
            self.ditando = True
            self.voz_texto = self.campo.GetValue()
            self.voz_desde = time.time()
            self.voz_inicio = time.time()
            self.timer_voz.Start(500)

    def _ao_timer_voz(self, e):
        # Envia quando o texto ditado para de mudar por 3 segundos. Desiste depois de 2 minutos.
        agora = time.time()
        if not self.ditando or agora - self.voz_inicio > 120:
            self.timer_voz.Stop()
            self.ditando = False
            return
        atual = self.campo.GetValue()
        if atual != self.voz_texto:
            self.voz_texto = atual
            self.voz_desde = agora
        elif atual.strip() and agora - self.voz_desde >= 3:
            self.timer_voz.Stop()
            self.ditando = False
            self._enter_no_campo(None)

    # ----- chamada de voz do próprio Claude -----

    def _comando_direto(self, comando):
        if not self._tem_claude():
            return False
        if not mandar_teclas(self.pid, comando):
            falar("Não consegui falar com o Claude.")
            return False
        time.sleep(0.3)
        mandar_teclas(self.pid, teclas=[ENTER])
        return True

    def alternar_chamada(self):
        if self.chamada:
            if self._comando_direto("/voice hangup"):
                self.chamada = False
                self.mudo = False
                self.SetStatusText("")
                falar("Encerrando a chamada.")
                wx.CallLater(2000, self.mostrar_tela, True)
            return
        if self._comando_direto("/voice call"):
            self.chamada = True
            self.mudo = False
            self.SetStatusText("Chamada com o Claude")
            falar("Começando a chamada com o Claude. Para encerrar, Ctrl+Shift+D.")
            wx.CallLater(2500, self.mostrar_tela, True)   # fala o que o Claude disse (começou, ou o erro)

    def alternar_mudo(self):
        if not self.chamada:
            falar("Não tem chamada agora.")
            return
        if self._comando_direto("/voice unmute" if self.mudo else "/voice mute"):
            self.mudo = not self.mudo
            falar("Microfone mudo." if self.mudo else "Microfone ligado.")

    # ----- configurações e ajuda -----

    def configurar(self):
        dlg = DialogoConfig(self, self.cfg)
        if dlg.ShowModal() == wx.ID_OK:
            self.cfg.update(dlg.valores())
            salvar_config(self.cfg)
            if self.cfg["esconder_claude"] != self.escondida:
                self._mostrar_janela(not self.cfg["esconder_claude"])
            falar("Configurações salvas.")
        dlg.Destroy()

    # ----- atualização (versão oficial do GitHub) -----

    def procurar_atualizacao(self, pedido):
        """Pergunta ao GitHub uma vez, sem travar a janela. `pedido`: você escolheu no menu (fala o resultado)."""
        if not atualizador.compilado():
            if pedido:
                falar("Você está rodando pelo código. Para atualizar, use o git.")
            return
        if pedido:
            falar("Procurando atualização...")

        def trabalho():
            try:
                achada = atualizador.versao_mais_nova()
                wx.CallAfter(self._resultado_atualizacao, achada, pedido, None)
            except Exception as erro:
                wx.CallAfter(self._resultado_atualizacao, None, pedido, erro)

        threading.Thread(target=trabalho, daemon=True).start()

    def _resultado_atualizacao(self, achada, pedido, erro):
        if erro is not None:
            if pedido:
                falar("Não consegui procurar a atualização: %s" % erro)
            return
        if not achada:
            if pedido:
                falar("Você já está com a versão mais nova, " + VERSAO + ".")
            return
        nova, endereco = achada
        dlg = wx.MessageDialog(self, "Tem uma versão nova do Claude Control: %s (a sua é %s).\n\nAtualizar agora?"
                               % (nova, VERSAO), "Atualização", wx.YES_NO | wx.ICON_QUESTION)
        dlg.SetYesNoLabels("Atualizar", "Agora não")
        resposta = dlg.ShowModal()
        dlg.Destroy()
        if resposta != wx.ID_YES:
            falar("Fica para depois.")
            return
        falar("Baixando a versão %s. O Claude Control fecha e abre de novo sozinho." % nova)

        def baixar():
            try:
                atualizador.instalar(endereco)
                wx.CallAfter(self.Close)
            except Exception as erro2:
                wx.CallAfter(falar, "A atualização falhou: %s. Nada foi trocado." % erro2)

        threading.Thread(target=baixar, daemon=True).start()

    def _mostrar_texto(self, titulo, texto, botao="Fechar"):
        dlg = DialogoTexto(self, titulo, texto, botao)
        dlg.ShowModal()
        dlg.Destroy()

    def _aviso_primeira_vez(self):
        self._mostrar_texto("Aviso: o Claude Control não é oficial",
                            legal.AVISO_NAO_OFICIAL + "\n\nOs termos de uso e a política de privacidade ficam no menu "
                            "Ajuda. Usando o programa, você concorda com eles.", "Entendi")
        self.cfg["aviso_visto"] = True
        salvar_config(self.cfg)

    def ajuda(self):
        dlg = DialogoAjuda(self)
        dlg.ShowModal()
        dlg.Destroy()
