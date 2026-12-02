"""Consulta montada em blocos com nomes do dia a dia; o resultado acompanha cada mudança."""
from functools import partial

from PySide6.QtCore import QDate, QSignalBlocker, QSize, Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDateEdit, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QMenu, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QSplitter, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from src.Interface.tabela_visual import PROPORCAO, estilizar_tabela
from src.Interface.visual import CORES, TELAS, capa_tela, icone
from src.Operacoes.consulta_visual import (
    CONSULTA_VISOES, EXEMPLOS, FONTES, OPERADORES, Consulta, Filtro, consulta_exemplo, fontes_das_visoes, ler_valor,
    mostrar,
)
from src.Operacoes.terminal import Terminal

LIMITE_LINHAS = 500
GRUPOS_FONTES = (("tabela", "Tabelas"), ("visao", "Visões"), ("materializada", "Visões materializadas"))
AJUDA_VALOR = {"numero": "Digite um número", "duracao": "Ex.: 3:30", "texto": "Escolha ou digite"}
REDONDAS = {"Artista", "Usuário", "Dono"}


class Seletor(QComboBox):
    """Rolar a lista de blocos não pode trocar a opção sob o mouse."""
    def __init__(self, opcoes=(), atual=None):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        for chave, texto in opcoes:
            self.addItem(texto, chave)
        self.setCurrentIndex(max(0, self.findData(atual)))

    def wheelEvent(self, evento):
        evento.ignore()


