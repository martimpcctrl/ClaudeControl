"""O pedido mandado logo depois do Ctrl+N espera o /clear terminar, sem se perder."""
import pytest

pytest.importorskip("wx")

from claudecontrol import janela
from claudecontrol.janela import ClaudeControl


class Campo:
    def __init__(self):
        self.texto = ""

    def GetValue(self):
        return self.texto

    def SetValue(self, texto):
        self.texto = texto

    def SetFocus(self):
        pass

    SetInsertionPointEnd = SetFocus


class Timer:
    """No lugar do wx.CallLater e do wx.Timer: só dispara quando o teste manda."""
    criados = []

    def __init__(self, ms=0, acao=None):
        self.acao = acao
        self.parado = False
        Timer.criados.append(self)

    def Stop(self):
        self.parado = True

    def disparar(self):
        if not self.parado:
            self.acao()


class Janela:
    """Só o que o envio usa, sem abrir janela nem falar com o Claude de verdade."""
    nova_conversa = ClaudeControl.nova_conversa
    _fim_da_limpeza = ClaudeControl._fim_da_limpeza
    _enter_no_campo = ClaudeControl._enter_no_campo

    def __init__(self):
        self.pid = 1
        self.arquivo = self.escolha = self.pedido_pendente = self.timer_limpeza = None
        self.limpando = False
        self.timer = Timer()
        self.campo = Campo()
        self.caixa = Campo()
        self.enviados = []
        self.funciona = True

    def SetStatusText(self, texto):
        pass

    def mandar(self, texto, nome=None):
        if self.funciona:
            self.enviados.append(texto)
        return self.funciona

    def pedir(self, texto):
        self.campo.SetValue(texto)
        self._enter_no_campo(None)


@pytest.fixture
def falas(monkeypatch):
    ditas = []
    Timer.criados = []
    monkeypatch.setattr(janela, "falar", ditas.append)
    monkeypatch.setattr(janela, "pids_do_claude", lambda: [1])
    monkeypatch.setattr(janela, "mandar_teclas", lambda *a, **k: True)
    monkeypatch.setattr(janela.time, "sleep", lambda s: None)
    monkeypatch.setattr(janela.wx, "CallLater", Timer)
    return ditas


def test_guarda_avisa_e_manda_sem_apagar_o_que_veio_depois(falas):
    j = Janela()
    j.nova_conversa()
    j.pedir("primeiro")
    assert j.enviados == []
    assert falas[-1] == "Só um instante, já envio."
    j.campo.SetValue("digitado depois")
    j.timer_limpeza.disparar()
    assert j.enviados == ["primeiro"]
    assert j.campo.GetValue() == "digitado depois"


def test_ctrl_n_duas_vezes_nao_libera_antes_da_hora(falas):
    j = Janela()
    j.nova_conversa()
    primeiro = j.timer_limpeza
    j.nova_conversa()
    j.pedir("pedido")
    primeiro.disparar()
    assert j.enviados == []
    j.timer_limpeza.disparar()
    assert j.enviados == ["pedido"]


def test_dois_pedidos_na_espera_vao_os_dois(falas):
    j = Janela()
    j.nova_conversa()
    j.pedir("um")
    j.pedir("dois")
    j.timer_limpeza.disparar()
    assert j.enviados == ["um\ndois"]


def test_se_o_envio_falha_o_pedido_volta_para_o_campo(falas):
    j = Janela()
    j.nova_conversa()
    j.pedir("pedido")
    j.campo.SetValue("depois")
    j.funciona = False
    j.timer_limpeza.disparar()
    assert j.campo.GetValue() == "pedido\ndepois"
