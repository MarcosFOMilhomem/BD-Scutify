from itertools import zip_longest
from unicodedata import combining, east_asian_width

from PySide6.QtWidgets import QPlainTextEdit, QPushButton

from src.Operacoes.terminal import Terminal


def formatar_tabela(colunas, linhas):
    """Formata apenas a apresentação, incluindo valores com várias linhas."""
    def largura(texto):
        return sum(0 if combining(caractere) else
                   2 if east_asian_width(caractere) in ("W", "F") else 1
                   for caractere in texto)

    registros = [colunas, *linhas]
    celulas = [[("NULL" if valor is None else str(valor)).expandtabs(4).splitlines()
                or [""] for valor in registro] for registro in registros]
    larguras = [max(largura(linha) for registro in celulas for linha in registro[indice])
                for indice in range(len(colunas))]
    separador = "+" + "+".join("-" * (tamanho + 2) for tamanho in larguras) + "+"
    partes = [separador]
    for indice, registro in enumerate(celulas):
        for linha in zip_longest(*registro, fillvalue=""):
            partes.append("| " + " | ".join(
                texto + " " * (tamanho - largura(texto))
                for texto, tamanho in zip(linha, larguras)) + " |")
        if indice == 0:
            partes.append(separador)
    if len(celulas) > 1:
        partes.append(separador)
    return partes


class TerminalJanela:
    def __init__(self, janela):
        self.janela = janela
        self.operacoes = Terminal()
        self.comando = janela.findChild(QPlainTextEdit, "txtComando")
        self.retorno = janela.findChild(QPlainTextEdit, "txtRetorno")
        self.btn_executar = janela.findChild(QPushButton, "btnExecutar")
        self.btn_limpar = janela.findChild(QPushButton, "btnLimpar")
        self.btn_colar = janela.findChild(QPushButton, "btnColar")
        if any(widget is None for widget in (self.comando, self.retorno, self.btn_executar,
                                             self.btn_limpar, self.btn_colar)):
            raise RuntimeError("Componentes do Terminal não encontrados no arquivo .ui")
        self.btn_executar.clicked.connect(self.executar)
        self.btn_limpar.clicked.connect(self.limpar)
        self.btn_colar.clicked.connect(self.comando.paste)

    def limpar(self):
        self.comando.clear()
        self.comando.setFocus()

    def executar(self):
        self.btn_executar.setEnabled(False)
        try:
            resultado = self.operacoes.executar(self.comando.toPlainText())
            partes = []
            if resultado.colunas:
                partes.extend(formatar_tabela(resultado.colunas, resultado.linhas))
            if resultado.mensagem:
                partes.append(resultado.mensagem)
            partes.extend(resultado.avisos)
            if resultado.erro:
                partes.append(resultado.erro)
            if resultado.transacao_revertida:
                partes.append("A transação com erro foi revertida para liberar a sessão.")
            self.retorno.setPlainText("\n".join(partes))
        finally:
            self.btn_executar.setEnabled(True)

    def fechar(self):
        self.operacoes.fechar()
