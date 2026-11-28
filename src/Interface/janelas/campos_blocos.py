"""Apresentadores genéricos dos campos definidos no catálogo de blocos."""
from contextlib import ExitStack

from PySide6.QtCore import QDate, QDateTime, QSignalBlocker, Qt
from PySide6.QtWidgets import QComboBox, QDateEdit, QDateTimeEdit, QLabel, QStackedWidget

from src.Operacoes.blocos import CATALOGO
from src.Operacoes.campos_blocos import (
    ACOES_ALTER, ESTRUTURAS, INTERVALOS, LISTAS, MODOS_VALOR, PADROES, SEM_VALOR, TIPOS_SQL,
    OpcaoColuna, comparadores_compativeis, ler_relacao, literal_sql, tipos_compativeis,
)


class CampoEditor:
    def __init__(self, janela, definicao, mudou):
        self.janela, self.definicao, self.mudou = janela, definicao, mudou
        self.rotulo = janela.findChild(QLabel, "labelCampo")
        self.modo = janela.findChild(QComboBox, "comboModoCampo")
        self.combo = janela.findChild(QComboBox, "comboCampo")
        self.data = janela.findChild(QDateEdit, "dataCampo")
        self.data_hora = janela.findChild(QDateTimeEdit, "dataHoraCampo")
        self.pilha = janela.findChild(QStackedWidget, "pilhaCampo")
        self.rotulo.setText(definicao.rotulo)
        self.modo.addItems(MODOS_VALOR)
        self.modo.setVisible(definicao.tipo == "valor")
        self.editor = self.combo
        self.combo.currentIndexChanged.connect(self.notificar)
        self.combo.editTextChanged.connect(self.notificar)
        self.data.dateChanged.connect(self.notificar)
        self.data_hora.dateTimeChanged.connect(self.notificar)
        self.modo.currentTextChanged.connect(lambda _texto: self.mudou(definicao.nome, True))

    def notificar(self, *_args):
        self.mudou(self.definicao.nome, False)

    def valor(self):
        if self.editor is self.data:
            return self.data.date().toString("yyyy-MM-dd")
        if self.editor is self.data_hora:
            return self.data_hora.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        return self.combo.currentText() if self.combo.isEditable() else self.combo.currentData()

    def configurar(self, valor, opcoes=(), editavel=True, tipo="combo", modo=None):
        posicao = self.combo.lineEdit().cursorPosition() if self.combo.isEditable() else 0
        selecao = self.combo.lineEdit().selectedText() if self.combo.isEditable() else ""
        inicio = self.combo.lineEdit().selectionStart() if self.combo.isEditable() else -1
        with ExitStack() as pilha:
            for widget in (self.combo, self.data, self.data_hora, self.modo):
                pilha.enter_context(QSignalBlocker(widget))
            if modo:
                self.modo.setCurrentText(modo)
            self.editor = {"data": self.data, "data_hora": self.data_hora}.get(tipo, self.combo)
            self.pilha.setCurrentWidget(self.editor.parentWidget())
            if self.editor is self.data:
                data = QDate.fromString(str(valor or ""), "yyyy-MM-dd")
                self.data.setDate(data if data.isValid() else QDate.currentDate())
            elif self.editor is self.data_hora:
                data = QDateTime.fromString(str(valor or ""), "yyyy-MM-dd HH:mm:ss")
                self.data_hora.setDateTime(data if data.isValid() else QDateTime.currentDateTime())
            else:
                self.combo.setEditable(editavel)
                self.combo.clear()
                for opcao in opcoes:
                    self.combo.addItem(opcao.rotulo if isinstance(opcao, OpcaoColuna) else str(opcao), opcao)
                if editavel:
                    self.combo.setEditText(str(valor or ""))
                    self.combo.lineEdit().setInputMethodHints(
                        Qt.InputMethodHint.ImhFormattedNumbersOnly if tipo == "numero" else Qt.InputMethodHint.ImhNone)
                    if inicio >= 0:
                        self.combo.lineEdit().setSelection(inicio, len(selecao))
                    else:
                        self.combo.lineEdit().setCursorPosition(posicao)
                else:
                    indice = next((i for i in range(self.combo.count()) if self.combo.itemData(i) == valor), -1)
                    # Uma alteração de alias mantém a coluna física se ela for inequívoca.
                    if indice < 0 and isinstance(valor, OpcaoColuna):
                        candidatas = [i for i in range(self.combo.count())
                                      if isinstance(self.combo.itemData(i), OpcaoColuna)
                                      and self.combo.itemData(i).coluna.chave == valor.coluna.chave]
                        if len(candidatas) == 1:
                            indice = candidatas[0]
                    if indice < 0 and valor is None and self.combo.count():
                        indice = 0
                    self.combo.setCurrentIndex(indice)


