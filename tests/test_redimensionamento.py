"""Regressão visual e nativa: maximização, restauração e divisores redimensionáveis."""
import os
from pathlib import Path
import subprocess
import sys
import unittest

from postgres_temporario import bloquear_banco


class RedimensionamentoTest(unittest.TestCase):
    def test_janelas_e_divisores_no_backend_nativo(self):
        self.executar_validacao("--validar", "REDIMENSIONAMENTO_OK")

    def test_geometria_real_em_dez_acessos_e_transicoes_de_estado(self):
        self.executar_validacao("--validar-geometrias", "GEOMETRIA_REAL_OK")

    def executar_validacao(self, argumento, marcador):
        env = dict(os.environ, PYTHON_DOTENV_DISABLED="1",
                   QT_QPA_PLATFORM="windows" if sys.platform == "win32" else "offscreen",
                   QT_QPA_FONTDIR=str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"))
        resultado = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), argumento],
                                   cwd=Path(__file__).resolve().parents[1], env=env,
                                   capture_output=True, text=True, timeout=90)
        self.assertEqual(resultado.returncode, 0, resultado.stdout + resultado.stderr)
        self.assertEqual(resultado.stderr, "", resultado.stderr)
        self.assertIn(marcador, resultado.stdout)


def validar_geometrias():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from unittest.mock import patch
    from PySide6.QtCore import QCoreApplication, QEvent, QObject, QRect, QSize, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QLabel, QPlainTextEdit, QScrollArea, QSplitter, QTableWidget
    from main import criar_aplicacao
    from src.Interface.gerenciador_janelas import GerenciadorJanelas
    from src.Operacoes.tabela import Tabela
    from src.Operacoes.terminal import ResultadoTerminal

    app = criar_aplicacao([])
    app.setQuitOnLastWindowClosed(False)
    obter_cliente = None
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        obter_cliente = ctypes.WinDLL("user32").GetClientRect
        obter_cliente.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        obter_cliente.restype = wintypes.BOOL

    def conferir(janela, etapa):
        # Aguarda também os eventos nativos do Windows, além de LayoutRequest.
        QTest.qWait(20)
        principal = g.principal
        assert janela is g.pilha.currentWidget() and not janela.isWindow()
        assert janela.geometry() == g.pilha.contentsRect()
        tamanho_nativo = principal.windowHandle().size()
        if obter_cliente:
            rect = wintypes.RECT()
            assert obter_cliente(int(principal.winId()), ctypes.byref(rect))
            escala = janela.devicePixelRatioF()
            cliente = QSize(round((rect.right - rect.left) / escala), round((rect.bottom - rect.top) / escala))
            assert abs(cliente.width() - tamanho_nativo.width()) <= 1
            assert abs(cliente.height() - tamanho_nativo.height()) <= 1
        assert principal.size() == tamanho_nativo, (
            etapa, "cliente nativo/QWindow", tamanho_nativo, "QWidget", janela.size(),
            "centralWidget", janela.centralWidget().geometry(), "maximizada", janela.isMaximized())
        area = janela.contentsRect()
        topo = janela.menuBar().height() if janela.menuBar().isVisible() else 0
        rodape = janela.statusBar().height() if janela.statusBar().isVisible() else 0
        esperado = QRect(area.x(), area.y() + topo, area.width(), area.height() - topo - rodape)
        central = janela.centralWidget()
        assert central.geometry() == esperado, (etapa, "centralWidget", central.geometry(), "esperado", esperado)
        if isinstance(central, QScrollArea):
            canvas, viewport = central.widget(), central.viewport()
            if not central.verticalScrollBar().isVisible():
                assert viewport.width() == central.contentsRect().width(), (etapa, "largura do viewport")
            if not central.horizontalScrollBar().isVisible():
                assert viewport.height() == central.contentsRect().height(), (etapa, "altura do viewport")
            assert canvas.width() >= viewport.width(), (etapa, "canvas menor que viewport", canvas.size(), viewport.size())
            assert canvas.height() >= viewport.height(), (etapa, "canvas menor que viewport", canvas.size(), viewport.size())
            margens = canvas.layout().contentsMargins()
            alvos = (canvas.findChildren(QTableWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)
                     + canvas.findChildren(QPlainTextEdit, options=Qt.FindChildOption.FindDirectChildrenOnly))
            if not alvos:
                alvos = canvas.findChildren(QLabel, options=Qt.FindChildOption.FindDirectChildrenOnly)
            assert alvos, etapa
            for alvo in alvos:
                assert alvo.width() == canvas.width() - margens.left() - margens.right(), (
                    etapa, "controle interno", alvo.objectName(), alvo.geometry(), canvas.rect())
            assert max(alvo.geometry().bottom() + 1 for alvo in alvos) == canvas.height() - margens.bottom(), (
                etapa, "limite inferior do conteudo", canvas.rect())
        else:
            layout = central.layout()
            margens = layout.contentsMargins()
            divisor = janela.findChild(QSplitter, "divisorPrincipal")
            assert divisor.geometry() == central.rect().adjusted(
                margens.left(), margens.top(), -margens.right(), -margens.bottom()), etapa
            vertical = divisor.widget(1)
            assert sum(divisor.sizes()) + divisor.handle(1).width() == divisor.width(), etapa
            # O painel de SQL dos Blocos (visual) começa oculto, sem alça de divisão.
            alca = 0 if vertical.widget(1).isHidden() else vertical.handle(1).height()
            assert sum(vertical.sizes()) + alca == vertical.height(), etapa
            assert divisor.widget(0).height() == divisor.height(), etapa
            assert vertical.height() == divisor.height(), etapa
        assert janela.menuBar().isVisible(), etapa
        assert sum(w.isVisible() for w in g.janelas.values()) == 1, etapa

    class EventosDaJanela(QObject):
        def __init__(self):
            super().__init__()
            self.eventos = []

        def eventFilter(self, objeto, evento):
            if evento.type() in (QEvent.Type.Show, QEvent.Type.Hide, QEvent.Type.Close,
                                 QEvent.Type.WindowStateChange, QEvent.Type.WinIdChange,
                                 QEvent.Type.Move, QEvent.Type.Resize):
                self.eventos.append(evento.type())
            return False

    with patch.object(Tabela, "executar", return_value=[]), patch(
            "src.Operacoes.blocos.MetadadosBlocos.atualizar", return_value=ResultadoTerminal()), bloquear_banco():
        g = GerenciadorJanelas()
        try:
            ids = {nome: id(w) for nome, w in g.janelas.items()}
            terminal = g.controladores["terminal"]
            terminal.comando.setPlainText("SELECT 42 AS preservado")
            terminal.retorno.setPlainText("Resultado anterior preservado")
            blocos = g.controladores["blocos"]
            bloco = blocos.adicionar_bloco(0, "SELECT", "42 AS preservado")
            blocos.retorno.setPlainText("Resultado dos blocos preservado")
            genero = g.controladores["generos"]
            genero.btn_inserir.click()
            genero.txt_nome.setText("Rascunho preservado")
            g.abrir("inicio")
            conferir(g.atual, "inicial")
            principal = g.principal
            handle = principal.windowHandle()
            eventos = EventosDaJanela()
            principal.installEventFilter(eventos)
            ordem = ["inicio", *[n for n in g.TELAS if n != "inicio"]]
            for acesso in range(1, 11):
                for nome in ordem:
                    g.abrir(nome)
                    conferir(g.atual, (nome, "acesso", acesso))
                    assert g.principal.isMaximized()
                    assert principal.windowHandle() is handle
                    assert not eventos.eventos, (nome, eventos.eventos)
            for nome in ordem:
                g.abrir(nome)
                w = g.principal
                w.showNormal()
                conferir(g.atual, (nome, "restaurar"))
                w.resize(800, 600)
                conferir(g.atual, (nome, "redimensionar"))
                assert w.size() == QSize(800, 600)
                w.showMaximized()
                conferir(g.atual, (nome, "maximizar novamente"))
                assert w.isMaximized()
            for acesso in range(1, 11):
                for indice, nome in enumerate(ordem):
                    anterior_maximizada = g.principal.isMaximized()
                    geometria = principal.geometry()
                    eventos.eventos.clear()
                    g.abrir(nome)
                    conferir(g.atual, (nome, "alternancia", acesso))
                    assert g.principal.isMaximized() == anterior_maximizada
                    assert principal.geometry() == geometria
                    assert principal.windowHandle() is handle
                    assert not eventos.eventos, (nome, eventos.eventos)
                    if (acesso + indice) % 2:
                        g.principal.showNormal()
                        g.principal.resize(900, 650)
                        conferir(g.atual, (nome, "normal", acesso))
                    else:
                        g.principal.showMaximized()
                        conferir(g.atual, (nome, "maximizada", acesso))
            assert ids == {nome: id(w) for nome, w in g.janelas.items()}
            assert terminal.comando.toPlainText() == "SELECT 42 AS preservado"
            assert terminal.retorno.toPlainText() == "Resultado anterior preservado"
            assert blocos.blocos == [bloco]
            assert blocos.comando.toPlainText() == "SELECT 42 AS preservado"
            assert blocos.retorno.toPlainText() == "Resultado dos blocos preservado"
            assert genero.txt_nome.text() == "Rascunho preservado" and genero.estado == "inserindo"
        finally:
            g.liberar_janelas()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    print("GEOMETRIA_REAL_OK: 12 telas, 10 acessos maximizados, restauracao e 10 ciclos alternados; "
          "cliente nativo, QWidget, centralWidget, canvas e splitters conferidos")


