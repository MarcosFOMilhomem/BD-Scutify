from pathlib import Path

from PySide6.QtCore import QObject, QEvent, QSignalBlocker, Qt
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import (
    QApplication, QComboBox, QGridLayout, QLabel, QLineEdit, QPlainTextEdit,
    QLayout, QPushButton, QSizePolicy, QSplitter, QStackedWidget, QVBoxLayout, QWidget,
)

from src.Interface.janelas.terminal_janela import TerminalJanela
from src.Interface.janelas.campos_blocos import CamposDinamicos
from src.Operacoes.blocos import CATALOGO, COMPLETAVEIS, CONSULTA, ConstrutorBlocos, MetadadosBlocos
from src.Operacoes.terminal import Terminal

# Blocos que só fazem sentido depois de SELECT e FROM.
DEPENDENTES = COMPLETAVEIS - CONSULTA


class BlocoWidget(QObject):
    """Uma única interface configurada pelo catálogo para todos os comandos."""
    def __init__(self, janela, modelo, metadados, alterado, removido, loader, pasta, construtor):
        super().__init__(janela)
        self.janela = janela
        self._compacto = None
        self._reorganizando = False
        self.painel_comando = janela.findChild(QWidget, "painelComando")
        janela.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Maximum)
        janela.layout().setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        janela.setMinimumSize(0, 0)
        self.modelo = modelo
        self.metadados = metadados
        self.alterado = alterado
        self.comando = janela.findChild(QComboBox, "comboComando")
        self.texto = janela.findChild(QLineEdit, "txtValor")
        self.multilinha = janela.findChild(QPlainTextEdit, "txtValorMultilinha")
        self.combo = janela.findChild(QComboBox, "comboValor")
        self.pilha = janela.findChild(QStackedWidget, "pilhaValor")
        self.pilha.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.remover = janela.findChild(QPushButton, "btnRemover")
        self.modo = janela.findChild(QComboBox, "comboModoBloco")
        self.pagina_estruturada = janela.findChild(QWidget, "paginaEstruturada")
        self.dinamicos = CamposDinamicos(self, self.pagina_estruturada,
                                         janela.findChild(QGridLayout, "layoutCampos"), loader, pasta)
        self.dinamicos.opcoes_colunas = construtor.colunas_disponiveis(metadados)
        self.comando.addItems(CATALOGO)
        self.comando.setCurrentText(modelo.comando)
        self.configurar_editor()
        self.comando.currentTextChanged.connect(self.trocar_comando)
        self.texto.textChanged.connect(self.atualizar_valor)
        self.multilinha.textChanged.connect(self.atualizar_valor)
        self.combo.editTextChanged.connect(self.atualizar_valor)
        self.remover.clicked.connect(removido)
        self.modo.currentTextChanged.connect(self.trocar_modo)
        self.janela.installEventFilter(self)
        self.pagina_estruturada.installEventFilter(self)

    def eventFilter(self, objeto, evento):
        if evento.type() in (QEvent.Type.Resize, QEvent.Type.LayoutRequest):
            self.ajustar_layout()
        return False

    def ajustar_layout(self):
        if self._reorganizando:
            return
        self._reorganizando = True
        try:
            compacto = self.janela.width() < 640
            layout = self.janela.layout()
            if compacto != self._compacto:
                self._compacto = compacto
                layout.addWidget(self.painel_comando, 0, 0, 1, 2 if compacto else 1)
                layout.addWidget(self.remover, 0, 2, Qt.AlignmentFlag.AlignTop)
                layout.addWidget(self.pilha, 1 if compacto else 0, 0 if compacto else 1,
                                 1, 3 if compacto else 1)
                layout.setColumnStretch(0, 1 if compacto else 0)
                layout.setColumnStretch(1, 0 if compacto else 1)
                layout.activate()
            self.ajustar_altura()
        finally:
            self._reorganizando = False

    @property
    def campos_widgets(self):
        return self.dinamicos.campos

    def configurar_editor(self):
        definicao = CATALOGO[self.modelo.comando]
        self.modo.setVisible(bool(definicao.estrutura))
        with QSignalBlocker(self.modo):
            self.modo.setCurrentText("Campos" if self.modelo.estruturado else "Texto livre")
        if self.modelo.estruturado:
            self.editor = self.pagina_estruturada
            self.pilha.setCurrentWidget(self.editor)
            self.dinamicos.reconstruir()
            return
        editores = {"texto": self.texto, "multilinha": self.multilinha, "combo": self.combo}
        self.editor = editores[definicao.editor]
        self.pilha.setCurrentWidget(self.editor.parentWidget())
        altura = (self.multilinha.fontMetrics().lineSpacing() * 5 + self.multilinha.frameWidth() * 2
                  if definicao.editor == "multilinha" else self.editor.sizeHint().height())
        self.pilha.setFixedHeight(max(self.editor.minimumSizeHint().height(), self.editor.minimumHeight(), altura))
        with QSignalBlocker(self.editor):
            if self.editor is self.multilinha:
                self.editor.setPlainText(self.modelo.valor)
            elif self.editor is self.combo:
                self.atualizar_sugestoes()
            else:
                self.editor.setText(self.modelo.valor)

    def trocar_comando(self, comando):
        anterior, nova = CATALOGO[self.modelo.comando], CATALOGO[comando]
        if self.modelo.estruturado and not nova.estrutura and not self.modelo.valor:
            self.modelo.valor = self.modelo.corpo()
        chave_anterior = (anterior.estrutura, anterior.modo_valor)
        chave_nova = (nova.estrutura, nova.modo_valor)
        if chave_anterior != chave_nova:
            self.modelo.estados[chave_anterior] = self.modelo.campos
            self.modelo.campos = self.modelo.estados.get(chave_nova, {})
        if nova.estrutura:
            if not anterior.estrutura:
                self.modelo.estruturado = not bool(self.modelo.valor)
        else:
            self.modelo.estruturado = False
        self.modelo.comando = comando
        self.configurar_editor()
        self.alterado()

    def atualizar_valor(self, *_args):
        if self.modelo.estruturado:
            return
        if self.editor is self.multilinha:
            self.modelo.valor = self.editor.toPlainText()
        elif self.editor is self.combo:
            self.modelo.valor = self.editor.currentText()
        else:
            self.modelo.valor = self.editor.text()
        self.alterado()

    def trocar_modo(self, modo):
        if modo == "Texto livre" and self.modelo.estruturado and not self.modelo.valor:
            self.modelo.valor = self.modelo.corpo()
        self.modelo.estruturado = modo == "Campos"
        self.configurar_editor()
        self.alterado()

    def ajustar_altura(self):
        if self.modelo.estruturado:
            margens = self.janela.layout().contentsMargins()
            largura = self.janela.width() - margens.left() - margens.right()
            if self._compacto is False:
                largura -= (self.painel_comando.sizeHint().width() + self.remover.sizeHint().width()
                            + self.janela.layout().horizontalSpacing() * 2)
            self.dinamicos.reorganizar(largura)
            self.pagina_estruturada.layout().activate()
            self.pilha.setFixedHeight(self.pagina_estruturada.sizeHint().height())

    def atualizar_sugestoes(self, opcoes=None):
        if self.modelo.estruturado:
            self.dinamicos.atualizar_contexto(opcoes if opcoes is not None else self.dinamicos.opcoes_colunas, forcar=True)
        posicao = self.combo.lineEdit().cursorPosition()
        inicio = self.combo.lineEdit().selectionStart()
        selecao = self.combo.lineEdit().selectedText()
        with QSignalBlocker(self.combo):
            self.combo.clear()
            self.combo.addItems(self.metadados.sugestoes(self.modelo.comando))
            self.combo.setEditText(self.modelo.valor)
            if inicio >= 0:
                self.combo.lineEdit().setSelection(inicio, len(selecao))
            else:
                self.combo.lineEdit().setCursorPosition(posicao)


