"""Campos inteligentes executados pela interface em PostgreSQL descartável."""
import os
import unittest
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"))

from PySide6.QtCore import QCoreApplication, QDate, QDateTime, QEvent
from PySide6.QtWidgets import QApplication

from postgres_temporario import PostgresTemporario
from src.Banco.conexao import conectar
from src.Interface.gerenciador_janelas import GerenciadorJanelas
from src.Operacoes.campos_blocos import OpcaoColuna
from src.Operacoes.tabela import Tabela


@unittest.skipUnless(os.getenv("SCUTIFY_TEST_POSTGRES") == "1", "Requer cluster temporário opt-in")
class CamposPostgresTest(PostgresTemporario, unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.app.setQuitOnLastWindowClosed(False)
        self.esquema = "campos_" + uuid4().hex
        self.admin = conectar()
        self.admin.autocommit = True
        self.observar(f"CREATE SCHEMA {self.esquema}")
        self.observar(f"SET search_path TO {self.esquema}")
        self.observar("""CREATE TABLE planos (id integer PRIMARY KEY, titulo text);
CREATE TABLE clientes (id integer PRIMARY KEY, nome text, plano varchar(80), duracao integer,
contador bigint, nascimento date, cadastro timestamp, ativo boolean, plano_id integer REFERENCES planos,
senha text);
INSERT INTO planos VALUES (1, 'Premium'), (2, 'Free'), (3, 'Futuro');
INSERT INTO clientes VALUES
(1, 'Ana', 'Premium', 120, 10000000000, '2020-01-01', '2020-01-01 12:30:00', TRUE, 1, 'segredo1'),
(2, 'ana2', 'Free', 180, 20000000000, '2021-01-01', '2021-01-01 12:30:00', FALSE, 2, 'segredo2'),
(3, 'O''Brien', 'Premium', 240, 30000000000, '2022-01-01', '2022-01-01 12:30:00', TRUE, 1, 'segredo3'),
(4, 'Bruno', 'Free', 300, 40000000000, '2023-01-01', '2023-01-01 12:30:00', FALSE, 2, 'segredo4'),
(5, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 'segredo5');""")
        with patch.object(Tabela, "executar", return_value=[]):
            self.g = GerenciadorJanelas()
        self.c = self.g.controladores["blocos"]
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

    def novo(self, comando, valor=""):
        return self.c.adicionar_bloco(len(self.c.blocos), comando, valor)

    def relacao(self, comando="FROM", tabela="clientes", alias="c"):
        b = self.novo(comando)
        b.campos_widgets["tabela"].combo.setEditText(f"{self.esquema}.{tabela}")
        b.campos_widgets["alias"].combo.setEditText(alias)
        return b

    def selecionar(self, bloco, nome, alias="c", campo="coluna"):
        combo = bloco.campos_widgets[campo].combo
        indice = next(i for i in range(combo.count())
                      if isinstance(combo.itemData(i), OpcaoColuna) and combo.itemData(i).coluna.nome == nome
                      and combo.itemData(i).alias == alias)
        combo.setCurrentIndex(indice)

    def consulta(self):
        self.c.limpar()
        self.novo("SELECT", "c.id")
        self.relacao()

    def executar(self):
        resultados = []
        original = self.c.operacoes.executar

        def executar(sql):
            self.assertEqual(sql, self.c.comando.toPlainText())
            resultado = original(sql)
            resultados.append(resultado)
            return resultado

        with patch.object(self.c.operacoes, "executar", side_effect=executar):
            self.c.btn_executar.click()
        self.assertEqual(len(resultados), 1)
        self.assertEqual(resultados[0].erro, "", resultados[0].erro)
        return resultados[0]

    def verificar_condicao(self, coluna, comparador, valor, esperado, segundo=None):
        self.consulta()
        b = self.novo("WHERE")
        self.selecionar(b, coluna)
        b.campos_widgets["comparador"].combo.setCurrentText(comparador)
        if valor is not None:
            b.campos_widgets["valor1"].combo.setEditText(valor)
        if segundo is not None:
            b.campos_widgets["valor2"].combo.setEditText(segundo)
        self.novo("ORDER BY", "c.id")
        self.assertEqual(self.executar().linhas, [(i,) for i in esperado])
        return b

    def test_todos_os_17_comparadores_com_efeitos_reais(self):
        casos = [
            ("=", "180", [2], None), ("<>", "180", [1, 3, 4], None),
            ("!=", "180", [1, 3, 4], None), (">", "180", [3, 4], None),
            ("<", "180", [1], None), (">=", "180", [2, 3, 4], None),
            ("<=", "180", [1, 2], None), ("BETWEEN", "120", [1, 2, 3], "240"),
            ("NOT BETWEEN", "120", [4], "240"), ("IN", "120, 300", [1, 4], None),
            ("NOT IN", "120, 300", [2, 3], None), ("IS NULL", None, [5], None),
            ("IS NOT NULL", None, [1, 2, 3, 4], None),
        ]
        for operador, valor, ids, segundo in casos:
            with self.subTest(operador=operador):
                self.verificar_condicao("duracao", operador, valor, ids, segundo)
        for operador, ids in (("LIKE", [1]), ("ILIKE", [1, 2]), ("NOT LIKE", [2, 3, 4]), ("NOT ILIKE", [3, 4])):
            with self.subTest(operador=operador):
                self.verificar_condicao("nome", operador, "A%", ids)

    def test_escape_aspas_listas_subconsultas_e_expressoes(self):
        self.verificar_condicao("nome", "=", "O'Brien", [3])
        self.verificar_condicao("nome", "ILIKE", "%O'Brien%", [3])
        self.verificar_condicao("nome", "IN", "'O''Brien', 'Ana'", [1, 3])
        self.verificar_condicao("nome", "=", "O'Brien'; DROP TABLE clientes; --", [])
        self.assertEqual(self.observar("SELECT count(*) FROM clientes"), [(5,)])
        self.consulta()
        b = self.novo("WHERE")
        self.selecionar(b, "id")
        b.campos_widgets["comparador"].combo.setCurrentText("IN")
        b.campos_widgets["valor1"].modo.setCurrentText("Expressão SQL")
        b.campos_widgets["valor1"].combo.setEditText(f"SELECT id FROM {self.esquema}.clientes WHERE plano='Premium'")
        self.novo("ORDER BY", "c.id")
        self.assertEqual(self.executar().linhas, [(1,), (3,)])
        b.campos_widgets["comparador"].combo.setCurrentText("=")
        b.campos_widgets["valor1"].combo.setEditText("120 / 60")
        self.assertEqual(self.executar().linhas, [(2,)])

    def test_datas_timestamp_boolean_e_bigint(self):
        for nome, valor, esperado in (("nascimento", QDate(2021, 1, 1), [(2,)]),
                                      ("cadastro", QDateTime(2021, 1, 1, 12, 30, 0), [(2,)]),
                                      ("ativo", "FALSE", [(2,), (4,)]),
                                      ("contador", "30000000000", [(3,)])):
            with self.subTest(coluna=nome):
                self.consulta()
                b = self.novo("WHERE")
                self.selecionar(b, nome)
                campo = b.campos_widgets["valor1"]
                if isinstance(valor, QDate):
                    campo.data.setDate(valor)
                elif isinstance(valor, QDateTime):
                    campo.data_hora.setDateTime(valor)
                else:
                    campo.combo.setCurrentText(valor)
                self.novo("ORDER BY", "c.id")
                self.assertEqual(self.executar().linhas, esperado)

    def test_multiplos_joins_aliases_e_colunas_id_duplicadas(self):
        self.consulta()
        for alias, esquerda_alias, esquerda_coluna in (("p", "c", "plano_id"), ("p2", "p", "id")):
            self.relacao("INNER JOIN", "planos", alias)
            b = self.novo("ON")
            self.selecionar(b, esquerda_coluna, esquerda_alias)
            self.selecionar(b, "id", alias, "valor1")
        b = self.novo("WHERE")
        self.selecionar(b, "titulo", "p2")
        b.campos_widgets["valor1"].combo.setEditText("Premium")
        ordem = self.novo("ORDER BY")
        self.selecionar(ordem, "id")
        ordem.campos_widgets["direcao"].combo.setCurrentText("DESC")
        self.assertEqual(self.executar().linhas, [(3,), (1,)])

    def test_where_and_or_preservam_ordem_e_grupo_limit(self):
        self.consulta()
        for comando, coluna, valor in (("WHERE", "id", "1"), ("OR", "id", "2"), ("AND", "plano", "Free")):
            b = self.novo(comando)
            self.selecionar(b, coluna)
            b.campos_widgets["valor1"].combo.setEditText(valor)
        self.novo("ORDER BY", "c.id")
        self.assertEqual(self.executar().linhas, [(1,), (2,)])
        self.c.limpar()
        self.novo("SELECT", "c.plano, count(*)")
        self.relacao()
        b = self.novo("GROUP BY")
        self.selecionar(b, "plano")
        self.novo("ORDER BY", "c.plano")
        b = self.novo("LIMIT")
        b.campos_widgets["quantidade"].combo.setEditText("1")
        self.assertEqual(self.executar().linhas, [("Free", 2)])

    def test_metadados_tipos_fk_limites_e_nenhuma_consulta_de_senhas(self):
        self.consulta()
        b = self.novo("WHERE")
        self.selecionar(b, "plano_id")
        sugestoes = [b.campos_widgets["valor1"].combo.itemText(i) for i in range(b.campos_widgets["valor1"].combo.count())]
        self.assertIn("3", sugestoes)  # ID na tabela referenciada, ainda não usado por clientes.
        with patch.object(self.c.metadados.executor, "executar", wraps=self.c.metadados.executor.executar) as consulta:
            self.selecionar(b, "senha")
            consulta.assert_not_called()
        self.assertEqual(b.campos_widgets["valor1"].combo.count(), 0)
        self.observar("INSERT INTO clientes(id,nome) SELECT n, 'nome_' || n FROM generate_series(10, 1000) n")
        self.c.btn_metadados.click()
        self.selecionar(b, "nome")
        self.assertLessEqual(b.campos_widgets["valor1"].combo.count(), 30)
        b.campos_widgets["valor1"].combo.setEditText("O'Brien")
        self.observar("ALTER TABLE clientes ADD COLUMN nova boolean DEFAULT TRUE")
        self.c.btn_metadados.click()
        self.assertEqual(b.campos_widgets["valor1"].combo.currentText(), "O'Brien")
        self.selecionar(b, "nova")
        self.assertEqual(b.modelo.campos["coluna"].coluna.familia, "booleano")
        self.assertFalse(b.campos_widgets["valor1"].combo.isEditable())

    def test_update_set_e_todas_as_operacoes_de_alter_table(self):
        self.c.limpar()
        self.relacao("UPDATE")
        b = self.novo("SET")
        self.selecionar(b, "plano")
        b.campos_widgets["valor1"].combo.setEditText("Premium's")
        b = self.novo("WHERE")
        self.selecionar(b, "id")
        b.campos_widgets["valor1"].combo.setEditText("2")
        self.executar()
        self.assertEqual(self.observar("SELECT plano FROM clientes WHERE id=2"), [("Premium's",)])
        operacoes = (("ADD COLUMN", None, "nova", "INTEGER"), ("ALTER COLUMN TYPE", "nova", "", "TEXT"),
                     ("RENAME COLUMN", "nova", "renomeada", ""), ("DROP COLUMN", "renomeada", "", ""),
                     ("RENAME TO", None, "clientes_renomeados", ""))
        for acao, antiga, nova, tipo in operacoes:
            with self.subTest(acao=acao):
                self.c.limpar()
                self.c.btn_metadados.click()
                b = self.novo("ALTER TABLE")
                campos = b.campos_widgets
                campos["tabela"].combo.setEditText(f"{self.esquema}.clientes")
                campos["acao"].combo.setCurrentText(acao)
                if antiga:
                    self.selecionar(b, antiga, "", "coluna_alterar")
                campos["novo_nome"].combo.setEditText(nova)
                if tipo:
                    campos["tipo"].combo.setEditText(tipo)
                self.executar()
                if acao in ("ADD COLUMN", "ALTER COLUMN TYPE"):
                    self.assertEqual(self.observar("SELECT data_type FROM information_schema.columns "
                                                  f"WHERE table_schema='{self.esquema}' AND table_name='clientes' "
                                                  "AND column_name='nova'"), [("integer" if acao == "ADD COLUMN" else "text",)])
                elif acao == "RENAME COLUMN":
                    self.assertEqual(self.observar("SELECT renomeada FROM clientes WHERE id=1"), [(None,)])
                elif acao == "DROP COLUMN":
                    self.assertEqual(self.observar("SELECT count(*) FROM information_schema.columns "
                                                  f"WHERE table_schema='{self.esquema}' AND table_name='clientes' "
                                                  "AND column_name='renomeada'"), [(0,)])
                else:
                    self.assertEqual(self.observar("SELECT count(*) FROM clientes_renomeados"), [(5,)])

    def test_alias_atualizado_preserva_valores_e_navegacao(self):
        self.consulta()
        b = self.novo("WHERE")
        self.selecionar(b, "nome")
        b.campos_widgets["comparador"].combo.setCurrentText("BETWEEN")
        b.campos_widgets["valor1"].combo.setEditText("A")
        b.campos_widgets["valor2"].combo.setEditText("Z")
        relacao = self.c.blocos[1]
        relacao.campos_widgets["alias"].combo.setEditText("novo_alias")
        self.assertIn('"novo_alias"."nome" BETWEEN \'A\' AND \'Z\'', self.c.comando.toPlainText())
        self.g.abrir("terminal")
        self.g.abrir("blocos")
        self.assertIs(self.c.blocos[2], b)
        self.assertEqual(b.campos_widgets["valor1"].combo.currentText(), "A")
        self.assertEqual(b.campos_widgets["valor2"].combo.currentText(), "Z")

    def test_alias_nao_ascii_respeita_identificadores_utf8_do_postgresql(self):
        # PostgreSQL preserva a letra não ASCII de um identificador sem aspas.
        self.assertEqual(self.observar("SELECT Á.id FROM clientes AS Á WHERE Á.id=1"), [(1,)])
        self.c.limpar()
        self.novo("SELECT", "Á.id")
        self.relacao(alias="Á")
        self.novo("WHERE", "Á.id=1")
        self.assertEqual(self.executar().linhas, [(1,)])
        self.observar("CREATE TABLE Árvore (id integer); INSERT INTO Árvore VALUES (7)")
        self.c.btn_metadados.click()
        self.c.limpar()
        self.novo("SELECT", "Á.id")
        self.relacao(tabela="Árvore", alias="Á")
        bloco = self.novo("WHERE")
        self.selecionar(bloco, "id", "Á")
        bloco.campos_widgets["valor1"].combo.setEditText("7")
        self.assertEqual(self.executar().linhas, [(7,)])
        self.assertEqual(self.observar("SELECT Nome$42.id FROM clientes AS Nome$42 WHERE Nome$42.id=1"), [(1,)])
        self.c.limpar()
        self.novo("SELECT", "Nome$42.id")
        self.relacao(alias="Nome$42")
        self.novo("WHERE", "Nome$42.id=1")
        self.assertEqual(self.executar().linhas, [(1,)])
