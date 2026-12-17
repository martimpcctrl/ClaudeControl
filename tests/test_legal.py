from claudecontrol import legal


def test_textos_legais_existem_e_avisam_que_nao_e_oficial():
    termos = legal.ler("termos-de-uso")
    privacidade = legal.ler("privacidade")
    assert "NÃO é um produto oficial da Anthropic" in termos
    assert "não coleta" in privacidade
    assert "não é oficial" in legal.AVISO_NAO_OFICIAL
