"""Organização visual das telas, preservando os nomes e as instâncias dos controles."""
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QFrame, QGridLayout, QHBoxLayout, QLabel, QLayout, QPlainTextEdit, QPushButton,
    QScrollArea, QSizePolicy, QTableWidget, QVBoxLayout, QWidget,
)

from src.Interface.visual import CORES, TELAS, arredondar, capa_tela, icone, vestir_botao

# botão: (papel no tema, ícone, cor do ícone)
BOTOES = {
    "btnInserir": ("principal", "mais", CORES["sobre_verde"]),
    "btnExecutar": ("principal", "tocar", CORES["sobre_verde"]),
    "btnPesquisar": ("", "busca", CORES["texto"]),
    "btnAtualizar": ("", "editar", CORES["texto"]),
    "btnDeletar": ("perigo", "lixeira", CORES["perigo"]),
    "btnResetar": ("discreto", "voltar", CORES["texto2"]),
    "btnLimpar": ("discreto", "lixeira", CORES["texto2"]),
    "btnColar": ("", "copiar", CORES["texto"]),
    "btnCopiarSQL": ("", "copiar", CORES["texto"]),
    "btnVerSQL": ("", "terminal", CORES["texto"]),
    "btnAtualizarRelatorio": ("", "voltar", CORES["texto"]),
    "btnAtualizarMetadados": ("discreto", "voltar", CORES["texto2"]),
}
# Campos por linha do formulário conforme a quantidade de campos da tela.
COLUNAS_FORMULARIO = {1: 1, 2: 2, 3: 3, 4: 4}


def vestir_botoes(raiz):
    for nome, (papel, traco, cor) in BOTOES.items():
        botao = raiz.findChild(QPushButton, nome)
        if botao is not None:
            vestir_botao(botao, papel, traco, cor)
            botao.setIconSize(QSize(18, 18))
            botao.setCursor(Qt.CursorShape.PointingHandCursor)
            botao.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)


def pintar_tela(conteudo, nome):
    """Degradê da cor da tela até o painel, como uma página de playlist."""
    conteudo.setObjectName("telaConteudo")
    conteudo.setProperty("tela", True)
    conteudo.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    conteudo.setStyleSheet(
        "#telaConteudo { border-radius: 8px; background: qlineargradient(x1:0, y1:0, x2:0, y2:1, "
        f"stop:0 {TELAS[nome][4]}, stop:0.55 {CORES['painel']}, stop:1 {CORES['painel']}); }}")


def criar_cabecalho(nome, titulo=None, subtitulo="", capa=None):
    cabecalho = QWidget()
    cabecalho.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
    linha = QHBoxLayout(cabecalho)
    linha.setContentsMargins(0, 0, 0, 0)
    linha.setSpacing(20)
    if capa is None:
        capa = QLabel()
        capa.setPixmap(capa_tela(nome, 104))
    capa.setFixedSize(capa.pixmap().deviceIndependentSize().toSize())
    titulo = titulo or QLabel()
    titulo.setObjectName("tituloTela")
    titulo.setText(TELAS[nome][0])
    descricao = QLabel(subtitulo)
    descricao.setObjectName("subtituloTela")
    descricao.setWordWrap(True)
    for texto in (titulo, descricao):
        texto.setMinimumSize(0, 0)
        texto.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    textos = QVBoxLayout()
    textos.setSpacing(4)
    textos.addStretch()
    textos.addWidget(titulo)
    textos.addWidget(descricao)
    textos.addStretch()
    linha.addWidget(capa)
    linha.addLayout(textos, 1)
    return cabecalho


def criar_tela(conteudo):
    layout = QVBoxLayout(conteudo)
    layout.setContentsMargins(24, 24, 24, 16)
    layout.setSpacing(16)
    return layout


def preparar_tabela(tabela):
    tabela.setMinimumSize(0, 200)
    tabela.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)


def organizar_cadastro(conteudo, nome):
    """Cabeçalho, ações, formulário e tabela. O Designer define rótulos, campos e sua ordem."""
    filhos = conteudo.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)
    posicoes = {filho: filho.geometry() for filho in filhos}
    tabela = next(f for f in filhos if isinstance(f, QTableWidget))
    titulo = conteudo.findChild(QLabel, "label_7")
    rotulos = [f for f in filhos if isinstance(f, QLabel) and f is not titulo]
    campos = sorted((f for f in filhos if not isinstance(f, (QLabel, QPushButton, QTableWidget))),
                    key=lambda campo: posicoes[campo].top())

    layout = criar_tela(conteudo)
    layout.addWidget(criar_cabecalho(nome, titulo))

    acoes = QHBoxLayout()
    acoes.setSpacing(8)
    for nome_botao in ("btnInserir", "btnPesquisar", "btnAtualizar", "btnDeletar"):
        acoes.addWidget(conteudo.findChild(QPushButton, nome_botao))
    acoes.addStretch()
    acoes.addWidget(conteudo.findChild(QPushButton, "btnResetar"))
    layout.addLayout(acoes)

    formulario = QFrame()
    formulario.setObjectName("formulario")
    grade = QGridLayout(formulario)
    grade.setContentsMargins(16, 12, 16, 16)
    grade.setHorizontalSpacing(16)
    grade.setVerticalSpacing(4)
    colunas = COLUNAS_FORMULARIO.get(len(campos), 3)
    for indice, campo in enumerate(campos):
        rotulo = min(rotulos, key=lambda r: abs(posicoes[r].top() - posicoes[campo].top()))
        rotulo.setText(rotulo.text().rstrip(":"))
        rotulo.setBuddy(campo)
        campo.setMinimumWidth(0)
        campo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        linha, coluna = divmod(indice, colunas)
        grade.addWidget(rotulo, linha * 2, coluna)
        grade.addWidget(campo, linha * 2 + 1, coluna)
        grade.setColumnStretch(coluna, 1)
    for anterior, seguinte in zip(campos, campos[1:]):
        QWidget.setTabOrder(anterior, seguinte)
    layout.addWidget(formulario)

    preparar_tabela(tabela)
    layout.addWidget(tabela, 1)


