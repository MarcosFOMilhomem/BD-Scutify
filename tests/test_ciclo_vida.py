"""Ciclo Qt real em processos isolados, incluindo a finalização do interpretador."""
import os
from pathlib import Path
import subprocess
import sys
import unittest

from postgres_temporario import bloquear_banco

ROOT = Path(__file__).resolve().parents[1]


class CicloVidaTest(unittest.TestCase):
    def executar_cenario(self, cenario, tela='inicio'):
        env = dict(os.environ, QT_QPA_PLATFORM=os.environ.get('SCUTIFY_TEST_PLATFORM', 'offscreen'),
                   QT_QPA_FONTDIR=str(Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'))
        resultado = subprocess.run(
            [sys.executable, '-B', str(Path(__file__).resolve()), cenario, tela],
            cwd=ROOT, env=env, capture_output=True, text=True, timeout=180,
        )
        self.assertEqual(resultado.returncode, 0, resultado.stdout + resultado.stderr)
        self.assertEqual(resultado.stderr, '', resultado.stderr)
        self.assertIn('CENARIO_OK', resultado.stdout)

    def test_x_em_cada_tela(self):
        for tela in ('inicio', 'usuarios', 'artistas', 'generos', 'albuns', 'musicas',
                     'playlists', 'musicas_playlist', 'historico', 'blocos_visual', 'blocos', 'terminal'):
            with self.subTest(tela=tela): self.executar_cenario('x', tela)

    def test_menu_sair_em_cada_tela(self):
        for tela in ('inicio', 'usuarios', 'artistas', 'generos', 'albuns', 'musicas',
                     'playlists', 'musicas_playlist', 'historico', 'blocos_visual', 'blocos', 'terminal'):
            with self.subTest(tela=tela): self.executar_cenario('menu', tela)

    def test_centenas_de_ciclos_e_fila_pendente(self):
        self.executar_cenario('ciclos')

    def test_confirmacao_real_cancelamento_e_reentrada(self):
        self.executar_cenario('dialogos')

    def test_destruicao_externa_real(self):
        self.executar_cenario('destruicao')

    def test_quit_externo(self):
        self.executar_cenario('quit')

    def test_quit_durante_dialogo_real(self):
        self.executar_cenario('quit_dialogo')


def cenario_real(cenario, tela):
    sys.path.insert(0, str(ROOT))
    from unittest.mock import patch
    from PySide6.QtCore import QCoreApplication, QEvent, QTimer, Qt
    from PySide6.QtGui import QAction, QCloseEvent
    from PySide6.QtWidgets import QApplication, QMessageBox
    from shiboken6 import isValid
    from src.Operacoes.tabela import Tabela
    from src.Operacoes.terminal import ResultadoTerminal
    metadados = patch("src.Operacoes.blocos.MetadadosBlocos.atualizar", return_value=ResultadoTerminal())
    metadados.start()
    from src.Interface.gerenciador_janelas import GerenciadorJanelas

    app = QApplication([])
    erros = []
    original_hook = sys.excepthook

    def hook(tipo, valor, tb):
        erros.append(valor)
        original_hook(tipo, valor, tb)  # Nunca oculta erros emitidos pelo Qt/Python.
    sys.excepthook = hook

    class GerenciadorInstrumentado(GerenciadorJanelas):
        profundidade_close = 0
        max_close = 0
        chamadas_confirmacao = 0

        def eventFilter(self, objeto, evento):
            if evento.type() != QEvent.Type.Close:
                return super().eventFilter(objeto, evento)
            self.profundidade_close += 1
            self.max_close = max(self.max_close, self.profundidade_close)
            try:
                return super().eventFilter(objeto, evento)
            finally:
                self.profundidade_close -= 1

        def confirmar_saida(self):
            self.chamadas_confirmacao += 1
            return super().confirmar_saida()

    # Apenas persistência isolada. Widgets, diálogos, eventos e destruição são reais.
    with patch.object(Tabela, 'executar', return_value=[]), bloquear_banco():
        g = GerenciadorInstrumentado()
    g.abrir('inicio')
    with patch.object(Tabela, 'executar', return_value=[]):
        g.abrir(tela)
    app.processEvents()
    principal = g.principal
    referencias = list(g.janelas.values())
    destruidas = []
    for nome, janela in g.janelas.items():
        assert janela.parent() is g.pilha and not janela.isWindow()
        assert not janela.testAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        janela.destroyed.connect(lambda _obj=None, nome=nome: destruidas.append(nome))

    def drenar():
        app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()

    def acao():
        if cenario == 'x':
            # QWindow.close é o caminho nativo que entrega Close à QMainWindow.
            principal.windowHandle().close()
        elif cenario == 'menu':
            g.atual.findChild(QAction, 'actionSair').trigger()
        elif cenario == 'quit':
            app.quit()
        elif cenario == 'ciclos':
            ids = {n: id(w) for n, w in g.janelas.items()}
            escondida = g.janelas['usuarios']
            escondida.close()
            drenar()
            assert isValid(escondida) and not g._encerrando
            with patch.object(Tabela, 'executar', return_value=[]):
                for _ in range(30):
                    for nome in g.TELAS:
                        g.abrir(nome)
                        drenar()
                        assert sum(w.isVisible() for w in g.janelas.values()) == 1
                        assert all(isValid(w) for w in referencias)
                        assert {n: id(w) for n, w in g.janelas.items()} == ids
            assert g.encerrar()
            assert not g.encerrar()
            assert not g.abrir('inicio')
            # Eventos reais já postados nas janelas antes da destruição.
            for w in referencias: QCoreApplication.postEvent(w, QEvent(QEvent.Type.User))
            QTimer.singleShot(0, lambda: g.abrir('usuarios'))
        elif cenario == 'destruicao':
            escondida = g.janelas['artistas']
            escondida.deleteLater()
            drenar()
            assert not isValid(escondida)
            assert 'artistas' not in g.janelas
            assert 'artistas' not in g.controladores
            assert not g.abrir('artistas')
            g.atual.deleteLater()
            drenar()
            assert g.atual is None and g.nome_atual is None
            with patch.object(Tabela, 'executar', return_value=[]): assert g.abrir('generos')
            principal.deleteLater()
            drenar()
            assert g.principal is None and g._liberado
            app.quit()
        elif cenario == 'quit_dialogo':
            with patch.object(Tabela, 'executar', return_value=[]): g.abrir('generos')
            c = g.controladores['generos']
            c.estado = 'inserindo'
            c.txt_nome.setText('Rascunho')
            QTimer.singleShot(0, app.quit)
            principal.close()
        elif cenario == 'dialogos':
            with patch.object(Tabela, 'executar', return_value=[]): g.abrir('generos')
            c = g.controladores['generos']
            for estado in ('inserindo', 'atualizando'):
                c.estado = estado
                c.txt_nome.setText('Rascunho preservado')
                antes = g.chamadas_confirmacao

                def cancelar():
                    dialogo = app.activeModalWidget()
                    assert isinstance(dialogo, QMessageBox)
                    # Fecha outra janela e pede navegação/encerramento dentro do laço modal.
                    g.janelas['usuarios'].close()
                    assert not g.encerrar()
                    assert not g.abrir('musicas')
                    # Close aninhado é rejeitado sem abrir um segundo diálogo.
                    QCoreApplication.sendEvent(principal, QCloseEvent())
                    dialogo.button(QMessageBox.StandardButton.No).click()

                QTimer.singleShot(0, cancelar)
                principal.close()
                assert g.chamadas_confirmacao == antes + 1
                assert g.nome_atual == 'generos'
                assert c.estado == estado and c.txt_nome.text() == 'Rascunho preservado'
                assert all(isValid(w) for w in referencias)
            def confirmar():
                dialogo = app.activeModalWidget()
                assert isinstance(dialogo, QMessageBox)
                dialogo.button(QMessageBox.StandardButton.Yes).click()
            QTimer.singleShot(0, confirmar)
            g.atual.findChild(QAction, 'actionSair').trigger()
        else:
            raise AssertionError(cenario)

    # Exceções de slots precisam encerrar o teste, não deixá-lo preso no event loop.
    def executar():
        try:
            acao()
        except BaseException:
            sys.excepthook(*sys.exc_info())
            g.liberar_janelas()
            app.quit()
    QTimer.singleShot(0, executar)
    app.exec()
    # Qt processa DeferredDelete na saída de aboutToQuit, antes do atexit.
    assert all(not isValid(w) for w in referencias)
    assert not isValid(principal)
    drenar()
    assert not erros, erros
    assert g._liberado and g._encerrando
    assert not g.janelas and not g.controladores and not g.acoes
    assert g.atual is None and g.nome_atual is None
    assert all(not isValid(w) for w in referencias)
    assert len(destruidas) == len(g.TELAS), destruidas
    if cenario == 'dialogos':
        assert g.max_close == 2, g.max_close
    else:
        assert g.max_close <= 1, g.max_close
    assert not g.abrir('inicio')
    g.liberar_janelas()  # Idempotência depois de todos os C++ destruídos.
    print('CENARIO_OK', cenario, tela)
    # Mantém referências Python até o atexit, como na reprodução original.
    metadados.stop()
    return app, g, referencias


if __name__ == '__main__':
    if len(sys.argv) > 1:
        sys.path.insert(0, str(ROOT))
        with bloquear_banco():
            sobreviventes = cenario_real(sys.argv[1], sys.argv[2])
    else:
        unittest.main()
