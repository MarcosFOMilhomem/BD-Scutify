"""SQL real somente em um cluster temporário criado por estes testes.

PowerShell: $env:SCUTIFY_TEST_POSTGRES = '1'
python -B -m unittest discover -s tests -p test_terminal.py -v
"""
import os
import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4

import psycopg2
from src.Banco.driver.exceptions import ServerError
from psycopg2.extensions import TRANSACTION_STATUS_IDLE, TRANSACTION_STATUS_INTRANS

from postgres_temporario import PostgresTemporario

from src.Banco.conexao import conectar
from src.Operacoes.terminal import Terminal


class TerminalTest(unittest.TestCase):
    def test_texto_integral_conexao_reutilizada_sem_commit_automatico(self):
        conexao = MagicMock(closed=False)
        cursor = conexao.cursor.return_value
        cursor.description = [("valor",)]
        cursor.fetchall.return_value = [(1,)]
        cursor.statusmessage = "SELECT 1"
        conexao.notices = []
        terminal = Terminal()
        sql = "  SELECT 'a;b';\nSELECT 1;  \n"
        with patch("src.Operacoes.terminal.conectar", return_value=conexao) as conectar:
            resultado = terminal.executar(sql)
            terminal.executar("BEGIN")
            conectar.assert_called_once_with()
        self.assertEqual(cursor.execute.call_args_list[0].args, (sql,))
        self.assertTrue(conexao.autocommit)
        conexao.commit.assert_not_called()
        self.assertEqual(resultado.colunas, ["valor"])
        self.assertEqual(resultado.linhas, [(1,)])
        terminal.fechar()
        conexao.close.assert_called_once()

    def test_falha_de_conexao_permite_tentar_novamente(self):
        terminal = Terminal()
        with patch("src.Operacoes.terminal.conectar", side_effect=OSError("conexão indisponível")):
            self.assertEqual(terminal.executar("SELECT 1").erro, "conexão indisponível")
            self.assertEqual(terminal.executar("SELECT 2").erro, "conexão indisponível")


