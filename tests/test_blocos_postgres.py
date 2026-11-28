"""SQL construído pela interface, executado exclusivamente em cluster descartável."""
import os
import unittest
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"))

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication
from psycopg2.extensions import TRANSACTION_STATUS_INTRANS

from postgres_temporario import PostgresTemporario
from src.Banco.conexao import conectar
from src.Interface.gerenciador_janelas import GerenciadorJanelas
from src.Operacoes.tabela import Tabela


@unittest.skipUnless(os.getenv("SCUTIFY_TEST_POSTGRES") == "1", "Requer cluster temporário opt-in")
class BlocosPostgresTest(PostgresTemporario, unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.app.setQuitOnLastWindowClosed(False)
        self.esquema = "blocos_" + uuid4().hex
        self.admin = conectar()
        self.admin.autocommit = True
        self.observar(f"CREATE SCHEMA {self.esquema}")
        self.observar(f"SET search_path TO {self.esquema}")
        with patch.object(Tabela, "executar", return_value=[]):
            self.g = GerenciadorJanelas()
        self.c = self.g.controladores["blocos"]
        self.c.operacoes.executar(f"SET search_path TO {self.esquema}")
        self.g.abrir("blocos")

    def tearDown(self):
        self.g.liberar_janelas()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.g.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        try:
            self.observar(f"DROP SCHEMA {self.esquema} CASCADE")
        finally:
            self.admin.close()

    def observar(self, sql):
        with self.admin.cursor() as cursor:
            cursor.execute(sql)
            return cursor.fetchall() if cursor.description is not None else []

    def executar_blocos(self, fragmentos, sucesso=True):
        self.c.limpar()
        for comando, valor in fragmentos:
            self.c.adicionar_bloco(len(self.c.blocos), comando, valor)
        original = self.c.operacoes.executar
        resultados = []

        def executar(sql):
            self.assertEqual(sql, self.c.comando.toPlainText())
            resultado = original(sql)
            resultados.append(resultado)
            return resultado

        with patch.object(self.c.operacoes, "executar", side_effect=executar):
            self.c.btn_executar.click()
        self.assertEqual(len(resultados), 1)
        if sucesso:
            self.assertEqual(resultados[0].erro, "", resultados[0].erro)
        return resultados[0]

    def criar_dados(self):
        self.observar("""CREATE TABLE clientes (id integer PRIMARY KEY, nome text);
CREATE TABLE pedidos (id integer PRIMARY KEY, cliente_id integer REFERENCES clientes);
CREATE TABLE itens (pedido_id integer REFERENCES pedidos, valor integer);
INSERT INTO clientes VALUES (1, 'Ana'), (2, 'Bruno'), (3, 'anabela');
INSERT INTO pedidos VALUES (10, 1), (20, 2), (30, 3);
INSERT INTO itens VALUES (10, 5), (10, 7), (20, 3), (30, 9);""")

    def test_multiplos_inner_join_agregacoes_group_by_e_having(self):
        self.criar_dados()
        resultado = self.executar_blocos([
            ("SELECT", "c.nome, SUM(i.valor) AS total"),
            ("FROM", "clientes AS c"),
            ("INNER JOIN", "pedidos AS p"), ("ON", "p.cliente_id = c.id"),
            ("INNER JOIN", "itens AS i"), ("ON", "i.pedido_id = p.id"),
            ("GROUP BY", "c.nome"), ("HAVING", "SUM(i.valor) > 5"), ("ORDER BY", "c.nome"),
        ])
        self.assertEqual(resultado.linhas, [("Ana", 12), ("anabela", 9)])
        self.assertEqual(self.c.comando.toPlainText().count("INNER JOIN"), 2)
        self.assertIn("| Ana", self.c.retorno.toPlainText())

    def test_like_e_ilike(self):
        self.criar_dados()
        for operador, esperado in (("LIKE", [("Ana",)]), ("ILIKE", [("Ana",), ("anabela",)])):
            with self.subTest(operador=operador):
                resultado = self.executar_blocos([
                    ("SELECT", "nome"), ("FROM", "clientes"),
                    ("WHERE", f"nome {operador} 'A%'"), ("ORDER BY", "nome"),
                ])
                self.assertEqual(resultado.linhas, esperado)

    def test_subconsulta_e_funcoes_de_agregacao(self):
        self.criar_dados()
        resultado = self.executar_blocos([
            ("SELECT", "COUNT(*) AS quantidade, SUM(valor) AS soma, MIN(valor), MAX(valor)"),
            ("FROM", "(SELECT valor FROM itens WHERE valor > 3) AS filtrados"),
        ])
        self.assertEqual(resultado.linhas, [(3, 21, 5, 9)])

    def test_criacao_de_funcoes_e_triggers_com_corpos_multilinha(self):
        self.criar_dados()
        corpo = """triplo(valor integer) RETURNS integer LANGUAGE plpgsql AS $$
BEGIN
    RETURN valor * 3;
END;
$$;"""
        self.executar_blocos([("CREATE FUNCTION", corpo)])
        self.assertEqual(self.observar("SELECT triplo(14)"), [(42,)])
        self.executar_blocos([("CREATE FUNCTION", """normalizar() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.nome := upper(NEW.nome);
    RETURN NEW;
END;
$$;""")])
        self.executar_blocos([("CREATE TRIGGER", """normalizar_nome BEFORE INSERT ON clientes
FOR EACH ROW EXECUTE FUNCTION normalizar();""")])
        self.executar_blocos([("INSERT INTO", "clientes (id, nome)"), ("VALUES", "(4, 'novo')")])
        self.assertEqual(self.observar("SELECT nome FROM clientes WHERE id=4"), [("NOVO",)])
        self.assertEqual(self.observar("SELECT count(*) FROM pg_trigger "
                                      "WHERE tgrelid='clientes'::regclass AND tgname='normalizar_nome'"), [(1,)])

    def test_erro_original_rollback_e_recuperacao_da_mesma_sessao(self):
        conexao = self.c.operacoes.conexao
        resultado = self.executar_blocos([("SQL Livre", "BEGIN;\nSELECT 1 / 0;")], sucesso=False)
        self.assertIn("division by zero", resultado.erro)
        self.assertIn(resultado.erro, self.c.retorno.toPlainText())
        self.assertTrue(resultado.transacao_revertida)
        resultado = self.executar_blocos([("SELECT", "42 AS resposta")])
        self.assertEqual(resultado.linhas, [(42,)])
        self.assertIs(self.c.operacoes.conexao, conexao)
        self.assertTrue(self.c.btn_executar.isEnabled())

    def test_metadados_reais_atualizam_ao_abrir_e_manualmente_sem_sobrescrever_valores(self):
        self.criar_dados()
        self.observar("CREATE VIEW nomes AS SELECT nome FROM clientes")
        self.observar("CREATE INDEX idx_nome ON clientes(nome)")
        self.observar("CREATE FUNCTION dobro(integer) RETURNS integer LANGUAGE sql AS $$ SELECT $1 * 2 $$")
        self.c.adicionar_bloco(0, "FROM", "clientes AS alias_personalizado")
        bloco = self.c.blocos[0]
        self.g.abrir("terminal")
        self.g.abrir("blocos")
        dados = self.c.metadados.dados
        self.assertIn(f"{self.esquema}.clientes", dados["tabelas"])
        self.assertIn(f"{self.esquema}.clientes.nome", dados["colunas"])
        self.assertIn(f"{self.esquema}.nomes", dados["views"])
        self.assertIn(f"{self.esquema}.idx_nome", dados["indices"])
        self.assertIn(f"{self.esquema}.dobro", dados["funcoes"])
        self.assertIn("pg_catalog.sum", dados["funcoes"])
        self.assertIn("pg_catalog.count", dados["funcoes"])
        self.assertIn("postgres", dados["bancos"])
        self.assertIn(f"{self.esquema}.clientes", [bloco.combo.itemText(i) for i in range(bloco.combo.count())])
        self.assertEqual(bloco.combo.currentText(), "clientes AS alias_personalizado")
        self.observar('CREATE TABLE "Tabela Diferente" ("Nome da Coluna" text)')
        self.c.btn_metadados.click()
        self.assertIn(f'{self.esquema}."Tabela Diferente"', self.c.metadados.dados["tabelas"])
        self.assertIn(f'{self.esquema}."Tabela Diferente"."Nome da Coluna"', self.c.metadados.dados["colunas"])
        self.observar('DROP TABLE "Tabela Diferente"')
        self.c.btn_metadados.click()
        self.assertNotIn(f'{self.esquema}."Tabela Diferente"', self.c.metadados.dados["tabelas"])
        self.assertEqual(self.c.comando.toPlainText(), "FROM clientes AS alias_personalizado")

    def test_metadados_de_bancos_sao_dinamicos(self):
        banco = "blocos_descartavel_" + uuid4().hex
        self.observar(f"CREATE DATABASE {banco}")
        try:
            self.c.btn_metadados.click()
            self.assertIn(banco, self.c.metadados.dados["bancos"])
            self.observar(f"DROP DATABASE {banco}")
            self.c.btn_metadados.click()
            self.assertNotIn(banco, self.c.metadados.dados["bancos"])
        finally:
            self.observar(f"DROP DATABASE IF EXISTS {banco}")

    def test_atualizar_metadados_nao_confirma_nem_reverte_transacao_do_construtor(self):
        self.executar_blocos([("BEGIN", ";"), ("CREATE TABLE", "pendente (id integer);")])
        self.c.btn_metadados.click()
        self.assertEqual(self.c.operacoes.conexao.get_transaction_status(), TRANSACTION_STATUS_INTRANS)
        self.assertNotIn(f"{self.esquema}.pendente", self.c.metadados.dados["tabelas"])
        self.executar_blocos([("ROLLBACK", "")])
        self.assertEqual(self.observar("SELECT to_regclass('pendente')"), [(None,)])