class BlocosJanela(TerminalJanela):
    """Monta blocos e reutiliza executar/fechar do apresentador SQL existente.

    A prévia é a entrada somente leitura do mesmo fluxo validado do Terminal.
    Sua interface e inicialização são próprias; o Terminal permanece inalterado.
    """
    def __init__(self, janela):
        self.janela = janela
        self.operacoes = Terminal()
        self.construtor = ConstrutorBlocos()
        self.metadados = MetadadosBlocos()
        self.comando = janela.findChild(QPlainTextEdit, "txtPrevia")
        self.retorno = janela.findChild(QPlainTextEdit, "txtRetorno")
        self.btn_executar = janela.findChild(QPushButton, "btnExecutar")
        self.btn_limpar = janela.findChild(QPushButton, "btnLimpar")
        self.btn_copiar = janela.findChild(QPushButton, "btnCopiarSQL")
        self.btn_metadados = janela.findChild(QPushButton, "btnAtualizarMetadados")
        self.estado_metadados = janela.findChild(QLabel, "labelMetadados")
        self.conteudo = janela.findChild(QWidget, "conteudoBlocos")
        self.layout = janela.findChild(QVBoxLayout, "layoutListaBlocos")
        self.divisor = janela.findChild(QSplitter, "divisorPrincipal")
        self.divisor_resultados = janela.findChild(QSplitter, "divisorResultados")
        self._divisoes_inicializadas = False
        self.loader = QUiLoader(janela)
        self.pasta = Path(__file__).resolve().parents[1]
        self.blocos = []
        self._atualizando_previa = False
        self.insercoes = []
        self.btn_limpar.clicked.connect(self.limpar)
        self.btn_copiar.clicked.connect(self.copiar_sql)
        self.btn_executar.clicked.connect(self.executar)
        self.btn_metadados.clicked.connect(self.atualizar_metadados)
        self.reorganizar()

    def adicionar_bloco(self, indice, comando="SELECT", valor=""):
        janela = self.loader.load(str(self.pasta / "BlocoSQL.ui"), self.conteudo)
        if janela is None:
            raise RuntimeError(f"Erro ao carregar BlocoSQL.ui: {self.loader.errorString()}")
        modelo = self.construtor.inserir(indice, comando, valor)
        bloco = BlocoWidget(janela, modelo, self.metadados, self.atualizar_previa,
                            lambda: self.remover_bloco(bloco), self.loader, self.pasta, self.construtor)
        self.blocos.insert(indice, bloco)
        self.reorganizar()
        self.atualizar_previa()
        return bloco

    def remover_bloco(self, bloco):
        indice = self.blocos.index(bloco)
        self.blocos.pop(indice)
        self.construtor.remover(indice)
        bloco.janela.hide()
        bloco.janela.deleteLater()
        self.reorganizar()
        self.atualizar_previa()

    def reorganizar(self):
        while self.layout.count():
            self.layout.takeAt(0)
        for botao in self.insercoes:
            botao.hide()
            botao.deleteLater()
        self.insercoes = []
        for indice in range(len(self.blocos) + 1):
            botao = self.loader.load(str(self.pasta / "InserirBloco.ui"), self.conteudo)
            if botao is None:
                raise RuntimeError(f"Erro ao carregar InserirBloco.ui: {self.loader.errorString()}")
            botao.clicked.connect(lambda _checked=False, indice=indice: self.adicionar_bloco(indice))
            self.layout.addWidget(botao, 0, Qt.AlignmentFlag.AlignHCenter)
            botao.show()
            self.insercoes.append(botao)
            if indice < len(self.blocos):
                self.layout.addWidget(self.blocos[indice].janela)
                self.blocos[indice].janela.show()
        self.layout.addStretch()

    def atualizar_previa(self):
        if self._atualizando_previa:
            return
        self._atualizando_previa = True
        try:
            opcoes = self.construtor.colunas_disponiveis(self.metadados)
            for bloco in self.blocos:
                bloco.dinamicos.atualizar_contexto(opcoes)
            self.comando.setPlainText(self.construtor.gerar_sql())
        finally:
            self._atualizando_previa = False

    def limpar(self):
        for bloco in self.blocos:
            bloco.janela.hide()
            bloco.janela.deleteLater()
        self.blocos.clear()
        self.construtor.limpar()
        self.reorganizar()
        self.atualizar_previa()

    def executar(self):
        """Completa SELECT/FROM com blocos visíveis antes de enviar a consulta."""
        for indice, comando, valor in self.construtor.blocos_faltantes():
            self.adicionar_bloco(indice, comando, valor)
        super().executar()
        blocos = self.construtor.blocos
        if blocos and blocos[0].comando in DEPENDENTES and self.retorno.toPlainText().startswith(("ERRO", "ERROR")):
            self.retorno.appendPlainText(
                f"\nDica: {blocos[0].comando} não funciona sozinho. "
                "Comece com um bloco SELECT e um bloco FROM com a tabela.")

    def copiar_sql(self):
        QApplication.clipboard().setText(self.comando.toPlainText())

    def ao_abrir(self):
        if not self._divisoes_inicializadas:
            self.janela.centralWidget().layout().activate()
            largura, altura = self.divisor.width(), self.divisor_resultados.height()
            self.divisor.setSizes([int(largura * .6), int(largura * .4)])
            self.divisor_resultados.setSizes([altura // 2, altura // 2])
            for divisor in (self.divisor, self.divisor_resultados):
                divisor.setStretchFactor(0, 1)
                divisor.setStretchFactor(1, 1)
            self._divisoes_inicializadas = True
        self.atualizar_metadados()

    def atualizar_metadados(self):
        resultado = self.metadados.atualizar()
        if resultado.erro:
            self.estado_metadados.setText("Metadados indisponíveis. Os valores podem ser digitados livremente.")
            self.estado_metadados.setToolTip(resultado.erro)
            return
        opcoes = self.construtor.colunas_disponiveis(self.metadados)
        for bloco in self.blocos:
            bloco.atualizar_sugestoes(opcoes)
        self.atualizar_previa()
        quantidade = sum(len(nomes) for nomes in self.metadados.dados.values())
        self.estado_metadados.setText(f"Metadados atualizados: {quantidade} sugestões disponíveis.")
        self.estado_metadados.setToolTip("")

    def fechar(self):
        super().fechar()
        self.metadados.fechar()
