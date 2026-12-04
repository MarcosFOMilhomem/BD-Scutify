"""Integração dos Construtores com a navegação global e o Terminal."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"))

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QFontInfo
from PySide6.QtWidgets import QApplication
from shiboken6 import isValid

from postgres_temporario import bloquear_banco
from src.Interface.gerenciador_janelas import GerenciadorJanelas
from src.Operacoes.tabela import Tabela
from src.Operacoes.terminal import ResultadoTerminal


class ConstrutoresTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.enterContext(bloquear_banco())
        self.persistencia = patch.object(Tabela, "executar", return_value=[])
        self.persistencia.start()
        self.metadados = patch("src.Operacoes.blocos.MetadadosBlocos.atualizar", return_value=ResultadoTerminal())
        self.metadados.start()
        self.g = GerenciadorJanelas()
        self.g.abrir("inicio")

    def tearDown(self):
        referencias = list(self.g.janelas.values())
        self.g.liberar_janelas()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertTrue(all(not isValid(j) for j in referencias))
        self.g.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.persistencia.stop()
        self.metadados.stop()

    def test_menus_cabecalhos_e_instancias_em_todas_as_transicoes(self):
        identidades = {n: id(j) for n, j in self.g.janelas.items()}
        principal = self.g.principal
        for origem, janela in self.g.janelas.items():
            nomes = [a.text() for a in janela.menuBar().actions()]
            self.assertEqual(nomes[nomes.index("Tabelas") + 1], "Construtores")
            self.g.abrir(origem)
            for destino in self.g.TELAS:
                self.g.acoes[origem][destino].trigger()
                atual = self.g.atual
                self.assertEqual(self.g.nome_atual, destino)
                self.assertEqual(sum(j.isVisible() for j in self.g.janelas.values()), 1)
                self.assertTrue(atual.menuBar().isVisible())
                self.assertTrue(atual.windowTitle())
                self.assertIs(self.g.principal, principal)
                self.assertTrue(principal.windowFlags() & Qt.WindowType.WindowTitleHint)
                self.assertFalse(principal.windowFlags() & Qt.WindowType.FramelessWindowHint)
                self.assertIs(atual.parent(), self.g.pilha)
                self.assertIs(atual, self.g.pilha.currentWidget())
                self.assertFalse(atual.isWindow())
                self.g.abrir(origem)
        self.assertEqual(identidades, {n: id(j) for n, j in self.g.janelas.items()})

    def test_terminal_envia_texto_integral_exibe_retorno_e_preserva_estado(self):
        self.g.abrir("terminal")
        c = self.g.controladores["terminal"]
        sql = "  SELECT 1;\nSELECT 'á;--';  \n"
        c.comando.setPlainText(sql)
        retorno = ResultadoTerminal(["nome", "valor"], [("á", None)], "SELECT 1", ["NOTICE: teste"])
        with patch.object(c.operacoes, "executar", return_value=retorno) as executar:
            c.btn_executar.click()
            executar.assert_called_once_with(sql)
        self.assertIn("+------+-------+\n| nome | valor |\n+------+-------+\n| á    | NULL  |\n+------+-------+",
                      c.retorno.toPlainText())
        self.assertIn("NOTICE: teste", c.retorno.toPlainText())
        self.g.abrir("blocos")
        self.g.abrir("terminal")
        self.assertEqual(c.comando.toPlainText(), sql)
        self.assertIn("SELECT 1", c.retorno.toPlainText())
        erro = "ERROR: erro original\nLINE 1: inválido\n        ^\n"
        with patch.object(c.operacoes, "executar", return_value=ResultadoTerminal(erro=erro)):
            c.btn_executar.click()
        self.assertEqual(c.retorno.toPlainText(), erro)
        self.assertTrue(c.btn_executar.isEnabled())
        self.assertTrue(c.retorno.isReadOnly())
        self.assertTrue(QFontInfo(c.comando.font()).fixedPitch())
        self.assertTrue(QFontInfo(c.retorno.font()).fixedPitch())
        self.assertEqual(c.retorno.lineWrapMode(), c.retorno.LineWrapMode.NoWrap)
        c.retorno.setPlainText(("coluna longa " * 200 + "\n") * 100)
        self.app.processEvents()
        self.assertGreater(c.retorno.horizontalScrollBar().maximum(), 0)
        self.assertGreater(c.retorno.verticalScrollBar().maximum(), 0)
