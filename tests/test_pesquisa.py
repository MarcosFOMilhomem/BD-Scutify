"""Pesquisa dos cadastros por qualquer combinação de campos, sem banco real."""
import os
import unittest
from datetime import date
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"))

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QComboBox, QDateTimeEdit, QLineEdit, QMessageBox

from src.Interface.gerenciador_janelas import GerenciadorJanelas
from src.Operacoes.pesquisa import condicao_pesquisa, periodo
from src.Operacoes.tabela import Tabela
from src.Operacoes.terminal import ResultadoTerminal

CADASTROS = ("usuarios", "artistas", "generos", "albuns", "musicas", "playlists", "musicas_playlist", "historico")


class CondicaoTest(unittest.TestCase):
    def test_soma_preenchidos_e_ignora_vazios(self):
        self.assertEqual(
            condicao_pesquisa([("nome", "texto", " 50% "), ("descricao", "texto", ""), ("id_usuario", "exato", 3),
                               ("duracao", "duracao", "3:30")]),
            ("nome ILIKE %s ESCAPE '!' AND id_usuario = %s AND duracao = %s", ("%50!%%", 3, 210)))
        for valores in ([("nome", "texto", " ")], [("ordem", "numero", "x")], [("ordem", "numero", "1,5")]):
            with self.assertRaises(ValueError):
                condicao_pesquisa(valores)

    def test_periodos(self):
        self.assertEqual(periodo("31/12/2025"), (date(2025, 12, 31), date(2026, 1, 1)))
        self.assertEqual(periodo("12/2025"), (date(2025, 12, 1), date(2026, 1, 1)))
        self.assertEqual(periodo("2025"), (date(2025, 1, 1), date(2026, 1, 1)))
        for texto in ("31/02/2025", "13/2025", "ontem", "0000", "9999", "0/2025"):
            with self.subTest(texto), self.assertRaises(ValueError):
                periodo(texto)


class PesquisaInterfaceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.consultas = []

        def executar(_operacao, sql, parametros=None, fetch=False):
            self.consultas.append((sql, parametros))
            return []

        for alvo in (
            patch.object(Tabela, "executar", autospec=True, side_effect=executar),
            patch("src.Operacoes.blocos.MetadadosBlocos.atualizar", return_value=ResultadoTerminal()),
            patch("src.Banco.conexao.psycopg2.connect", side_effect=AssertionError("Banco real proibido")),
        ):
            alvo.start()
            self.addCleanup(alvo.stop)
        self.g = GerenciadorJanelas()
        self.addCleanup(self.liberar)
        self.g.abrir("inicio")

    def liberar(self):
        self.g.liberar_janelas()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def test_todos_os_campos_de_cada_cadastro(self):
        for nome in CADASTROS:
            with self.subTest(nome):
                self.g.abrir(nome)
                c = self.g.controladores[nome]
                c.btn_pesquisar.click()
                campos = c.campos_pesquisa()
                for campo, _coluna, *tipo in campos:
                    if isinstance(campo, QDateTimeEdit):
                        self.assertTrue(campo.isHidden())
                        campo = c.datas_pesquisa[campo]
                    self.assertTrue(campo.isEnabled() and campo.isVisible(), campo.objectName())
                    if isinstance(campo, QComboBox):
                        campo.clear()
                        campo.addItem("Opção", 1)
                        campo.setCurrentIndex(0)
                    else:
                        campo.setText("2016" if campo.objectName().startswith("pesquisa_") else "2" if tipo else "a")
                c.btn_pesquisar.click()
                sql, _parametros = self.consultas[-1]
                for _campo, coluna, *_ in campos:
                    self.assertRegex(sql.split("WHERE")[1], rf"\b{coluna} (=|>=|ILIKE) %s")
                self.assertEqual(c.estado, "inicial")
                for campo, *_ in campos:
                    self.assertFalse(campo.isHidden() or campo.isEnabled(), campo.objectName())
                # Inserir depois de pesquisar volta a usar o campo de data normal.
                c.btn_inserir.click()
                self.assertTrue(all(t.isHidden() and not t.isEnabled() for t in c.datas_pesquisa.values()))
                c.btn_resetar.click()

    def test_senha_bloqueada_e_avisos(self):
        self.g.abrir("usuarios")
        c = self.g.controladores["usuarios"]
        c.btn_pesquisar.click()
        self.assertFalse(c.senha.isEnabled())
        total = len(self.consultas)
        with patch.object(QMessageBox, "warning") as aviso:
            c.btn_pesquisar.click()
            self.assertIn("pelo menos um campo", aviso.call_args.args[2])
            self.g.atual.findChild(QLineEdit, "pesquisa_dateNascimento").setText("ontem")
            c.btn_pesquisar.click()
            self.assertIn("Data inválida", aviso.call_args.args[2])
        self.assertEqual((len(self.consultas), c.estado), (total, "pesquisando"))


if __name__ == "__main__":
    unittest.main()
