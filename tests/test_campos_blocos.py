"""Comparadores, literais, aliases e dependências da interface sem banco real."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"))

from PySide6.QtCore import QCoreApplication, QDate, QDateTime, QEvent
from PySide6.QtWidgets import QApplication

from src.Interface.gerenciador_janelas import GerenciadorJanelas
from src.Operacoes.blocos import BlocoSQL, MetadadosBlocos
from src.Operacoes.campos_blocos import (
    COMPARADORES, Coluna, OpcaoColuna, colunas_no_contexto, comparadores_compativeis, literal_sql, nome_identificador,
)
from src.Operacoes.tabela import Tabela
from src.Operacoes.terminal import ResultadoTerminal


def colunas_exemplo():
    return [Coluna("s", "clientes", nome, tipo, udt) for nome, tipo, udt in (
        ("id", "integer", "int4"), ("nome", "text", "text"), ("plano", "character varying", "varchar"),
        ("nascimento", "date", "date"), ("cadastro", "timestamp without time zone", "timestamp"),
        ("ativo", "boolean", "bool"), ("senha", "text", "text"),
    )] + [Coluna("s", "pedidos", "id", "bigint", "int8"),
          Coluna("s", "pedidos", "cliente_id", "integer", "int4",
                 {"esquema": "s", "tabela": "clientes", "nome": "id"})]


class CamposSQLTest(unittest.TestCase):
    def test_identificadores_utf8_e_cifrao_preservam_a_semantica_do_postgresql(self):
        self.assertEqual(nome_identificador("Árvore"), "Árvore")
        self.assertEqual(nome_identificador("MÚSICA"), "mÚsica")
        self.assertEqual(nome_identificador("Nome$42"), "nome$42")
        self.assertEqual(nome_identificador('"ÁRVORE"'), "ÁRVORE")
        opcoes = colunas_no_contexto([Coluna("s", "Árvore", "id", "integer")], ["s.Árvore AS Á"])
        self.assertEqual([opcao.sql for opcao in opcoes], ['"Á"."id"'])

    def test_todos_comparadores_e_tipos(self):
        texto, numero, booleano = colunas_exemplo()[1], colunas_exemplo()[0], colunas_exemplo()[5]
        self.assertEqual(comparadores_compativeis(texto), COMPARADORES)
        for tipo in (numero, colunas_exemplo()[3], colunas_exemplo()[4]):
            self.assertNotIn("LIKE", comparadores_compativeis(tipo))
            self.assertIn("BETWEEN", comparadores_compativeis(tipo))
        self.assertEqual(comparadores_compativeis(booleano), ("=", "<>", "!=", "IN", "NOT IN", "IS NULL", "IS NOT NULL"))
        for operador in COMPARADORES:
            with self.subTest(operador=operador):
                b = BlocoSQL("WHERE", estruturado=True, campos={
                    "coluna": OpcaoColuna(texto, "c"), "comparador": operador,
                    "valor1": "O'Brien", "valor2": "Z", "modo_valor1": "Literal",
                })
                sql = b.fragmento()
                self.assertTrue(sql.startswith('WHERE "c"."nome" ' + operador))
                if operador in ("IS NULL", "IS NOT NULL"):
                    self.assertNotIn("Brien", sql)
                else:
                    self.assertIn("O''Brien", sql)

    def test_literais_referencias_expressoes_e_lista_com_aspas(self):
        self.assertEqual(literal_sql("O'Brien"), "'O''Brien'")
        self.assertEqual(literal_sql("a\\b"), "E'a\\\\b'")
        self.assertEqual(literal_sql("180", colunas_exemplo()[0]), "180")
        self.assertEqual(literal_sql("FALSE", colunas_exemplo()[5]), "FALSE")
        self.assertEqual(literal_sql("1); DROP TABLE clientes", colunas_exemplo()[0]), "'1); DROP TABLE clientes'")
        b = BlocoSQL("WHERE", estruturado=True, campos={"coluna": OpcaoColuna(colunas_exemplo()[1], "c"),
                     "comparador": "IN", "valor1": "'O''Brien', 'a,b', ' spaced '"})
        self.assertEqual(b.fragmento(), 'WHERE "c"."nome" IN (\'O\'\'Brien\', \'a,b\', \' spaced \')')
        b.campos.update(modo_valor1="Expressão SQL", valor1="SELECT nome FROM outras")
        self.assertEqual(b.fragmento(), 'WHERE "c"."nome" IN (SELECT nome FROM outras)')
        b.campos.update(comparador="=", modo_valor1="Coluna", valor1=OpcaoColuna(colunas_exemplo()[2], "c"))
        self.assertEqual(b.fragmento(), 'WHERE "c"."nome" = "c"."plano"')

    def test_aliases_colunas_duplicadas_e_identificadores_com_aspas(self):
        opcoes = colunas_no_contexto(colunas_exemplo(), ["s.clientes AS c", "s.pedidos p"])
        self.assertIn('"c"."id"', [o.sql for o in opcoes])
        self.assertIn('"p"."id"', [o.sql for o in opcoes])
        self.assertEqual(len([o for o in opcoes if o.coluna.nome == "id"]), 2)
        duplas = colunas_no_contexto(colunas_exemplo(), ["s.clientes a", "s.clientes b"])
        self.assertEqual(len(duplas), 14)
        misturada = Coluna("Meu Esquema", "Minha Tabela", 'Nome "Especial"', "text")
        opcoes = colunas_no_contexto([misturada], ['"Meu Esquema"."Minha Tabela" AS "Meu Alias"'])
        self.assertEqual(opcoes[0].sql, '"Meu Alias"."Nome ""Especial"""')

    def test_sugestoes_limitadas_fk_e_protecao_de_senhas(self):
        m = MetadadosBlocos()
        with patch.object(m.executor, "executar", return_value=ResultadoTerminal(linhas=[("1",), ("2",)])) as executar:
            for nome in ("senha", "password_hash", "hashed_password", "pwd", "passwd"):
                self.assertEqual(m.valores_distintos(Coluna("s", "t", nome, "text")), [])
            executar.assert_not_called()
            fk = colunas_exemplo()[-1]
            self.assertEqual(m.valores_distintos(fk), ["1", "2"])
            sql = executar.call_args.args[0]
            self.assertIn('FROM "s"."clientes"', sql)
            self.assertIn('"id"::text', sql)
            self.assertIn("LIMIT 200", sql)
            self.assertTrue(sql.endswith("LIMIT 30"))
            m.valores_distintos(fk)
            executar.assert_called_once()


class CamposInterfaceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.patches = [patch.object(Tabela, "executar", return_value=[]),
                        patch("src.Operacoes.blocos.MetadadosBlocos.atualizar", return_value=ResultadoTerminal()),
                        patch("src.Operacoes.blocos.MetadadosBlocos.valores_distintos", return_value=["1", "2"]),
                        patch("src.Banco.conexao.psycopg2.connect", side_effect=AssertionError("Banco original proibido"))]
        for p in self.patches:
            p.start()
        self.g = GerenciadorJanelas()
        self.c = self.g.controladores["blocos"]
        self.c.metadados.colunas = colunas_exemplo()
        self.c.metadados.dados["tabelas"] = ["s.clientes", "s.pedidos"]
        self.g.abrir("blocos")
        self.c.adicionar_bloco(0, "FROM", "s.clientes AS c")

    def tearDown(self):
        self.g.liberar_janelas()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.g.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        for p in reversed(self.patches):
            p.stop()

    def novo(self, comando):
        b = self.c.adicionar_bloco(len(self.c.blocos), comando)
        self.assertTrue(b.modelo.estruturado)
        return b

    def selecionar(self, b, nome, alias="c", campo="coluna"):
        combo = b.campos_widgets[campo].combo
        indice = next(i for i in range(combo.count()) if combo.itemData(i).coluna.nome == nome
                      and combo.itemData(i).alias == alias)
        combo.setCurrentIndex(indice)

    def test_todos_comparadores_reconstroem_campos_sem_perder_valores(self):
        b = self.novo("WHERE")
        self.selecionar(b, "nome")
        campos = b.campos_widgets
        self.assertFalse(campos["coluna"].combo.isEditable())
        self.assertFalse(campos["comparador"].combo.isEditable())
        campos["valor1"].combo.setEditText("O'Brien")
        for comparador in COMPARADORES:
            campos["comparador"].combo.setCurrentText(comparador)
            self.assertEqual(campos["valor1"].janela.isHidden(), comparador in ("IS NULL", "IS NOT NULL"))
            self.assertEqual(campos["valor2"].janela.isHidden(), comparador not in ("BETWEEN", "NOT BETWEEN"))
            self.assertEqual(b.modelo.campos["valor1"], "O'Brien")
            if comparador in ("BETWEEN", "NOT BETWEEN"):
                campos["valor2"].combo.setEditText("Z")
        campos["comparador"].combo.setCurrentText("BETWEEN")
        self.assertEqual(campos["valor2"].combo.currentText(), "Z")
        self.assertIn("'O''Brien' AND 'Z'", self.c.comando.toPlainText())
        self.selecionar(b, "plano")
        self.assertEqual(b.modelo.campos["valor1"], "O'Brien")
        self.assertEqual(b.modelo.campos["valor2"], "Z")

    def test_tipos_datas_booleanos_e_restricao_de_comparadores(self):
        b = self.novo("WHERE")
        self.selecionar(b, "nome")
        b.campos_widgets["comparador"].combo.setCurrentText("LIKE")
        self.selecionar(b, "id")
        campos = b.campos_widgets
        self.assertEqual(campos["comparador"].combo.currentText(), "=")
        self.assertNotIn("LIKE", [campos["comparador"].combo.itemText(i) for i in range(campos["comparador"].combo.count())])
        campos["valor1"].combo.setEditText("180")
        self.assertTrue(b.modelo.fragmento().endswith("= 180"))
        self.selecionar(b, "nascimento")
        self.assertIs(campos["valor1"].editor, campos["valor1"].data)
        campos["valor1"].data.setDate(QDate(2020, 1, 2))
        self.assertTrue(b.modelo.fragmento().endswith("= '2020-01-02'"))
        self.selecionar(b, "cadastro")
        self.assertIs(campos["valor1"].editor, campos["valor1"].data_hora)
        campos["valor1"].data_hora.setDateTime(QDateTime(2021, 3, 4, 0, 0, 0))
        self.assertIn("2021-03-04", b.modelo.fragmento())
        self.selecionar(b, "ativo")
        self.assertFalse(campos["valor1"].combo.isEditable())
        campos["valor1"].combo.setCurrentText("FALSE")
        self.assertTrue(b.modelo.fragmento().endswith("= FALSE"))

    def test_modos_literais_expressoes_colunas_e_preservacao(self):
        b = self.novo("WHERE")
        self.selecionar(b, "nome")
        campo = b.campos_widgets["valor1"]
        campo.combo.setEditText("Premium")
        campo.modo.setCurrentText("Expressão SQL")
        campo.combo.setEditText("upper('premium')")
        self.assertIn("= upper('premium')", b.modelo.fragmento())
        campo.modo.setCurrentText("Literal")
        self.assertEqual(campo.combo.currentText(), "Premium")
        campo.modo.setCurrentText("Expressão SQL")
        self.assertEqual(campo.combo.currentText(), "upper('premium')")
        campo.modo.setCurrentText("Coluna")
        self.assertFalse(campo.combo.isEditable())
        self.selecionar(b, "plano", campo="valor1")
        self.assertTrue(b.modelo.fragmento().endswith('= "c"."plano"'))
        self.g.abrir("terminal")
        self.g.abrir("blocos")
        self.assertIs(self.c.blocos[-1], b)
        self.assertEqual(campo.modo.currentText(), "Coluna")

    def test_relacoes_aliases_on_order_group_limit_e_set(self):
        relacao = self.novo("INNER JOIN")
        relacao.campos_widgets["tabela"].combo.setEditText("s.pedidos")
        relacao.campos_widgets["alias"].combo.setEditText("p")
        on = self.novo("ON")
        self.selecionar(on, "id", alias="c")
        self.selecionar(on, "cliente_id", alias="p", campo="valor1")
        self.assertEqual(on.modelo.fragmento(), 'ON "c"."id" = "p"."cliente_id"')
        ordem = self.novo("ORDER BY")
        self.selecionar(ordem, "nome")
        ordem.campos_widgets["direcao"].combo.setCurrentText("DESC")
        self.assertEqual(ordem.modelo.fragmento(), 'ORDER BY "c"."nome" DESC')
        grupo = self.novo("GROUP BY")
        self.selecionar(grupo, "plano")
        self.assertEqual(grupo.modelo.fragmento(), 'GROUP BY "c"."plano"')
        limite = self.novo("LIMIT")
        limite.campos_widgets["quantidade"].combo.setEditText("5")
        self.assertEqual(limite.modelo.fragmento(), "LIMIT 5")
        atribuicao = self.novo("SET")
        self.selecionar(atribuicao, "plano")
        atribuicao.campos_widgets["valor1"].combo.setEditText("Premium")
        self.assertEqual(atribuicao.modelo.fragmento(), 'SET "plano" = \'Premium\'')

    def test_alter_table_campos_dependem_da_acao(self):
        b = self.novo("ALTER TABLE")
        campos = b.campos_widgets
        campos["tabela"].combo.setEditText("s.clientes")
        campos["novo_nome"].combo.setEditText("nova_coluna")
        campos["tipo"].combo.setEditText("INTEGER")
        self.assertEqual(b.modelo.fragmento(), 'ALTER TABLE s.clientes ADD COLUMN "nova_coluna" INTEGER')
        campos["acao"].combo.setCurrentText("RENAME COLUMN")
        self.assertFalse(campos["coluna_alterar"].janela.isHidden())
        self.assertTrue(campos["tipo"].janela.isHidden())
        self.selecionar(b, "plano", alias="", campo="coluna_alterar")
        campos["novo_nome"].combo.setEditText("categoria")
        self.assertEqual(b.modelo.fragmento(), 'ALTER TABLE s.clientes RENAME COLUMN "plano" TO "categoria"')
        campos["acao"].combo.setCurrentText("ADD COLUMN")
        self.assertEqual(campos["tipo"].combo.currentText(), "INTEGER")

    def test_texto_livre_continua_disponivel_e_compartilhamento_where_and_or(self):
        b = self.novo("WHERE")
        self.selecionar(b, "nome")
        b.campos_widgets["valor1"].combo.setEditText("Premium")
        b.comando.setCurrentText("AND")
        self.assertEqual(b.modelo.fragmento(), 'AND "c"."nome" = \'Premium\'')
        b.comando.setCurrentText("OR")
        self.assertEqual(b.campos_widgets["valor1"].combo.currentText(), "Premium")
        b.modo.setCurrentText("Texto livre")
        b.combo.setEditText("qualquer_expressao IN (SELECT x FROM t)")
        self.assertEqual(b.modelo.fragmento(), "OR qualquer_expressao IN (SELECT x FROM t)")
        b.modo.setCurrentText("Campos")
        self.assertEqual(b.campos_widgets["valor1"].combo.currentText(), "Premium")
