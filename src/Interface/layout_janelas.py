"""Adaptação visual das telas existentes, sem alterar seus controles ou operações."""
from PySide6.QtCore import QObject, QEvent, Qt
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QLabel, QPlainTextEdit, QScrollArea, QSizePolicy, QTableWidget, QVBoxLayout, QWidget,
)


class ImagemAdaptavel(QObject):
    def __init__(self, label):
        super().__init__(label)
        self.label = label
        self.fonte = label.pixmap()
        label.setScaledContents(False)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        label.installEventFilter(self)

    def eventFilter(self, objeto, evento):
        if evento.type() == QEvent.Type.Resize:
            self.label.setPixmap(self.fonte.scaled(
                self.label.size(), Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))
        return False


def adaptar_posicoes_absolutas(conteudo):
    controles = conteudo.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)
    if not controles:
        return
    if len(controles) == 1 and isinstance(controles[0], QLabel) and not controles[0].pixmap().isNull():
        layout = QVBoxLayout(conteudo)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.addWidget(controles[0])
        ImagemAdaptavel(controles[0])
        return
    # As coordenadas do Designer definem a ordem e os spans da grade, não limites
    # da janela. Os nomes e as próprias instâncias dos widgets são preservados.
    retangulos = {controle: controle.geometry() for controle in controles}
    xs = sorted({v for r in retangulos.values() for v in (r.left(), r.right() + 1)})
    ys = sorted({v for r in retangulos.values() for v in (r.top(), r.bottom() + 1)})
    layout = QGridLayout(conteudo)
    layout.setContentsMargins(16, 16, 16, 16)
    layout.setHorizontalSpacing(6)
    layout.setVerticalSpacing(4)
    for controle, r in retangulos.items():
        coluna, linha = xs.index(r.left()), ys.index(r.top())
        colunas, linhas = xs.index(r.right() + 1) - coluna, ys.index(r.bottom() + 1) - linha
        layout.addWidget(controle, linha, coluna, linhas, colunas)
        if isinstance(controle, QTableWidget):
            controle.setMinimumSize(0, 140)
            controle.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            for indice in range(linha, linha + linhas):
                layout.setRowStretch(indice, ys[indice + 1] - ys[indice])
        for indice in range(coluna, coluna + colunas):
            layout.setColumnStretch(indice, xs[indice + 1] - xs[indice])


def configurar_redimensionamento(janela, adaptar_conteudo=True):
    janela.setMinimumSize(0, 0)
    janela.setMaximumSize(16777215, 16777215)
    flags = janela.windowFlags()
    flags &= ~(Qt.WindowType.FramelessWindowHint | Qt.WindowType.MSWindowsFixedSizeDialogHint)
    flags |= (Qt.WindowType.WindowTitleHint | Qt.WindowType.WindowSystemMenuHint
              | Qt.WindowType.WindowMinimizeButtonHint | Qt.WindowType.WindowMaximizeButtonHint
              | Qt.WindowType.WindowCloseButtonHint)
    janela.setWindowFlags(flags)
    if adaptar_conteudo:
        conteudo = janela.takeCentralWidget()
        if conteudo.layout() is None:
            adaptar_posicoes_absolutas(conteudo)
        else:
            for editor in conteudo.findChildren(QPlainTextEdit):
                editor.setMinimumHeight(editor.fontMetrics().lineSpacing() * 4 + editor.frameWidth() * 2)
                editor.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        rolagem = QScrollArea(janela)
        rolagem.setObjectName("areaConteudoResponsivo")
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(conteudo)
        janela.setCentralWidget(rolagem)
    janela.layout().activate()