class BlocosVisualJanela:
    def __init__(self, janela):
        self.janela = janela
        self.operacoes = Terminal()
        self.fontes = dict(FONTES)
        self.consulta = self.nova_consulta("musicas")
        self.valores = {}
        self.avisos = []
        self.layout = janela.findChild(QVBoxLayout, "layoutListaBlocos")
        self.area = janela.findChild(QScrollArea, "areaBlocos")
        self.conteudo = janela.findChild(QWidget, "conteudoBlocos")
        self.capa = janela.findChild(QLabel, "capaResultado")
        self.titulo = janela.findChild(QLabel, "tituloTela")
        self.subtitulo = janela.findChild(QLabel, "subtituloTela")
        self.quantidade = janela.findChild(QLabel, "quantidadeResultado")
        self.aviso = janela.findChild(QLabel, "avisoResultado")
        self.tabela = janela.findChild(QTableWidget, "tabelaResultado")
        self.painel_sql = janela.findChild(QWidget, "painelPrevia")
        self.sql = janela.findChild(QPlainTextEdit, "txtPrevia")
        self.btn_sql = janela.findChild(QPushButton, "btnVerSQL")
        self.btn_relatorio = janela.findChild(QPushButton, "btnAtualizarRelatorio")
        self.btn_exemplos = janela.findChild(QPushButton, "btnExemplos")
        self.btn_limpar = janela.findChild(QPushButton, "btnLimpar")
        self.btn_copiar = janela.findChild(QPushButton, "btnCopiarSQL")
        self.divisor = janela.findChild(QSplitter, "divisorPrincipal")
        self.divisor_resultados = janela.findChild(QSplitter, "divisorResultados")
        self._divisoes_inicializadas = False

        for rotulo in (self.titulo, self.subtitulo, self.aviso, self.quantidade):
            rotulo.setMinimumWidth(0)
            rotulo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.titulo.setWordWrap(True)
        self.subtitulo.setWordWrap(True)
        self.aviso.setWordWrap(True)
        for nome in ("labelBlocos", "labelPrevia"):
            titulo = janela.findChild(QLabel, nome)
            titulo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            titulo.parentWidget().layout().itemAt(0).layout().setStretch(0, 1)
        self.quantidade.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.capa.setFixedSize(72, 72)
        janela.findChild(QHBoxLayout, "linhaCabecalho").setSpacing(16)
        self.layout.setSpacing(6)
        self.tabela.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        estilizar_tabela(self.tabela, {})
        self.painel_sql.hide()
        for botao in (self.btn_exemplos, self.btn_limpar):
            botao.setIcon(QIcon())
        self.btn_relatorio.setToolTip("Executa o procedimento que recalcula as visões materializadas")

        # Espera uma pausa na digitação antes de consultar o banco.
        self.espera = QTimer(janela)
        self.espera.setSingleShot(True)
        self.espera.setInterval(250)
        self.espera.timeout.connect(self.atualizar)
        self.menu_exemplos = QMenu(self.btn_exemplos)
        self.btn_exemplos.setMenu(self.menu_exemplos)
        self.btn_limpar.clicked.connect(lambda: self.abrir_consulta(self.nova_consulta(self.chave_fonte())))
        self.btn_sql.toggled.connect(self.mostrar_sql)
        self.btn_copiar.clicked.connect(lambda: QApplication.clipboard().setText(self.sql.toPlainText()))
        self.btn_relatorio.clicked.connect(self.atualizar_relatorios)
        self.montar_exemplos()
        self.montar_blocos()
        self.mostrar_cabecalho()

    # Consulta

    def nova_consulta(self, chave):
        fonte = self.fontes[chave]
        primeiro = next(nome for nome, campo in fonte.campos.items() if campo.inicial)
        return Consulta(fonte, ordem=primeiro)

    def chave_fonte(self):
        return next((chave for chave, fonte in self.fontes.items() if fonte is self.consulta.fonte), "musicas")

    def abrir_consulta(self, consulta):
        self.consulta = consulta
        self.montar_blocos()
        self.atualizar()

    def mudar(self, **valores):
        """Muda a estrutura da consulta: refaz os blocos e mostra o resultado na hora."""
        for nome, valor in valores.items():
            setattr(self.consulta, nome, valor)
        self.consulta.ajustar_ordem()
        self.montar_blocos()
        self.atualizar()

    # Blocos

    def montar_blocos(self):
        foco = QApplication.focusWidget()
        nome_foco = foco.objectName() if foco is not None and self.conteudo.isAncestorOf(foco) else ""
        rolagem = self.area.verticalScrollBar().value()
        while self.layout.count():
            item = self.layout.takeAt(0)
            if item.widget() is not None:
                item.widget().hide()
                item.widget().setObjectName("")
                # Nomes antigos não podem ser achados até a exclusão adiada.
                for filho in item.widget().findChildren(QWidget):
                    filho.setObjectName("")
                item.widget().deleteLater()
        self.avisos = []
        c = self.consulta
        self.bloco_mostrar()
        if not c.grupo:
            self.bloco_colunas()
        for indice, filtro in enumerate(c.filtros):
            self.bloco_filtro(indice, filtro)
        if c.grupo:
            self.bloco_grupo()
        if c.ordem:
            self.bloco_ordem()
        if c.limite:
            self.bloco_limite()
        self.botoes_adicionar()
        self.layout.addStretch()
        if nome_foco and (novo := self.conteudo.findChild(QWidget, nome_foco)) is not None:
            novo.setFocus()
        self.area.verticalScrollBar().setValue(rolagem)

    def bloco(self, tipo, traco, titulo, remover=None):
        quadro = QFrame()
        quadro.setObjectName("blocoVisual")
        quadro.setProperty("tipo", tipo)
        quadro.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        externo = QVBoxLayout(quadro)
        externo.setContentsMargins(12, 8, 8, 12)
        externo.setSpacing(6)
        topo = QHBoxLayout()
        topo.setSpacing(8)
        desenho = QLabel()
        desenho.setPixmap(icone(traco, CORES["texto"]).pixmap(18, 18))
        rotulo = QLabel(titulo)
        rotulo.setObjectName("tituloBloco")
        topo.addWidget(desenho)
        topo.addWidget(rotulo)
        topo.addStretch()
        botao = QPushButton()
        botao.setObjectName("removerBloco")
        botao.setFixedSize(28, 28)
        if remover is not None:
            botao.setIcon(icone("fechar", CORES["texto"]))
            botao.setIconSize(QSize(16, 16))
            botao.setToolTip(f"Remover {titulo.lower()}")
            botao.setAccessibleName(botao.toolTip())
            botao.setCursor(Qt.CursorShape.PointingHandCursor)
            botao.clicked.connect(lambda: remover())
        else:
            botao.setEnabled(False)
        topo.addWidget(botao)
        externo.addLayout(topo)
        self.layout.addWidget(quadro)
        return externo

    def seletor(self, nome, descricao, opcoes, atual, ao_mudar):
        seletor = Seletor(opcoes, atual)
        seletor.setObjectName(nome)
        seletor.setAccessibleName(descricao)
        # activated só dispara por escolha do usuário, nunca ao montar o bloco.
        seletor.activated.connect(lambda _indice: ao_mudar(seletor.currentData()))
        return seletor

    def linha(self, externo, *widgets):
        linha = QHBoxLayout()
        linha.setContentsMargins(0, 0, 4, 0)
        linha.setSpacing(8)
        for widget in widgets:
            linha.addWidget(widget, 0 if isinstance(widget, QLabel) else 1)
        externo.addLayout(linha)

    def bloco_mostrar(self):
        externo = self.bloco("mostrar", "busca", "Mostrar")
        seletor = self.seletor("escolhaFonte", "O que mostrar", (), None,
                               lambda chave: self.abrir_consulta(self.nova_consulta(chave)))
        for tipo, titulo in GRUPOS_FONTES:
            fontes = [(chave, fonte) for chave, fonte in self.fontes.items() if fonte.tipo == tipo]
            if fontes:
                seletor.addItem(titulo)
                seletor.model().item(seletor.count() - 1).setEnabled(False)
            for chave, fonte in fontes:
                seletor.addItem(icone(TELAS[fonte.tela][3], CORES["texto"]), fonte.titulo, chave)
        seletor.setMaxVisibleItems(16)
        seletor.setCurrentIndex(seletor.findData(self.chave_fonte()))
        self.linha(externo, seletor)

    def bloco_colunas(self):
        externo = self.bloco("mostrar", "lista", "Com as colunas")
        grade = QGridLayout()
        grade.setContentsMargins(0, 0, 4, 0)
        grade.setSpacing(6)
        for indice, (nome, campo) in enumerate(self.consulta.fonte.campos.items()):
            ficha = QPushButton(campo.rotulo)
            ficha.setObjectName(f"coluna_{nome}")
            ficha.setProperty("papel", "ficha")
            ficha.setCheckable(True)
            ficha.setChecked(nome in self.consulta.campos)
            ficha.setCursor(Qt.CursorShape.PointingHandCursor)
            ficha.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            ficha.setToolTip(campo.rotulo)
            ficha.toggled.connect(partial(self.alternar_coluna, nome, ficha))
            grade.addWidget(ficha, *divmod(indice, 3))
        for coluna in range(3):
            grade.setColumnStretch(coluna, 1)
        externo.addLayout(grade)

    def alternar_coluna(self, nome, ficha, marcada):
        escolhidas = set(self.consulta.campos) ^ {nome}
        if not escolhidas:
            # Uma consulta precisa de pelo menos uma coluna.
            with QSignalBlocker(ficha):
                ficha.setChecked(True)
            return
        self.consulta.campos = [n for n in self.consulta.fonte.campos if n in escolhidas]
        self.atualizar()

    def bloco_filtro(self, indice, filtro):
        c = self.consulta
        titulo = "Somente se" if indice == 0 else ("E também se" if c.todas else "Ou se")
        externo = self.bloco("filtrar", "funil", titulo, lambda: self.remover_filtro(filtro))
        if indice == 1:
            self.linha(externo, self.seletor(
                "combinar", "Como combinar as condições",
                ((True, "Todas as condições valem"), (False, "Basta uma condição valer")), c.todas,
                lambda todas: self.mudar(todas=todas)))
        tipo = c.fonte.campos[filtro.campo].tipo
        self.linha(
            externo,
            self.seletor(f"filtro{indice}_campo", "Campo do filtro",
                         [(n, campo.rotulo) for n, campo in c.fonte.campos.items()], filtro.campo,
                         lambda nome: self.mudar_filtro(filtro, nome)),
            self.seletor(f"filtro{indice}_operador", "Comparação", [(o, o) for o in OPERADORES[tipo]], filtro.operador,
                         lambda operador: self.mudar_filtro(filtro, operador=operador)))
        if OPERADORES[tipo][filtro.operador].startswith("IS"):
            return
        editor = self.editor_valor(filtro, tipo)
        editor.setObjectName(f"filtro{indice}_valor")
        editor.setAccessibleName("Valor do filtro")
        self.linha(externo, editor)
        aviso = QLabel(AJUDA_VALOR.get(tipo, ""))
        aviso.setObjectName("avisoFiltro")
        aviso.setWordWrap(True)
        externo.addWidget(aviso)
        self.avisos.append((filtro, tipo, aviso))
        self.conferir_filtros()

    def editor_valor(self, filtro, tipo):
        def digitado(texto):
            filtro.valor = texto
            self.conferir_filtros()
            self.espera.start()

        if tipo in ("data", "data_hora"):
            editor = QDateEdit(QDate.fromString(filtro.valor, Qt.DateFormat.ISODate))
            editor.setCalendarPopup(True)
            editor.setDisplayFormat("dd/MM/yyyy")
            editor.wheelEvent = lambda evento: evento.ignore()
            editor.dateChanged.connect(lambda data: digitado(data.toString(Qt.DateFormat.ISODate)))
            return editor
        if tipo == "texto" and filtro.operador in ("é", "não é"):
            editor = Seletor([(v, v) for v in self.valores_do_campo(filtro.campo)])
            editor.setEditable(True)
            editor.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            editor.setEditText(filtro.valor)
            editor.lineEdit().setPlaceholderText(AJUDA_VALOR[tipo])
            editor.lineEdit().setCursorPosition(0)
            editor.editTextChanged.connect(digitado)
            return editor
        editor = QLineEdit(filtro.valor)
        editor.setPlaceholderText(AJUDA_VALOR[tipo])
        editor.textChanged.connect(digitado)
        return editor

    def conferir_filtros(self):
        """Explica por que um filtro incompleto ainda não mudou o resultado."""
        for filtro, tipo, aviso in self.avisos:
            vazio = not str(filtro.valor).strip()
            invalido = ler_valor(tipo, filtro.valor) is None
            aviso.setText("Preencha para aplicar este filtro." if vazio else
                          f"Valor inválido. {AJUDA_VALOR.get(tipo, '')}" if invalido else "")
            aviso.setVisible(invalido)

    def novo_filtro(self):
        nome = next(iter(self.consulta.fonte.campos))
        filtro = Filtro(nome, "")
        self.consulta.filtros.append(filtro)
        self.mudar_filtro(filtro, nome)
        editor = self.conteudo.findChild(QWidget, f"filtro{len(self.consulta.filtros) - 1}_campo")
        editor.setFocus()
        QTimer.singleShot(0, self.janela, lambda: self.area.ensureWidgetVisible(editor)
                          if self.conteudo.findChild(QWidget, editor.objectName()) is editor else None)

    def mudar_filtro(self, filtro, campo=None, operador=None):
        if campo is not None:
            tipo = self.consulta.fonte.campos[campo].tipo
            filtro.campo = campo
            filtro.operador = next(iter(OPERADORES[tipo]))
            filtro.valor = QDate.currentDate().toString(Qt.DateFormat.ISODate) if tipo.startswith("data") else ""
        if operador is not None:
            filtro.operador = operador
        self.mudar()

    def remover_filtro(self, filtro):
        self.consulta.filtros = [f for f in self.consulta.filtros if f is not filtro]
        self.mudar()

    def bloco_grupo(self):
        c = self.consulta
        externo = self.bloco("agrupar", "grafico", "Agrupar",
                             lambda: self.mudar(grupo="", medida="contagem"))
        self.linha(externo, QLabel("Calcular"), self.seletor(
            "escolhaMedida", "O que calcular", [(chave, m[0]) for chave, m in c.medidas().items()], c.medida,
            lambda medida: self.mudar(medida=medida)))
        self.linha(externo, QLabel("para cada"), self.seletor(
            "escolhaGrupo", "Agrupar por", [(n, campo.rotulo) for n, campo in c.fonte.campos.items()], c.grupo,
            lambda grupo: self.mudar(grupo=grupo)))

    def bloco_ordem(self):
        c = self.consulta
        externo = self.bloco("ordenar", "ordem", "Em ordem de", lambda: self.mudar(ordem="", decrescente=False))
        self.linha(
            externo,
            self.seletor("escolhaOrdem", "Ordenar por", c.opcoes_ordem().items(), c.ordem,
                         lambda ordem: self.mudar(ordem=ordem)),
            self.seletor("escolhaDirecao", "Direção", ((False, "Crescente"), (True, "Decrescente")),
                         c.decrescente, lambda direcao: self.mudar(decrescente=direcao)))

    def bloco_limite(self):
        externo = self.bloco("limitar", "etiqueta", "Só os primeiros", lambda: self.mudar(limite=0))
        self.linha(externo, self.seletor("escolhaLimite", "Quantidade de linhas",
                                         [(n, f"{n} resultados") for n in (3, 5, 10, 20, 50)], self.consulta.limite,
                                         lambda limite: self.mudar(limite=limite)))

    def botoes_adicionar(self):
        c = self.consulta
        primeiro = next(iter(c.fonte.campos))
        grupo = next((n for n in ("genero", "artista", "plano", "visibilidade") if n in c.fonte.campos), primeiro)
        opcoes = [("Filtrar", "funil", self.novo_filtro)]
        if not c.grupo:
            opcoes.append(("Agrupar", "grafico",
                           lambda: self.mudar(grupo=grupo, medida="contagem", ordem="medida", decrescente=True)))
        if not c.ordem:
            opcoes.append(("Ordenar", "ordem", lambda: self.mudar(ordem=next(iter(c.opcoes_ordem())))))
        if not c.limite:
            opcoes.append(("Limitar", "etiqueta", lambda: self.mudar(limite=10)))
        quadro = QWidget()
        grade = QGridLayout(quadro)
        grade.setContentsMargins(0, 6, 0, 0)
        grade.setSpacing(8)
        for indice, (texto, traco, acao) in enumerate(opcoes):
            botao = QPushButton(texto)
            botao.setObjectName(f"adicionar_{texto.lower()}")
            botao.setProperty("papel", "adicionar")
            botao.setIcon(icone("mais", CORES["texto2"], CORES["texto"]))
            botao.setCursor(Qt.CursorShape.PointingHandCursor)
            botao.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            botao.clicked.connect(lambda _marcado=False, acao=acao: acao())
            grade.addWidget(botao, *divmod(indice, 2))
        grade.setColumnStretch(0, 1)
        grade.setColumnStretch(1, 1)
        self.layout.addWidget(quadro)

    def montar_exemplos(self):
        self.menu_exemplos.clear()
        for pergunta, chave, argumentos in EXEMPLOS:
            if chave in self.fontes:
                self.menu_exemplos.addAction(pergunta, lambda chave=chave, argumentos=argumentos: self.abrir_consulta(
                    consulta_exemplo(self.fontes[chave], argumentos)))

    def valores_do_campo(self, nome):
        chave = (self.chave_fonte(), nome)
        if chave not in self.valores:
            resultado = self.operacoes.executar(self.consulta.sql_valores(nome))
            if resultado.erro:
                return []
            self.valores[chave] = [str(linha[0]) for linha in resultado.linhas]
        return self.valores[chave]

    # Resultado

    def mostrar_cabecalho(self):
        fonte = self.consulta.fonte
        self.capa.setPixmap(capa_tela(fonte.tela, 72))
        self.titulo.setText(self.consulta.titulo())
        tipo = {"visao": "Visão do banco", "materializada": "Visão materializada"}.get(fonte.tipo, "")
        self.subtitulo.setText(". ".join(filter(None, (tipo, self.consulta.descricao()))))
        self.subtitulo.setVisible(bool(self.subtitulo.text()))
        self.btn_relatorio.setVisible(fonte.tipo == "materializada")
        painel = self.janela.findChild(QWidget, "painelRetorno")
        painel.setStyleSheet(
            "#painelRetorno { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, "
            f"stop:0 {TELAS[fonte.tela][4]}, stop:0.45 {CORES['painel']}, stop:1 {CORES['painel']}); }}")

    def atualizar(self):
        self.espera.stop()
        sql = self.consulta.sql()
        self.sql.setPlainText(sql)
        self.mostrar_cabecalho()
        resultado = self.operacoes.executar(sql)
        self.aviso.setVisible(bool(resultado.erro) or not resultado.linhas)
        if resultado.erro:
            self.tabela.setRowCount(0)
            self.tabela.setColumnCount(0)
            self.quantidade.setText("")
            self.aviso.setText("Não foi possível consultar o banco. Confira se o PostgreSQL está ligado.")
            self.aviso.setToolTip(resultado.erro)
            return
        self.aviso.setToolTip("")
        self.aviso.setText("Nada encontrado. Mude ou remova um filtro para ver mais resultados.")
        total = len(resultado.linhas)
        fonte = self.consulta.fonte
        nome = (("linha", "linhas") if self.consulta.grupo else (fonte.singular, fonte.plural))[total != 1]
        self.quantidade.setText(f"{total} {nome}" + (
            f", mostrando {LIMITE_LINHAS}" if total > LIMITE_LINHAS else ""))
        self.preencher(self.consulta.colunas(), resultado.linhas[:LIMITE_LINHAS])

    def preencher(self, colunas, linhas):
        tabela = self.tabela
        tabela.setUpdatesEnabled(False)
        try:
            tabela.clear()
            tabela.setColumnCount(len(colunas))
            tabela.setHorizontalHeaderLabels([titulo for titulo, _ in colunas])
            tabela.setRowCount(len(linhas))
            tabela.itemDelegate().capa = (
                (0, 0, colunas[0][0] in REDONDAS) if colunas[0][1] == "texto" else None)
            # Totais (consulta agrupada ou relatório) ganham uma barra proporcional.
            com_barra = colunas[-1][1] in ("numero", "duracao") and (
                self.consulta.grupo or self.consulta.fonte.tipo == "materializada")
            maior = max((linha[-1] or 0 for linha in linhas), default=0) if com_barra else 0
            for i, linha in enumerate(linhas):
                for j, (valor, (_titulo, tipo)) in enumerate(zip(linha, colunas)):
                    item = QTableWidgetItem(mostrar(valor, tipo))
                    if tipo == "texto":
                        item.setToolTip(item.text())
                    if j == len(colunas) - 1 and maior > 0:
                        item.setData(PROPORCAO, float((valor or 0) / maior))
                    tabela.setItem(i, j, item)
            for j, (_titulo, tipo) in enumerate(colunas):
                # O nome principal aparece inteiro; as demais colunas de texto dividem o resto.
                outras = any(t == "texto" for _, t in colunas[1:]) or com_barra
                estreita = (j == 0 or tipo != "texto") and outras and not (com_barra and j == len(colunas) - 1)
                tabela.horizontalHeader().setSectionResizeMode(
                    j, QHeaderView.ResizeMode.ResizeToContents if estreita else QHeaderView.ResizeMode.Stretch)
        finally:
            tabela.setUpdatesEnabled(True)
        tabela.scrollToTop()

    def mostrar_sql(self, visivel):
        self.btn_sql.setText("Ocultar SQL" if visivel else "Ver SQL")
        self.btn_sql.setIcon(icone("terminal", CORES["fundo" if visivel else "texto"]))
        self.painel_sql.setVisible(visivel)

    def atualizar_relatorios(self):
        resultado = self.operacoes.executar("CALL public.pr_atualizar_materializadas()")
        self.valores.clear()
        self.atualizar()
        if resultado.erro:
            self.aviso.setText("Não foi possível atualizar os relatórios.")
            self.aviso.setToolTip(resultado.erro)
            self.aviso.show()

    # Ciclo da tela

    def ao_abrir(self):
        if not self._divisoes_inicializadas:
            self.janela.centralWidget().layout().activate()
            largura, altura = self.divisor.width(), self.divisor_resultados.height()
            self.divisor.setSizes([int(largura * .4), int(largura * .6)])
            self.divisor_resultados.setSizes([int(altura * .6), int(altura * .4)])
            self.divisor.setStretchFactor(0, 2)
            self.divisor.setStretchFactor(1, 3)
            self._divisoes_inicializadas = True
        # Outras telas podem ter mudado os dados desde a última visita.
        self.valores.clear()
        resultado = self.operacoes.executar(CONSULTA_VISOES)
        if not resultado.erro:
            chave = self.chave_fonte()
            self.fontes = {**FONTES, **fontes_das_visoes(resultado.linhas)}
            if chave not in self.fontes:
                self.consulta = self.nova_consulta("musicas")
            elif self.fontes[chave] == self.consulta.fonte:
                self.consulta.fonte = self.fontes[chave]
            else:
                # A visão foi recriada com outras colunas: a consulta antiga não serve mais.
                self.consulta = self.nova_consulta(chave)
            self.montar_exemplos()
            self.montar_blocos()
        self.atualizar()

    def fechar(self):
        self.espera.stop()
        self.operacoes.fechar()