@unittest.skipUnless(os.getenv("SCUTIFY_TEST_POSTGRES") == "1", "Requer cluster temporário opt-in")
class TerminalPostgresTest(PostgresTemporario, unittest.TestCase):
    def setUp(self):
        self.terminal = Terminal()
        self.addCleanup(self.terminal.fechar)

    def executar(self, sql):
        resultado = self.terminal.executar(sql)
        self.assertEqual(resultado.erro, "", resultado.erro)
        return resultado

    def preparar_objetos(self):
        """Cada caso tem seu esquema e uma sessão independente para observar efeitos."""
        self.esquema = "terminal_" + uuid4().hex
        self.observador = conectar()
        self.observador.autocommit = True
        self.addCleanup(self.limpar_objetos)
        self.observar(f"CREATE SCHEMA {self.esquema}")
        self.observar(f"SET search_path TO {self.esquema}")
        self.executar(f"SET search_path TO {self.esquema}")

    def observar(self, sql):
        with self.observador.cursor() as cursor:
            cursor.execute(sql)
            return cursor.fetchall() if cursor.description is not None else []

    def limpar_objetos(self):
        # Fecha primeiro a sessão testada, inclusive qualquer transação pendente.
        self.terminal.fechar()
        try:
            self.observar(f"DROP SCHEMA IF EXISTS {self.esquema} CASCADE")
        finally:
            self.observador.close()

    def criar_tabela(self):
        self.executar("CREATE TABLE itens (id integer PRIMARY KEY, nome text)")
        self.executar("INSERT INTO itens VALUES (1, 'original')")

    def criar_funcao_trigger(self):
        self.executar("""CREATE FUNCTION normalizar() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    NEW.nome := upper(NEW.nome);
    RETURN NEW;
END;
$$;""")

    def criar_trigger(self):
        self.executar("""CREATE TRIGGER normalizar_nome BEFORE INSERT ON itens
FOR EACH ROW EXECUTE FUNCTION normalizar()""")

    def test_create_table_estrutura_e_dados_reais(self):
        self.preparar_objetos()
        self.criar_tabela()
        self.assertEqual(self.observar("SELECT * FROM itens"), [(1, "original")])
        self.assertEqual(self.observar("SELECT column_name, data_type FROM information_schema.columns "
                                      f"WHERE table_schema='{self.esquema}' AND table_name='itens' "
                                      "ORDER BY ordinal_position"), [("id", "integer"), ("nome", "text")])

    def test_alter_table_modifica_estrutura_e_registros_existentes(self):
        self.preparar_objetos()
        self.criar_tabela()
        self.executar("ALTER TABLE itens ADD COLUMN ativo boolean NOT NULL DEFAULT true")
        self.assertEqual(self.observar("SELECT id, ativo FROM itens"), [(1, True)])
        self.assertEqual(self.observar("SELECT data_type, is_nullable FROM information_schema.columns "
                                      f"WHERE table_schema='{self.esquema}' AND table_name='itens' "
                                      "AND column_name='ativo'"), [("boolean", "NO")])

    def test_create_view_consulta_dados_e_reflete_atualizacoes(self):
        self.preparar_objetos()
        self.criar_tabela()
        self.executar("CREATE VIEW nomes AS SELECT nome FROM itens WHERE id=1")
        self.assertEqual(self.observar("SELECT * FROM nomes"), [("original",)])
        self.executar("UPDATE itens SET nome='alterado' WHERE id=1")
        self.assertEqual(self.observar("SELECT * FROM nomes"), [("alterado",)])
        self.assertEqual(self.observar("SELECT relkind FROM pg_class WHERE oid='nomes'::regclass"), [("v",)])

    def test_create_index_indice_valido_e_unicidade_efetiva(self):
        self.preparar_objetos()
        self.criar_tabela()
        self.executar("CREATE UNIQUE INDEX idx_nome ON itens (nome)")
        self.assertEqual(self.observar("SELECT indisvalid, indisunique FROM pg_index "
                                      "WHERE indexrelid='idx_nome'::regclass"), [(True, True)])
        with self.assertRaises((psycopg2.Error, ServerError)) as erro:
            self.observar("INSERT INTO itens VALUES (2, 'original')")
        self.assertEqual(erro.exception.pgcode, "23505")
        self.assertEqual(self.observar("SELECT count(*) FROM itens"), [(1,)])

    def test_create_function_resultado_e_registro_no_catalogo(self):
        self.preparar_objetos()
        self.executar("""CREATE FUNCTION dobro(valor integer) RETURNS integer
LANGUAGE sql IMMUTABLE AS $$ SELECT valor * 2 $$;""")
        self.assertEqual(self.observar("SELECT dobro(21), dobro(NULL)"), [(42, None)])
        self.assertEqual(self.observar("SELECT to_regprocedure('dobro(integer)') IS NOT NULL"), [(True,)])

    def test_create_trigger_altera_dados_automaticamente(self):
        self.preparar_objetos()
        self.criar_tabela()
        self.criar_funcao_trigger()
        self.criar_trigger()
        self.observar("INSERT INTO itens VALUES (2, 'minusculas')")
        self.assertEqual(self.observar("SELECT nome FROM itens WHERE id=2"), [("MINUSCULAS",)])
        self.assertEqual(self.observar("SELECT tgenabled FROM pg_trigger "
                                      "WHERE tgrelid='itens'::regclass AND tgname='normalizar_nome'"), [("O",)])

    def test_begin_mantem_alteracoes_invisiveis_para_outra_sessao(self):
        self.preparar_objetos()
        self.criar_tabela()
        self.executar("BEGIN")
        self.assertEqual(self.terminal.conexao.get_transaction_status(), TRANSACTION_STATUS_INTRANS)
        self.executar("INSERT INTO itens VALUES (2, 'pendente')")
        self.assertEqual(self.executar("SELECT count(*) FROM itens").linhas, [(2,)])
        self.assertEqual(self.observar("SELECT count(*) FROM itens"), [(1,)])

    def test_commit_torna_dados_visiveis_em_outra_sessao(self):
        self.preparar_objetos()
        self.criar_tabela()
        self.executar("BEGIN")
        self.executar("INSERT INTO itens VALUES (2, 'confirmado')")
        self.assertEqual(self.observar("SELECT count(*) FROM itens"), [(1,)])
        self.executar("COMMIT")
        self.assertEqual(self.terminal.conexao.get_transaction_status(), TRANSACTION_STATUS_IDLE)
        self.assertEqual(self.observar("SELECT nome FROM itens WHERE id=2"), [("confirmado",)])

    def test_rollback_descarta_dados_e_devolve_sessao_ao_estado_livre(self):
        self.preparar_objetos()
        self.criar_tabela()
        self.executar("BEGIN")
        self.executar("INSERT INTO itens VALUES (2, 'descartar')")
        self.assertEqual(self.executar("SELECT count(*) FROM itens").linhas, [(2,)])
        self.executar("ROLLBACK")
        self.assertEqual(self.terminal.conexao.get_transaction_status(), TRANSACTION_STATUS_IDLE)
        self.assertEqual(self.observar("SELECT * FROM itens"), [(1, "original")])
        self.assertEqual(self.executar("SELECT count(*) FROM itens").linhas, [(1,)])

    def test_drop_table_remove_relacao_e_dados(self):
        self.preparar_objetos()
        self.criar_tabela()
        self.assertEqual(self.observar("SELECT count(*) FROM itens"), [(1,)])
        self.executar("DROP TABLE itens")
        self.assertEqual(self.observar("SELECT to_regclass('itens')"), [(None,)])
        with self.assertRaises((psycopg2.Error, ServerError)) as erro:
            self.observar("SELECT * FROM itens")
        self.assertEqual(erro.exception.pgcode, "42P01")

    def test_drop_view_remove_view_e_preserva_tabela(self):
        self.preparar_objetos()
        self.criar_tabela()
        self.executar("CREATE VIEW nomes AS SELECT nome FROM itens")
        self.assertEqual(self.observar("SELECT * FROM nomes"), [("original",)])
        self.executar("DROP VIEW nomes")
        self.assertEqual(self.observar("SELECT to_regclass('nomes')"), [(None,)])
        self.assertEqual(self.observar("SELECT * FROM itens"), [(1, "original")])

    def test_drop_index_remove_indice_e_sua_restricao_de_unicidade(self):
        self.preparar_objetos()
        self.criar_tabela()
        self.executar("CREATE UNIQUE INDEX idx_nome ON itens (nome)")
        self.assertEqual(self.observar("SELECT to_regclass('idx_nome') IS NOT NULL"), [(True,)])
        self.executar("DROP INDEX idx_nome")
        self.assertEqual(self.observar("SELECT to_regclass('idx_nome')"), [(None,)])
        self.observar("INSERT INTO itens VALUES (2, 'original')")
        self.assertEqual(self.observar("SELECT count(*) FROM itens"), [(2,)])

    def test_drop_function_remove_rotina_e_impede_novas_chamadas(self):
        self.preparar_objetos()
        self.executar("CREATE FUNCTION dobro(integer) RETURNS integer LANGUAGE sql AS $$ SELECT $1 * 2 $$")
        self.assertEqual(self.observar("SELECT dobro(21)"), [(42,)])
        self.executar("DROP FUNCTION dobro(integer)")
        self.assertEqual(self.observar("SELECT to_regprocedure('dobro(integer)')"), [(None,)])
        with self.assertRaises((psycopg2.Error, ServerError)) as erro:
            self.observar("SELECT dobro(21)")
        self.assertEqual(erro.exception.pgcode, "42883")

    def test_drop_trigger_remove_efeito_e_preserva_tabela_e_funcao(self):
        self.preparar_objetos()
        self.criar_tabela()
        self.criar_funcao_trigger()
        self.criar_trigger()
        self.observar("INSERT INTO itens VALUES (2, 'antes')")
        self.assertEqual(self.observar("SELECT nome FROM itens WHERE id=2"), [("ANTES",)])
        self.executar("DROP TRIGGER normalizar_nome ON itens")
        self.assertEqual(self.observar("SELECT count(*) FROM pg_trigger "
                                      "WHERE tgrelid='itens'::regclass AND tgname='normalizar_nome'"), [(0,)])
        self.observar("INSERT INTO itens VALUES (3, 'depois')")
        self.assertEqual(self.observar("SELECT nome FROM itens WHERE id=3"), [("depois",)])
        self.assertEqual(self.observar("SELECT to_regprocedure('normalizar()') IS NOT NULL"), [(True,)])

    def test_drop_database_conexao_administrativa_fora_de_transacao(self):
        self.preparar_objetos()
        banco = "terminal_descartavel_" + uuid4().hex
        self.assertEqual(self.observar("SELECT rolsuper FROM pg_roles WHERE rolname=current_user"), [(True,)])
        self.assertEqual(self.executar("SELECT current_database()").linhas, [("postgres",)])
        self.assertTrue(self.terminal.conexao.autocommit)
        self.assertEqual(self.terminal.conexao.get_transaction_status(), TRANSACTION_STATUS_IDLE)
        self.observar(f"CREATE DATABASE {banco}")
        try:
            self.assertEqual(self.observar(f"SELECT count(*) FROM pg_database WHERE datname='{banco}'"), [(1,)])
            # Credenciais exclusivamente do cluster criado por setUpClass.
            filha = psycopg2.connect(host="127.0.0.1", port=self.porta, database=banco,
                                     user="scutify_test", password=self.senha)
            try:
                with filha.cursor() as cursor:
                    cursor.execute("CREATE TABLE marcador (id integer); INSERT INTO marcador VALUES (1)")
                filha.commit()
            finally:
                filha.close()
            self.executar(f"DROP DATABASE {banco}")
            self.assertEqual(self.terminal.conexao.get_transaction_status(), TRANSACTION_STATUS_IDLE)
            self.assertEqual(self.observar(f"SELECT count(*) FROM pg_database WHERE datname='{banco}'"), [(0,)])
            with self.assertRaises(psycopg2.OperationalError):
                psycopg2.connect(host="127.0.0.1", port=self.porta, database=banco,
                                 user="scutify_test", password=self.senha)
        finally:
            self.observar(f"DROP DATABASE IF EXISTS {banco}")

    def test_ddl_dml_dql_dcl_multiplas_instrucoes_e_literais(self):
        resultado = self.executar("""CREATE TEMP TABLE teste (id integer, nome text);
INSERT INTO teste VALUES (1, 'á;--'), (2, NULL);
GRANT SELECT ON teste TO PUBLIC;
SELECT * FROM teste ORDER BY id;""")
        self.assertEqual(resultado.colunas, ["id", "nome"])
        self.assertEqual(resultado.linhas, [(1, "á;--"), (2, None)])
        self.assertEqual(resultado.mensagem, "SELECT 2")
        self.assertEqual(self.executar("UPDATE teste SET nome='novo' WHERE id=1 RETURNING nome").linhas,
                         [("novo",)])
        self.assertEqual(self.executar("DELETE FROM teste WHERE id=2").mensagem, "DELETE 1")
        self.executar("VACUUM teste")
        self.executar("DROP TABLE teste")

    def test_tcl_preserva_transacao_entre_execucoes(self):
        self.executar("CREATE TEMP TABLE teste (id integer)")
        self.executar("BEGIN")
        self.executar("INSERT INTO teste VALUES (1)")
        self.executar("ROLLBACK")
        self.assertEqual(self.executar("SELECT * FROM teste").linhas, [])
        self.executar("BEGIN; INSERT INTO teste VALUES (2)")
        self.executar("COMMIT")
        self.assertEqual(self.executar("SELECT * FROM teste").linhas, [(2,)])

    def test_erro_original_e_recuperacao_da_mesma_sessao(self):
        self.executar("CREATE TEMP TABLE teste (id integer)")
        conexao = self.terminal.conexao
        self.executar("BEGIN; INSERT INTO teste VALUES (1)")
        erro = self.terminal.executar("SELECT 1 / 0")
        self.assertIn("division by zero", erro.erro)
        self.assertTrue(erro.transacao_revertida)
        self.assertIs(self.terminal.conexao, conexao)
        self.assertEqual(self.executar("SELECT * FROM teste").linhas, [])
        self.assertTrue(self.terminal.executar("SELEC inválido").erro)
        self.assertEqual(self.executar("SELECT 42 AS resposta").linhas, [(42,)])

    def test_mensagens_do_postgres_e_bloco_multilinha(self):
        resultado = self.executar("""DO $$
BEGIN
    RAISE NOTICE 'mensagem; original';
END;
$$;""")
        self.assertIn("mensagem; original", "".join(resultado.avisos))
        self.assertEqual(resultado.mensagem, "DO")
        self.assertEqual(self.executar("SELECT '100%' AS valor").linhas, [("100%",)])