class CamposDinamicos:
    def __init__(self, bloco, pagina, layout, loader, pasta):
        self.bloco, self.pagina, self.layout = bloco, pagina, layout
        self.loader, self.pasta = loader, pasta
        self.modelo, self.metadados = bloco.modelo, bloco.metadados
        self.campos = {}
        self.estrutura = ""
        self.opcoes_colunas = []
        self.carregando = False
        self._posicoes = None

    def reorganizar(self, largura):
        """Apenas apresentação: distribui campos visíveis em linhas que caibam."""
        espaco = self.layout.horizontalSpacing()
        visiveis = [(nome, campo.janela.minimumSizeHint().width()) for nome, campo in self.campos.items()
                    if not campo.janela.isHidden()]
        limite = len(visiveis)
        while True:
            posicoes, larguras = [], {}
            linha, coluna, ocupado = 0, 0, 0
            for nome, minimo in visiveis:
                if coluna and (coluna >= limite or ocupado + espaco + minimo > largura):
                    linha, coluna, ocupado = linha + 1, 0, 0
                posicoes.append((nome, linha, coluna))
                larguras[coluna] = max(larguras.get(coluna, 0), minimo)
                ocupado += minimo + (espaco if coluna else 0)
                coluna += 1
            if sum(larguras.values()) + espaco * max(0, len(larguras) - 1) <= largura or len(larguras) <= 1:
                break
            limite = len(larguras) - 1
        if posicoes == self._posicoes:
            return
        self._posicoes = posicoes
        for coluna in range(self.layout.columnCount()):
            self.layout.setColumnStretch(coluna, 0)
        for nome, linha, coluna in posicoes:
            self.layout.addWidget(self.campos[nome].janela, linha, coluna)
            self.layout.setColumnStretch(coluna, 1)
        self.layout.invalidate()

    def reconstruir(self):
        estrutura = CATALOGO[self.modelo.comando].estrutura
        if estrutura != self.estrutura:
            while self.layout.count():
                item = self.layout.takeAt(0)
                if item.widget():
                    item.widget().hide()
                    item.widget().deleteLater()
            self.campos = {}
            self._posicoes = None
            self.estrutura = estrutura
            for definicao in ESTRUTURAS[estrutura]:
                janela = self.loader.load(str(self.pasta / "CampoBloco.ui"), self.pagina)
                if janela is None:
                    raise RuntimeError(f"Erro ao carregar CampoBloco.ui: {self.loader.errorString()}")
                campo = CampoEditor(janela, definicao, self.mudou)
                self.campos[definicao.nome] = campo
                self.layout.addWidget(janela, definicao.linha, definicao.coluna)
                janela.show()
        self.atualizar_dependencias()

    def atualizar_contexto(self, opcoes, forcar=False):
        if forcar or opcoes != self.opcoes_colunas:
            self.opcoes_colunas = list(opcoes)
            if self.modelo.estruturado:
                self.atualizar_dependencias()

    def mudou(self, nome, modo):
        if self.carregando:
            return
        campo, valores = self.campos[nome], self.modelo.campos
        if modo:
            anterior = valores.get("modo_" + nome, CATALOGO[self.modelo.comando].modo_valor)
            cache = valores.setdefault("_valores_por_modo", {})
            cache[(nome, anterior)] = valores.get(nome, "")
            novo = campo.modo.currentText()
            valores["modo_" + nome] = novo
            valores[nome] = cache.get((nome, novo), None if novo == "Coluna" else "")
        else:
            valores[nome] = campo.valor()
        if modo or nome not in ("valor1", "valor2", "quantidade", "novo_nome", "tipo", "alias"):
            self.atualizar_dependencias()
        self.bloco.alterado()

    def configurar(self, nome, opcoes=(), editavel=True, tipo="combo", padrao=None, modo=None):
        campo = self.campos[nome]
        valor = self.modelo.campos.get(nome, padrao)
        campo.configurar(valor, opcoes, editavel, tipo, modo)
        self.modelo.campos[nome] = campo.valor()

    def opcoes_da_tabela(self):
        relacao = ler_relacao(self.modelo.campos.get("tabela", ""))
        if relacao is None:
            return []
        esquema, tabela, _alias = relacao
        return [OpcaoColuna(c) for c in self.metadados.colunas
                if c.tabela == tabela and (c.esquema == esquema if esquema else c.visivel)]

    def configurar_valor(self, nome, coluna, comparador):
        valores = self.modelo.campos
        modo = valores.setdefault("modo_" + nome, CATALOGO[self.modelo.comando].modo_valor)
        if modo == "Coluna":
            opcoes = [o for o in self.opcoes_colunas if coluna is None or tipos_compativeis(coluna, o.coluna)]
            self.configurar(nome, opcoes, editavel=False, modo=modo)
            return
        if modo == "Expressão SQL":
            self.configurar(nome, modo=modo)
            return
        familia = coluna.familia if coluna else "texto"
        if familia in ("data", "data_hora") and comparador not in LISTAS:
            self.configurar(nome, tipo=familia, modo=modo)
            return
        if familia == "booleano" and comparador not in LISTAS:
            valor = str(valores.get(nome, "TRUE")).upper()
            valores[nome] = valor if valor in ("TRUE", "FALSE") else "TRUE"
            self.configurar(nome, ("TRUE", "FALSE"), editavel=False, modo=modo)
            return
        opcoes = self.metadados.valores_distintos(coluna) if coluna else []
        if comparador in PADROES:
            opcoes = list(dict.fromkeys(padrao for v in opcoes for padrao in (f"%{v}%", f"{v}%", f"%{v}", v)))[:30]
        elif comparador in LISTAS and familia == "texto":
            opcoes = [literal_sql(v) for v in opcoes]
        self.configurar(nome, opcoes, tipo="numero" if familia == "numero" and comparador not in LISTAS else "combo", modo=modo)

    def atualizar_dependencias(self):
        if not self.estrutura:
            return
        self.carregando = True
        try:
            for nome, campo in self.campos.items():
                campo.janela.setVisible(True)
                tipo = campo.definicao.tipo
                if tipo == "coluna":
                    self.configurar(nome, self.opcoes_colunas, editavel=False)
                elif tipo == "tabela":
                    self.configurar(nome, self.metadados.sugestoes(self.modelo.comando))
                elif tipo == "direcao":
                    self.configurar(nome, ("ASC", "DESC"), editavel=False, padrao="ASC")
                elif tipo == "numero":
                    self.configurar(nome, ("5", "10", "25", "50", "100"), tipo="numero")
                elif tipo == "acao":
                    self.configurar(nome, ACOES_ALTER, editavel=False, padrao="ADD COLUMN")
                elif tipo == "tipo":
                    self.configurar(nome, TIPOS_SQL, padrao="INTEGER")
                elif tipo == "texto":
                    self.configurar(nome)
            if self.estrutura in ("condicao", "atribuicao"):
                opcao = self.modelo.campos.get("coluna")
                coluna = opcao.coluna if isinstance(opcao, OpcaoColuna) else None
                operadores = ("=",) if self.estrutura == "atribuicao" else comparadores_compativeis(coluna)
                if self.modelo.campos.get("comparador") not in operadores:
                    self.modelo.campos["comparador"] = "="
                self.configurar("comparador", operadores, editavel=False)
                comparador = self.modelo.campos["comparador"]
                for nome in ("valor1", "valor2"):
                    if nome not in self.campos:
                        continue
                    visivel = comparador not in SEM_VALOR and (nome == "valor1" or comparador in INTERVALOS)
                    self.campos[nome].janela.setVisible(visivel)
                    if visivel:
                        self.configurar_valor(nome, coluna, comparador)
            elif self.estrutura == "alteracao":
                acao = self.modelo.campos["acao"]
                self.configurar("coluna_alterar", self.opcoes_da_tabela(), editavel=False)
                ativos = {"ADD COLUMN": {"novo_nome", "tipo"}, "DROP COLUMN": {"coluna_alterar"},
                          "ALTER COLUMN TYPE": {"coluna_alterar", "tipo"},
                          "RENAME COLUMN": {"coluna_alterar", "novo_nome"}, "RENAME TO": {"novo_nome"}}[acao]
                for nome in ("coluna_alterar", "novo_nome", "tipo"):
                    self.campos[nome].janela.setVisible(nome in ativos)
        finally:
            self.carregando = False
        self.bloco.ajustar_altura()
