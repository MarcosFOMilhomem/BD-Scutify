"""Montagem textual e integração Qt dos blocos, sem banco real."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"))

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QScrollArea

from src.Interface.gerenciador_janelas import GerenciadorJanelas
from src.Operacoes.blocos import CATALOGO, ConstrutorBlocos, DefinicaoBloco, MetadadosBlocos
from src.Operacoes.tabela import Tabela
from src.Operacoes.terminal import ResultadoTerminal


class MontagemBlocosTest(unittest.TestCase):
    def test_catalogo_completo_e_extensivel(self):
        esperados = ("SELECT|SELECT DISTINCT|FROM|INNER JOIN|LEFT JOIN|RIGHT JOIN|FULL JOIN|CROSS JOIN|"
                     "ON|WHERE|AND|OR|GROUP BY|ORDER BY|HAVING|LIMIT|OFFSET|UNION|UNION ALL|INTERSECT|EXCEPT|"
                     "INSERT INTO|VALUES|UPDATE|SET|DELETE FROM|RETURNING|CREATE TABLE|ALTER TABLE|DROP TABLE|"
                     "CREATE VIEW|CREATE INDEX|CREATE FUNCTION|CREATE TRIGGER|DROP VIEW|DROP INDEX|DROP FUNCTION|"
                     "DROP TRIGGER|CREATE DATABASE|DROP DATABASE|GRANT|REVOKE|BEGIN|COMMIT|ROLLBACK|WITH|EXPLAIN|SQL Livre")
        self.assertEqual(set(CATALOGO), set(esperados.split("|")))
        with patch.dict(CATALOGO, {"CUSTOM": DefinicaoBloco("CUSTOM", "multilinha")}):
            c = ConstrutorBlocos()
            c.inserir(0, "CUSTOM", "texto intacto")
            self.assertEqual(c.gerar_sql(), "CUSTOM texto intacto")

    def test_ordem_repeticoes_sql_livre_sem_normalizacao(self):
        c = ConstrutorBlocos()
        c.inserir(0, "FROM", "t AS alias")
        c.inserir(0, "SELECT", "  x, count(*)  ")
        c.inserir(1, "SQL Livre", "-- conteúdo\n  intacto; ")
        c.inserir(3, "INNER JOIN", "outra AS o")
        c.inserir(4, "INNER JOIN", "terceira AS p")
        self.assertEqual(c.gerar_sql(), "SELECT   x, count(*)  \n-- conteúdo\n  intacto; \nFROM t AS alias\n"
                                      "INNER JOIN outra AS o\nINNER JOIN terceira AS p")
        c.remover(1)
        c.remover(0)
        c.remover(len(c.blocos) - 1)
        self.assertEqual(c.gerar_sql(), "FROM t AS alias\nINNER JOIN outra AS o")
        c.limpar()
        self.assertEqual(c.gerar_sql(), "")

    def test_metadados_preservam_cache_apos_falha(self):
        m = MetadadosBlocos()
        with patch.object(m.executor, "executar", side_effect=[
            ResultadoTerminal(linhas=[("tabelas", "s.nova"), ("colunas", "s.nova.id")]),
            ResultadoTerminal(erro="erro original"),
        ]):
            m.atualizar()
            self.assertEqual(m.sugestoes("FROM"), ["s.nova"])
            self.assertEqual(m.atualizar().erro, "erro original")
            self.assertEqual(m.sugestoes("FROM"), ["s.nova"])


class BlocosInterfaceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.patches = [
            patch.object(Tabela, "executar", return_value=[]),
            patch("src.Operacoes.blocos.MetadadosBlocos.atualizar", return_value=ResultadoTerminal()),
            patch("src.Banco.conexao.psycopg2.connect", side_effect=AssertionError("Banco real proibido")),
        ]
        for p in self.patches:
            p.start()
        self.g = GerenciadorJanelas()
        self.g.abrir("blocos")
        self.c = self.g.controladores["blocos"]

    def tearDown(self):
        self.g.liberar_janelas()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.g.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        for p in reversed(self.patches):
            p.stop()

    def test_insercao_inicio_meio_fim_remocao_e_ordem_visual(self):
        c = self.c
        self.assertEqual(len(c.insercoes), 1)
        c.insercoes[0].click()
        c.blocos[0].combo.setEditText("1")
        c.insercoes[0].click()
        c.blocos[0].combo.setEditText("2")
        c.insercoes[-1].click()
        c.blocos[-1].combo.setEditText("3")
        c.insercoes[1].click()
        c.blocos[1].combo.setEditText("4")
        self.assertEqual(c.comando.toPlainText(), "SELECT 2\nSELECT 4\nSELECT 1\nSELECT 3")
        self.assertEqual(len(c.insercoes), 5)
        for indice, bloco in enumerate(c.blocos):
            self.assertIs(c.layout.itemAt(2 * indice + 1).widget(), bloco.janela)
        c.blocos[1].remover.click()
        c.blocos[0].remover.click()
        c.blocos[-1].remover.click()
        self.assertEqual(c.comando.toPlainText(), "SELECT 1")
        c.blocos[0].remover.click()
        self.assertEqual(c.comando.toPlainText(), "")
        self.assertEqual(len(c.insercoes), 1)

    def test_editores_editaveis_preservam_valor_ao_trocar_comando(self):
        c = self.c
        bloco = c.adicionar_bloco(0, "FROM", "(SELECT * FROM livre) AS x")
        for comando, definicao in CATALOGO.items():
            bloco.comando.setCurrentText(comando)
            self.assertIs(bloco.pilha.currentWidget(), bloco.editor.parentWidget())
            self.assertEqual(bloco.modelo.valor, "(SELECT * FROM livre) AS x")
            if definicao.editor == "combo":
                self.assertTrue(bloco.combo.isEditable())
        bloco.comando.setCurrentText("SQL Livre")
        bloco.multilinha.setPlainText("BEGIN;\nSELECT 'sem prefixo';\nROLLBACK;")
        self.assertEqual(c.comando.toPlainText(), "BEGIN;\nSELECT 'sem prefixo';\nROLLBACK;")
        bloco.comando.setCurrentText("WHERE")
        bloco.combo.setEditText("x ILIKE '%valor%' AND y IN (SELECT id FROM outra)")
        self.assertTrue(c.comando.toPlainText().startswith("WHERE x ILIKE"))

    def test_metadados_automaticos_manuais_preservam_valores_e_blocos(self):
        c = self.c
        bloco = c.adicionar_bloco(0, "FROM", "personalizado AS p")
        c.metadados.dados["tabelas"] = ["s.primeira"]
        c.btn_metadados.click()
        self.assertEqual(bloco.combo.itemText(0), "s.primeira")
        self.assertEqual(bloco.combo.currentText(), "personalizado AS p")
        self.g.abrir("terminal")
        c.metadados.dados["tabelas"] = ["s.segunda"]
        with patch.object(c, "ao_abrir", wraps=c.ao_abrir) as abrir:
            self.g.abrir("blocos")
            abrir.assert_called_once()
        self.assertIs(c.blocos[0], bloco)
        self.assertEqual(bloco.combo.itemText(0), "s.segunda")
        self.assertEqual(c.comando.toPlainText(), "FROM personalizado AS p")
        self.assertEqual(sum(w.isVisible() for w in self.g.janelas.values()), 1)

    def test_copiar_limpar_executar_com_mesmo_retorno_do_terminal(self):
        c = self.c
        c.adicionar_bloco(0, "SELECT", "1 AS valor")
        retorno = ResultadoTerminal(["valor"], [(1,), (None,)], "SELECT 2", ["NOTICE: intacto"])
        with patch.object(c.operacoes, "executar", return_value=retorno) as executar:
            c.btn_copiar.click()
            self.assertEqual(self.app.clipboard().text(), c.comando.toPlainText())
            executar.assert_not_called()
            c.btn_executar.click()
            executar.assert_called_once_with("SELECT 1 AS valor")
        terminal = self.g.controladores["terminal"]
        with patch.object(terminal.operacoes, "executar", return_value=retorno):
            terminal.executar()
        self.assertEqual(c.retorno.toPlainText(), terminal.retorno.toPlainText())
        erro = "ERROR: mensagem original\nLINE 1: erro\n        ^\n"
        with patch.object(c.operacoes, "executar", return_value=ResultadoTerminal(erro=erro)):
            c.btn_executar.click()
        self.assertEqual(c.retorno.toPlainText(), erro)
        c.btn_limpar.click()
        self.assertEqual(c.comando.toPlainText(), "")
        self.assertEqual(c.retorno.toPlainText(), erro)
        self.assertTrue(c.comando.isReadOnly())
        self.assertTrue(c.retorno.isReadOnly())

    def test_area_rolavel_sem_limite_de_blocos(self):
        for indice in range(40):
            self.c.adicionar_bloco(indice, "SELECT", str(indice))
        self.app.processEvents()
        area = self.g.atual.findChild(QScrollArea, "areaBlocos")
        self.assertEqual(len(self.c.blocos), 40)
        self.assertEqual(len(self.c.insercoes), 41)
        self.assertGreater(area.verticalScrollBar().maximum(), 0)
