"""Aplica os scripts de sql/ em um PostgreSQL descartável e confere regras e senhas."""
import os
from pathlib import Path
import unittest

import psycopg2

from src.Banco.conexao import conectar
from src.Operacoes.senha import conferir_senha, proteger_senha
from src.Operacoes.usuario import Usuario
from postgres_temporario import PostgresTemporario

ROOT = Path(__file__).resolve().parents[1]


class SenhaTest(unittest.TestCase):
    def test_protege_confere_e_nao_protege_duas_vezes(self):
        protegida = proteger_senha("segredo")
        self.assertNotIn("segredo", protegida)
        self.assertLessEqual(len(protegida), 255)
        self.assertTrue(conferir_senha("segredo", protegida))
        self.assertFalse(conferir_senha("outra", protegida))
        self.assertFalse(conferir_senha("segredo", "segredo"))
        self.assertEqual(proteger_senha(protegida), protegida)
        self.assertNotEqual(proteger_senha("segredo"), protegida)


@unittest.skipUnless(os.getenv("SCUTIFY_TEST_POSTGRES") == "1", "Defina SCUTIFY_TEST_POSTGRES=1")
class ProjetoSQLTest(PostgresTemporario, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.rodar("psql", "-X", "-h", "127.0.0.1", "-p", str(cls.porta), "-U", "scutify_test",
                  "-d", "postgres", "-f", str(ROOT / "sql" / "instalar.sql"))

    def consultar(self, sql):
        conexao = conectar()
        try:
            with conexao.cursor() as cursor:
                cursor.execute(sql)
                return cursor.fetchall()
        finally:
            conexao.close()

    def test_todas_as_tabelas_visoes_e_materializadas_tem_dados(self):
        for consulta, quantidade in (
                ("SELECT tablename FROM pg_tables WHERE schemaname = 'public'", 8),
                ("SELECT viewname FROM pg_views WHERE schemaname = 'public'", 10),
                ("SELECT matviewname FROM pg_matviews WHERE schemaname = 'public'", 10)):
            nomes = [linha[0] for linha in self.consultar(consulta)]
            self.assertEqual(len(nomes), quantidade)
            for nome in nomes:
                with self.subTest(nome=nome):
                    self.assertGreater(self.consultar(f"SELECT count(*) FROM public.{nome}")[0][0], 0)

    def test_arquivo_de_consultas_executa_sem_erro(self):
        self.rodar("psql", "-X", "-v", "ON_ERROR_STOP=1", "-h", "127.0.0.1", "-p", str(self.porta),
                   "-U", "scutify_test", "-d", "postgres", "-c", "\\encoding UTF8",
                   "-f", str(ROOT / "sql" / "05_consultas.sql"))

    def test_restricoes_e_gatilho_recusam_dados_invalidos(self):
        for sql, erro in (
                ("UPDATE public.musica SET duracao = 0 WHERE id_musica = 1", psycopg2.errors.CheckViolation),
                ("UPDATE public.usuario SET plano = 'Ouro' WHERE id_usuario = 1", psycopg2.errors.CheckViolation),
                ("UPDATE public.playlist SET visibilidade = 'x' WHERE id_playlist = 1", psycopg2.errors.CheckViolation),
                ("UPDATE public.musica SET numero_faixa = 2 WHERE id_musica = 1", psycopg2.errors.UniqueViolation),
                ("UPDATE public.playlist_musica SET ordem = 2 WHERE id_playlist = 1 AND ordem = 1",
                 psycopg2.errors.UniqueViolation),
                ("INSERT INTO public.historico_reproducao (id_usuario, id_musica, data_hora) "
                 "VALUES (1, 1, '2000-01-01')", psycopg2.errors.RaiseException)):
            with self.subTest(sql=sql):
                conexao = conectar()
                try:
                    with conexao.cursor() as cursor, self.assertRaises(erro):
                        cursor.execute(sql)
                finally:
                    conexao.close()

    def test_aplicacao_grava_hash_e_preserva_ao_atualizar(self):
        usuario = Usuario()
        usuario.inserir(("Teste", "teste@example.com", "segredo", "2000-01-01", "Premium"))
        try:
            registro = usuario.selecionar("email = %s", ("teste@example.com",))[0]
            self.assertTrue(conferir_senha("segredo", registro[3]))
            usuario.atualizar(("Teste 2", *registro[2:], registro[0]))
            atualizado = usuario.selecionar("id_usuario = %s", (registro[0],))[0]
            self.assertEqual(atualizado[1], "Teste 2")
            self.assertEqual(atualizado[3], registro[3])
        finally:
            usuario.deletar("email = %s", ("teste@example.com",))


if __name__ == "__main__":
    unittest.main()
