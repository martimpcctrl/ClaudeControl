# Claude Control

App para Windows, acessível para leitores de tela (NVDA), que usa o **Claude Code** já aberto no terminal:

- mostra as respostas numa caixa só de leitura, inclusive enquanto o Claude escreve;
- manda pedidos e comandos para o Claude com a janela dele escondida;
- mostra o uso do plano (`/usage`) e a situação do Claude (`/status`) na própria janela, sem os desenhos do terminal;
- liga a chamada de voz do Claude (`/voice call`);
- abre o Claude com duas contas diferentes;
- começa conversa nova (Ctrl+N), em outra pasta (Ctrl+O) ou continua uma antiga (Ctrl+Shift+O);
- avisa e instala sozinho as versões novas.

Se já tiver um Claude aberto num terminal, ele usa esse. Se não tiver, ele oferece abrir um,
sem você precisar abrir o terminal nem a pasta antes.

> **Não é oficial.** O Claude Control não é feito, aprovado nem mantido pela Anthropic. "Claude" e "Claude Code"
> são marcas da Anthropic, citadas só para dizer com qual programa ele funciona.
> Leia os [termos de uso](claudecontrol/legal/termos-de-uso.txt) e a [política de privacidade](claudecontrol/legal/privacidade.txt).
> Resumo da privacidade: o programa não coleta nem envia os seus dados; só se conecta ao GitHub para procurar atualizações.

## Como usar

Baixe o **ClaudeControl-Instalador.exe** na página de versões (Releases). Ele pergunta como você quer usar:

- **Instalar normal:** atalho no menu Iniciar (e, se quiser, na área de trabalho) e desinstalador.
- **Portátil:** só copia para uma pasta, que pode ser um pendrive. As configurações ficam junto, na pasta `dados`.

Não pede administrador. Também dá para baixar só o `ClaudeControl.exe` e abrir direto.
Para deixar qualquer cópia portátil, crie um arquivo `portatil.txt` ao lado do exe.

Abra o Claude Control. Se nenhum Claude estiver aberto, ele pergunta com qual conta e em qual pasta abrir.
Depois, Ctrl+1 e Ctrl+2 abrem um Claude novo na pasta das configurações, e Ctrl+Shift+1 e Ctrl+Shift+2
deixam escolher a pasta na hora. F1 mostra todos os atalhos e comandos. Ctrl+vírgula abre as configurações.

## Rodar pelo código

```
pip install -r requirements.txt
pythonw claude_control.pyw
```

## Partes do código (pasta `claudecontrol`)

- `janela.py`: a janela principal e os menus.
- `console.py`: acha o Claude, lê a tela dele e digita nele, mesmo escondido.
- `conversas.py`: lê as conversas guardadas pelo Claude Code e separa as respostas.
- `dialogos.py`: ajuda e configurações.
- `comandos.py`: comandos do menu e lista de atalhos.
- `config.py`: configurações salvas.
- `atualizador.py` e `versao.py`: atualização pelo GitHub.
- `fala.py` e `teclado.py`: fala pelo NVDA e digitação por voz do Windows.

## Testes

```
pip install -r requirements-dev.txt
python -m pytest
```

O GitHub roda os testes a cada envio. Se algum falhar, ele não compila nem publica.

## Publicar uma versão nova

Mude o número em `claudecontrol/versao.py` e envie para a `main`. O GitHub compila e publica sozinho.

## Licença

Código livre, com a licença [MIT](LICENSE): pode usar, copiar, mudar e distribuir, mantendo o aviso de autoria.