def validar():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from unittest.mock import patch
    from PySide6.QtCore import QCoreApplication, QEvent, QSize, Qt
    from PySide6.QtWidgets import QScrollArea, QTableWidget
    from main import criar_aplicacao
    from src.Interface.gerenciador_janelas import GerenciadorJanelas
    from src.Operacoes.campos_blocos import Coluna
    from src.Operacoes.tabela import Tabela
    from src.Operacoes.terminal import ResultadoTerminal

    app = criar_aplicacao([])
    app.setQuitOnLastWindowClosed(False)

    def processar():
        for _ in range(4):
            app.processEvents()

    with patch.object(Tabela, "executar", return_value=[]), patch(
            "src.Operacoes.blocos.MetadadosBlocos.atualizar", return_value=ResultadoTerminal()), patch(
            "src.Operacoes.blocos.MetadadosBlocos.valores_distintos", return_value=["120", "300"]), bloquear_banco():
        g = GerenciadorJanelas()
        try:
            g.abrir("inicio")
            processar()
            assert g.principal.isMaximized()
            ids = {n: id(w) for n, w in g.janelas.items()}
            for nome in g.TELAS:
                g.abrir(nome)
                processar()
                w = g.principal
                assert w.isMaximized(), nome
                assert not w.isFullScreen(), nome
                assert g.atual.menuBar().isVisible(), nome
                for flag in (Qt.WindowType.WindowTitleHint, Qt.WindowType.WindowMinimizeButtonHint,
                             Qt.WindowType.WindowMaximizeButtonHint, Qt.WindowType.WindowCloseButtonHint):
                    assert w.windowFlags() & flag, (nome, flag)
                assert w.maximumWidth() > 5000 and w.maximumHeight() > 5000, nome
                assert sum(j.isVisible() for j in g.janelas.values()) == 1
                if sys.platform == "win32":
                    import ctypes
                    from ctypes import wintypes
                    obter_estilo = ctypes.WinDLL("user32").GetWindowLongW
                    obter_estilo.argtypes = [wintypes.HWND, ctypes.c_int]
                    obter_estilo.restype = wintypes.LONG
                    estilo = obter_estilo(int(w.winId()), -16)
                    for mascara in (0x00C00000, 0x00040000, 0x00020000, 0x00010000):
                        assert estilo & mascara == mascara, (nome, hex(estilo), hex(mascara))
            g.principal.showMinimized()
            processar()
            assert g.principal.isMinimized()
            g.abrir("inicio")
            processar()
            assert g.principal.isMinimized()
            g.principal.showMaximized()
            processar()
            g.abrir("generos")
            controlador = g.controladores["generos"]
            controlador.btn_inserir.click()
            controlador.txt_nome.setText("Rascunho preservado")
            g.principal.showNormal()
            g.principal.resize(800, 600)
            processar()
            assert g.principal.size() == QSize(800, 600), g.principal.size()
            for nome in ("terminal", "usuarios", "inicio", "generos"):
                g.abrir(nome)
                processar()
                assert not g.principal.isMaximized(), nome
                assert g.principal.size() == QSize(800, 600), (nome, g.principal.size())
            assert controlador.txt_nome.text() == "Rascunho preservado"
            assert controlador.estado == "inserindo"
            g.principal.showMaximized()
            g.abrir("blocos")
            processar()
            c = g.controladores["blocos"]
            horizontal, vertical = c.divisor, c.divisor_resultados
            assert horizontal.orientation() == Qt.Orientation.Horizontal
            assert vertical.orientation() == Qt.Orientation.Vertical
            a, b = horizontal.sizes()
            assert abs(a / (a + b) - .6) < .04, horizontal.sizes()
            assert g.atual.findChild(QScrollArea, "areaBlocos").isVisible()
            assert c.btn_limpar.isVisible() and c.btn_executar.isVisible() and c.btn_copiar.isVisible()
            c.metadados.colunas = [Coluna("s", "t", "duracao", "integer", "int4")]
            c.metadados.dados["tabelas"] = ["s.t"]
            relacao = c.adicionar_bloco(0, "FROM", "s.t AS t")
            bloco = c.adicionar_bloco(1, "WHERE")
            bloco.campos_widgets["comparador"].combo.setCurrentText("BETWEEN")
            bloco.campos_widgets["valor1"].combo.setEditText("120")
            bloco.campos_widgets["valor2"].combo.setEditText("300")
            sql = c.comando.toPlainText()
            c.retorno.setPlainText("Resultados preservados")
            horizontal.setSizes([900, 500])
            vertical.setSizes([250, 500])
            processar()
            razao = horizontal.sizes()[0] / sum(horizontal.sizes())
            razao_v = vertical.sizes()[0] / sum(vertical.sizes())
            g.abrir("terminal")
            g.abrir("blocos")
            processar()
            assert abs(horizontal.sizes()[0] / sum(horizontal.sizes()) - razao) < .02
            assert abs(vertical.sizes()[0] / sum(vertical.sizes()) - razao_v) < .02
            g.principal.showNormal()
            for largura, altura in ((640, 480), (800, 600), (1024, 768), (1366, 768)):
                g.principal.resize(largura, altura)
                processar()
                assert g.principal.size() == QSize(largura, altura), (largura, altura, g.principal.size())
                assert c.comando.toPlainText() == sql
                assert c.retorno.toPlainText() == "Resultados preservados"
                assert c.blocos == [relacao, bloco]
                area_blocos = g.atual.findChild(QScrollArea, "areaBlocos")
                assert area_blocos.horizontalScrollBar().maximum() == 0, (largura, area_blocos.horizontalScrollBar().maximum())
                assert bloco.janela.width() <= area_blocos.viewport().width()
                for campo in bloco.campos_widgets.values():
                    assert not campo.janela.isHidden()
                    assert campo.janela.height() >= campo.janela.minimumSizeHint().height()
                    assert campo.janela.width() >= campo.janela.minimumSizeHint().width(), (largura, campo.definicao.nome)
                assert horizontal.sizes()[0] > 0 and horizontal.sizes()[1] > 0
                assert all(tamanho > 0 for tamanho in vertical.sizes())
            g.principal.showMaximized()
            horizontal.setSizes([1500, 300])
            processar()
            posicoes = bloco.dinamicos._posicoes
            assert len({linha for _nome, linha, _coluna in posicoes}) == 1, posicoes
            for cartao in c.blocos:
                assert cartao.janela.height() <= cartao.janela.sizeHint().height() + 2
            # Todos os cadastros continuam acessíveis em janela restaurada menor.
            for nome in ("usuarios", "artistas", "generos", "albuns", "musicas", "playlists",
                         "musicas_playlist", "historico", "terminal"):
                g.abrir(nome)
                g.principal.showNormal()
                g.principal.resize(800, 600)
                processar()
                assert g.principal.size() == QSize(800, 600), (nome, g.principal.size())
                area = g.atual.findChild(QScrollArea, "areaConteudoResponsivo")
                assert area is not None and area.isVisible(), nome
                assert area.widget().layout() is not None, nome
            assert ids == {n: id(w) for n, w in g.janelas.items()}
        finally:
            g.liberar_janelas()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    print("REDIMENSIONAMENTO_OK: 12 telas; 640x480, 800x600, 1024x768 e 1366x768; divisores e estados preservados")


if __name__ == "__main__":
    if "--validar-geometrias" in sys.argv:
        validar_geometrias()
    elif "--validar" in sys.argv:
        validar()
    else:
        unittest.main()