def organizar_inicio(conteudo, nome):
    """Saudação, atalhos para os cadastros e as músicas mais tocadas."""
    logo = conteudo.findChild(QLabel, "label")
    logo.setPixmap(arredondar(logo.pixmap(), 132, 8))
    logo.setScaledContents(False)
    layout = criar_tela(conteudo)
    layout.addWidget(criar_cabecalho(nome, capa=logo, subtitulo="Sua música, do seu jeito."))

    atalhos = QGridLayout()
    atalhos.setSpacing(10)
    destinos = [destino for destino, dados in TELAS.items() if dados[1]]
    for indice, destino in enumerate(destinos):
        titulo = TELAS[destino][0]
        botao = QPushButton("Faixas" if destino == "musicas_playlist" else titulo)
        botao.setToolTip(titulo)
        botao.setObjectName(f"atalho_{destino}")
        botao.setProperty("papel", "atalho")
        botao.setIcon(capa_tela(destino, 48, 4))
        botao.setIconSize(QSize(48, 48))
        botao.setCursor(Qt.CursorShape.PointingHandCursor)
        botao.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        atalhos.addWidget(botao, *divmod(indice, 4))
        atalhos.setColumnStretch(indice % 4, 1)
    layout.addLayout(atalhos)

    secao = QLabel("Mais tocadas")
    secao.setObjectName("tituloSecao")
    tabela = QTableWidget()
    tabela.setObjectName("tabelaMaisTocadas")
    tabela.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
    tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    tabela.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    preparar_tabela(tabela)
    layout.addWidget(secao)
    layout.addWidget(tabela, 1)


def organizar_terminal(conteudo, nome):
    layout = conteudo.layout()
    layout.setContentsMargins(24, 24, 24, 16)
    layout.setSpacing(12)
    titulo = conteudo.findChild(QLabel, "labelTerminal")
    layout.removeWidget(titulo)
    layout.insertWidget(0, criar_cabecalho(nome, titulo, "Escreva um comando e clique em Executar."))
    for editor in conteudo.findChildren(QPlainTextEdit):
        editor.setMinimumHeight(editor.fontMetrics().lineSpacing() * 4 + editor.frameWidth() * 2)
        editor.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)


def organizar_blocos(janela):
    central = janela.centralWidget()
    central.layout().setContentsMargins(0, 0, 0, 0)
    # Abre sem destacar um botão qualquer como se estivesse selecionado.
    central.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
    central.setFocus()
    janela.findChild(QVBoxLayout, "layoutListaBlocos").setContentsMargins(0, 4, 0, 4)
    for painel in ("painelConstrutor", "painelPrevia", "painelRetorno"):
        widget = janela.findChild(QWidget, painel)
        widget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        widget.layout().setContentsMargins(16, 14, 16, 14)
    atualizar = janela.findChild(QPushButton, "btnAtualizarMetadados")
    if atualizar is not None:
        atualizar.setToolTip("Recarregar as sugestões de tabelas e colunas")
    janela.findChild(QWidget, "divisorPrincipal").setHandleWidth(8)
    janela.findChild(QWidget, "divisorResultados").setHandleWidth(8)


def configurar_redimensionamento(janela, nome):
    # Mínimo fixo: a barra lateral só encolhe depois que a janela diminui.
    janela.layout().setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
    janela.setMinimumSize(640, 480)
    janela.setMaximumSize(16777215, 16777215)
    flags = janela.windowFlags()
    flags &= ~(Qt.WindowType.FramelessWindowHint | Qt.WindowType.MSWindowsFixedSizeDialogHint)
    flags |= (Qt.WindowType.WindowTitleHint | Qt.WindowType.WindowSystemMenuHint
              | Qt.WindowType.WindowMinimizeButtonHint | Qt.WindowType.WindowMaximizeButtonHint
              | Qt.WindowType.WindowCloseButtonHint)
    janela.setWindowFlags(flags)
    janela.statusBar().hide()
    vestir_botoes(janela)
    if nome in ("blocos", "blocos_visual"):
        organizar_blocos(janela)
    else:
        conteudo = janela.takeCentralWidget()
        organizadores = {"inicio": organizar_inicio, "terminal": organizar_terminal}
        organizadores.get(nome, organizar_cadastro)(conteudo, nome)
        pintar_tela(conteudo, nome)
        rolagem = QScrollArea(janela)
        rolagem.setObjectName("areaConteudoResponsivo")
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(conteudo)
        # Sem preenchimento automático, os cantos arredondados aparecem.
        conteudo.setAutoFillBackground(False)
        rolagem.viewport().setAutoFillBackground(False)
        janela.setCentralWidget(rolagem)
    janela.layout().activate()
