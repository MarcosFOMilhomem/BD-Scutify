from datetime import datetime

from PySide6.QtWidgets import QLabel, QTableWidget, QTableWidgetItem

from src.Interface.tabela_visual import estilizar_tabela
from src.Interface.visual import duracao
from src.Operacoes.mais_tocadas import MaisTocadas


def saudacao(hora):
    if 5 <= hora < 12:
        return "Bom dia"
    return "Boa tarde" if 12 <= hora < 18 else "Boa noite"


class InicioJanela:
    """Página inicial somente leitura: saudação e músicas mais tocadas."""
    COLUNAS = ["#", "Título", "Artista", "Álbum", "Reproduções", "Duração"]

    def __init__(self, janela):
        self.janela = janela
        self.estado = "inicial"
        self.operacoes = MaisTocadas()
        self.titulo = janela.findChild(QLabel, "tituloTela")
        self.secao = janela.findChild(QLabel, "tituloSecao")
        self.tabela = janela.findChild(QTableWidget, "tabelaMaisTocadas")
        self.tabela.setColumnCount(len(self.COLUNAS))
        self.tabela.setHorizontalHeaderLabels(self.COLUNAS)
        estilizar_tabela(self.tabela, {5: duracao}, capa=(1, 3, False), estreitas=(0, 4, 5))
        self.carregar_registros()
        self.estado_inicial()

    def estado_inicial(self):
        self.titulo.setText(saudacao(datetime.now().hour))

    def carregar_registros(self):
        # Sem diálogo em caso de falha: o Início precisa abrir mesmo com o banco fora do ar.
        try:
            registros = self.operacoes.selecionar()
            self.secao.setToolTip("")
            self.secao.setText("Mais tocadas" if registros else "Nenhuma reprodução registrada ainda")
        except Exception as erro:
            registros = []
            self.secao.setText("Não foi possível ler o banco. Confira o arquivo .env e o PostgreSQL.")
            self.secao.setToolTip(str(erro))
        self.tabela.setRowCount(len(registros))
        for linha, registro in enumerate(registros):
            for coluna, valor in enumerate((linha + 1, *registro)):
                self.tabela.setItem(linha, coluna, QTableWidgetItem(str(valor)))
        return True
