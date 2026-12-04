"""Navegação lateral presente em todas as janelas."""
from functools import partial

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from src.Interface.visual import CORES, GRUPOS, TELAS, emblema, icone

ESPACO = 8


class BarraLateral(QFrame):
    """Ocupa a margem esquerda da janela, sem interferir no menu nem no conteúdo central."""
    LARGURA, LARGURA_COMPACTA, LIMITE = 232, 64, 1080

    def __init__(self, janela, atual, abrir):
        super().__init__(janela)
        self.setObjectName("barraLateral")
        self.compacta = None
        self.botoes, self.textos = {}, []
        externo = QVBoxLayout(self)
        externo.setContentsMargins(ESPACO, 12, ESPACO, ESPACO)
        externo.setSpacing(12)

        topo = QHBoxLayout()
        topo.setContentsMargins(4, 0, 4, 0)
        topo.setSpacing(10)
        simbolo = QLabel()
        simbolo.setPixmap(emblema(40))
        marca = QLabel("Scutify")
        marca.setObjectName("marca")
        topo.addWidget(simbolo)
        topo.addWidget(marca, 1)
        externo.addLayout(topo)
        self.textos.append(marca)

        navegacao = QWidget()
        navegacao.setObjectName("navegacao")
        lista = QVBoxLayout(navegacao)
        lista.setContentsMargins(0, 0, 0, 0)
        lista.setSpacing(2)
        for grupo, nomes in GRUPOS:
            if grupo:
                rotulo = QLabel(grupo)
                rotulo.setObjectName("grupoNavegacao")
                lista.addWidget(rotulo)
                self.textos.append(rotulo)
            for nome in nomes:
                titulo, *_resto, traco, _cor = TELAS[nome]
                botao = QPushButton(titulo)
                botao.setObjectName(f"nav_{nome}")
                botao.setAccessibleName(titulo)
                botao.setCursor(Qt.CursorShape.PointingHandCursor)
                botao.setProperty("atual", nome == atual)
                botao.setIcon(icone(traco, CORES["verde"] if nome == atual else CORES["texto2"],
                                    CORES["verde"] if nome == atual else CORES["texto"]))
                botao.setIconSize(QSize(22, 22))
                botao.clicked.connect(partial(abrir, nome))
                lista.addWidget(botao)
                self.botoes[nome] = botao
        lista.addStretch()
        rolagem = QScrollArea()
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setWidgetResizable(True)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.setWidget(navegacao)
        externo.addWidget(rolagem, 1)

        janela.installEventFilter(self)
        self.posicionar(janela.width(), janela.height())

    def posicionar(self, largura, altura):
        compacta = largura < self.LIMITE
        ocupada = self.LARGURA_COMPACTA if compacta else self.LARGURA
        if compacta != self.compacta:
            self.compacta = compacta
            for texto in self.textos:
                texto.setVisible(not compacta)
            for nome, botao in self.botoes.items():
                botao.setText("" if compacta else TELAS[nome][0])
                botao.setToolTip(TELAS[nome][0] if compacta else "")
                botao.setProperty("compacta", compacta)
                botao.style().unpolish(botao)
                botao.style().polish(botao)
            self.parentWidget().setContentsMargins(ocupada + 2 * ESPACO, 0, ESPACO, ESPACO)
        self.setGeometry(ESPACO, ESPACO, ocupada, max(0, altura - 2 * ESPACO))

    def eventFilter(self, _objeto, evento):
        if evento.type() == QEvent.Type.Resize:
            self.posicionar(evento.size().width(), evento.size().height())
        return False
