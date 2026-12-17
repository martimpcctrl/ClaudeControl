"""Termos de uso e política de privacidade (os textos ficam na pasta legal, que vai junto no exe)."""
import os

_PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "legal")

AVISO_NAO_OFICIAL = ("O Claude Control não é oficial: não é feito, aprovado nem mantido pela Anthropic, "
                     "a empresa do Claude. É um programa gratuito, feito por um usuário, e funciona com o "
                     "Claude Code que você já usa. Ele digita no Claude em seu nome, então confira as escolhas "
                     "antes de confirmar. Ele não coleta nem envia os seus dados.")


def ler(nome):
    """`nome`: "termos-de-uso" ou "privacidade"."""
    try:
        with open(os.path.join(_PASTA, nome + ".txt"), encoding="utf-8-sig") as f:
            return f.read()
    except OSError:
        return AVISO_NAO_OFICIAL + "\n\nO texto completo está em https://github.com/martimpcctrl/ClaudeControl"
