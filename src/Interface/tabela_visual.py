"""Apresentação das tabelas: linhas no estilo de lista de faixas, sem mudar os dados."""
from PySide6.QtCore import QEvent, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter
from PySide6.QtWidgets import QHeaderView, QStyle, QStyledItemDelegate, QStyleOptionViewItem

from src.Interface.visual import CORES, capa_registro

# Dado opcional da célula, de 0 a 1: desenha uma barra proporcional sob o valor.
PROPORCAO = Qt.ItemDataRole.UserRole + 1


class LinhaDelegate(QStyledItemDelegate):
    """formatadores: coluna -> função(texto); capa: (coluna, coluna que define a cor, redonda)."""
    def __init__(self, tabela, formatadores=None, capa=None):
        super().__init__(tabela)
        self.tabela = tabela
        self.formatadores = formatadores or {}
        self.capa = capa
        self.linha_sob_mouse = -1
        tabela.setMouseTracking(True)
        tabela.viewport().installEventFilter(self)

    def eventFilter(self, _objeto, evento):
        linha = self.linha_sob_mouse
        if evento.type() == QEvent.Type.MouseMove:
            linha = self.tabela.rowAt(evento.position().toPoint().y())
        elif evento.type() == QEvent.Type.Leave:
            linha = -1
        if linha != self.linha_sob_mouse:
            self.linha_sob_mouse = linha
            self.tabela.viewport().update()
        return False

    def initStyleOption(self, opcao, indice):
        super().initStyleOption(opcao, indice)
        formatar = self.formatadores.get(indice.column())
        if formatar is not None and opcao.text:
            opcao.text = formatar(opcao.text)
        if self.capa and indice.column() == self.capa[0] and opcao.text:
            chave = indice.siblingAtColumn(self.capa[1]).data() or ""
            opcao.features |= QStyleOptionViewItem.ViewItemFeature.HasDecoration
            opcao.icon = QIcon(capa_registro(opcao.text[0], chave, self.capa[2]))
            opcao.decorationSize = QSize(32, 32)

    def paint(self, pintor, opcao, indice):
        if opcao.state & QStyle.StateFlag.State_Selected:
            pintor.fillRect(opcao.rect, QColor(255, 255, 255, 52))
        elif opcao.state & QStyle.StateFlag.State_Enabled and indice.row() == self.linha_sob_mouse:
            pintor.fillRect(opcao.rect, QColor(255, 255, 255, 24))
        proporcao = indice.data(PROPORCAO)
        if proporcao is not None:
            self.desenhar_barra(pintor, opcao.rect, proporcao)
        limpa = QStyleOptionViewItem(opcao)
        limpa.state &= ~(QStyle.StateFlag.State_Selected | QStyle.StateFlag.State_HasFocus
                         | QStyle.StateFlag.State_MouseOver)
        super().paint(pintor, limpa, indice)

    def desenhar_barra(self, pintor, area, proporcao):
        largura = area.width() - 26
        base = QRectF(area.x() + 13, area.bottom() - 8, largura, 4)
        pintor.save()
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(QColor(255, 255, 255, 26))
        pintor.drawRoundedRect(base, 2, 2)
        base.setWidth(largura * proporcao)
        pintor.setBrush(QColor(CORES["verde"]))
        pintor.drawRoundedRect(base, 2, 2)
        pintor.restore()


def estilizar_tabela(tabela, formatadores=None, capa=None, estreitas=(0,)):
    tabela.setAlternatingRowColors(False)
    tabela.setShowGrid(False)
    tabela.setWordWrap(False)
    tabela.verticalHeader().hide()
    tabela.verticalHeader().setDefaultSectionSize(46)
    cabecalho = tabela.horizontalHeader()
    cabecalho.setHighlightSections(False)
    cabecalho.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    cabecalho.setMinimumSectionSize(56)
    cabecalho.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    for coluna in estreitas:
        cabecalho.setSectionResizeMode(coluna, QHeaderView.ResizeMode.ResizeToContents)
    tabela.setItemDelegate(LinhaDelegate(tabela, formatadores, capa))
