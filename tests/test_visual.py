"""Navegação lateral, atalhos, textos por estado e tela inicial, sem banco real."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"))
import unittest
from unittest.mock import patch

from postgres_temporario import bloquear_banco

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QPushButton, QStyleOptionViewItem

from src.Interface.barra_lateral import BarraLateral
from src.Interface.gerenciador_janelas import GerenciadorJanelas
from src.Interface.janelas.inicio_janela import saudacao
from src.Interface.tema import folha_de_estilo
from src.Interface.visual import GRUPOS, TELAS, duracao
from src.Operacoes.mais_tocadas import MaisTocadas
from src.Operacoes.tabela import Tabela
from src.Operacoes.terminal import ResultadoTerminal

LINHAS = {
    "Album": [(7, "Terra Molhada", None, "capa.jpg", 1)],
    "Genero": [(3, "MPB")],
    "Musica": [(1, "Chuva Mansa", 222, 1, "a.mp3", 7, 3)],
    "MaisTocadas": [("Chuva Mansa", "Lua de Barro", "Terra Molhada", 4, 222)],
}


class VisualTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.enterContext(bloquear_banco())
        def executar(operacao, sql, parametros=None, fetch=False):
            return LINHAS.get(type(operacao).__name__, [])

        for alvo in (
            patch("src.Operacoes.blocos.MetadadosBlocos.atualizar", return_value=ResultadoTerminal()),
            patch.object(Tabela, "executar", autospec=True, side_effect=executar),
        ):
            alvo.start()
            self.addCleanup(alvo.stop)
        self.g = GerenciadorJanelas()
        self.addCleanup(self.liberar)
        self.g.abrir("inicio")

    def liberar(self):
        self.g.liberar_janelas()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def test_tokens_e_telas(self):
        self.assertNotIn("@", folha_de_estilo())
        self.assertEqual(set(TELAS), set(GerenciadorJanelas.TELAS))
        self.assertEqual({n for _, nomes in GRUPOS for n in nomes}, set(TELAS))

    def test_barra_lateral_e_atalhos_navegam(self):
        for destino in TELAS:
            self.g.atual.findChild(QPushButton, f"nav_{destino}").click()
            self.assertEqual(self.g.nome_atual, destino)
        for destino in (n for n, dados in TELAS.items() if dados[1]):
            self.g.abrir("inicio")
            self.g.atual.findChild(QPushButton, f"atalho_{destino}").click()
            self.assertEqual(self.g.nome_atual, destino)

    def test_barra_fica_compacta_em_janela_estreita(self):
        janela = self.g.atual
        self.g.principal.showNormal()
        barra = janela.findChild(BarraLateral)
        for largura, compacta in ((1366, False), (800, True), (1366, False)):
            self.g.principal.resize(largura, 700)
            self.app.processEvents()
            self.assertEqual(barra.compacta, compacta)
            self.assertLess(barra.geometry().right(), janela.centralWidget().geometry().left())

    def test_textos_acompanham_o_estado(self):
        c = self.g.controladores["musicas"]
        self.assertEqual(c.subtitulo.text(), "1 música. Selecione uma linha para editar.")
        c.btn_inserir.click()
        self.assertEqual((c.btn_inserir.text(), c.btn_resetar.text()), ("Salvar", "Cancelar"))
        c.btn_resetar.click()
        c.tabela.selectRow(0)
        c.btn_atualizar.click()
        self.assertEqual((c.btn_atualizar.text(), c.btn_atualizar.property("papel")), ("Salvar", "principal"))
        c.btn_resetar.click()
        self.assertEqual((c.btn_atualizar.text(), c.btn_atualizar.property("papel")), ("Atualizar", ""))

    def test_tabela_exibe_nomes_sem_alterar_os_dados(self):
        tabela = self.g.controladores["musicas"].tabela
        esperado = {2: ("222", "3:42"), 4: ("7", "Terra Molhada"), 5: ("3", "MPB")}
        for coluna, (dado, exibido) in esperado.items():
            opcao = QStyleOptionViewItem()
            tabela.itemDelegate().initStyleOption(opcao, tabela.model().index(0, coluna))
            self.assertEqual((tabela.item(0, coluna).text(), opcao.text), (dado, exibido))

    def test_inicio(self):
        c = self.g.controladores["inicio"]
        self.assertEqual([c.tabela.item(0, i).text() for i in range(6)],
                         ["1", "Chuva Mansa", "Lua de Barro", "Terra Molhada", "4", "222"])
        with patch.object(MaisTocadas, "selecionar", side_effect=RuntimeError("sem conexão")):
            self.assertTrue(c.carregar_registros())
        self.assertEqual(c.tabela.rowCount(), 0)
        self.assertIn("Não foi possível", c.secao.text())
        self.assertEqual([saudacao(h) for h in (4, 5, 12, 18)], ["Boa noite", "Bom dia", "Boa tarde", "Boa noite"])
        self.assertEqual(duracao("65"), "1:05")


if __name__ == "__main__":
    unittest.main()
