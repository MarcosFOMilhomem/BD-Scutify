"""Aplica os scripts de sql/ em um PostgreSQL descartável e confere regras e senhas."""
import os
from pathlib import Path
import unittest

from src.Banco.conexao import conectar
from src.Banco.driver.exceptions import ServerError
from src.Operacoes.consulta_visual import (
    CONSULTA_VISOES, EXEMPLOS, FONTES, Consulta, consulta_exemplo, fontes_das_visoes,
)
from src.Operacoes.mais_tocadas import MaisTocadas
from src.Operacoes.pesquisa import condicao_pesquisa
from src.Operacoes.senha import conferir_senha, proteger_senha
from src.Operacoes.terminal import Terminal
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
        cls.psql("-f", str(ROOT / "sql" / "instalar.sql"))

    @classmethod
    def psql(cls, *args):
        arquivo = cls.raiz / "pgpass"
        arquivo.touch(mode=0o600, exist_ok=False)
        try:
            arquivo.write_text(f"127.0.0.1:{cls.porta}:postgres:scutify_test:{cls.senha}\n", encoding="utf-8")
            ambiente = dict(os.environ, PGPASSFILE=str(arquivo))
            ambiente.pop("PGPASSWORD", None)
            cls.rodar("psql", "-X", "-w", "-h", "127.0.0.1", "-p", str(cls.porta),
                      "-U", "scutify_test", "-d", "postgres", *args, env=ambiente)
        finally:
            arquivo.unlink()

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
        self.psql("-v", "ON_ERROR_STOP=1", "-c", "\\encoding UTF8",
                  "-f", str(ROOT / "sql" / "05_consultas.sql"))

    def test_restricoes_e_gatilho_recusam_dados_invalidos(self):
        from psycopg2 import Error

        for sql, erro in (
                ("UPDATE public.musica SET duracao = 0 WHERE id_musica = 1", "23514"),
                ("UPDATE public.usuario SET plano = 'Ouro' WHERE id_usuario = 1", "23514"),
                ("UPDATE public.playlist SET visibilidade = 'x' WHERE id_playlist = 1", "23514"),
                ("UPDATE public.musica SET numero_faixa = 2 WHERE id_musica = 1", "23505"),
                ("UPDATE public.playlist_musica SET ordem = 2 WHERE id_playlist = 1 AND ordem = 1",
                 "23505"),
                ("INSERT INTO public.historico_reproducao (id_usuario, id_musica, data_hora) "
                 "VALUES (1, 1, '2000-01-01')", "P0001")):
            with self.subTest(sql=sql):
                conexao = conectar()
                try:
                    with conexao.cursor() as cursor, self.assertRaises((Error, ServerError)) as capturado:
                        cursor.execute(sql)
                    self.assertEqual(capturado.exception.pgcode, erro)
                finally:
                    conexao.close()

    def test_pesquisa_parametrizada_combina_texto_literal_periodo_e_plano(self):
        usuario = Usuario()
        email = "pesquisa@example.test"
        usuario.inserir(("Busca O'Neil%_!", email, "segredo", "2000-02-29", "Premium"))
        self.addCleanup(usuario.deletar, "email = %s", (email,))
        condicao, parametros = condicao_pesquisa((
            ("nome", "texto", "O'Neil%_!"),
            ("data_nascimento", "data", "02/2000"),
            ("plano", "exato", "Premium"),
        ))
        self.assertEqual([registro[2] for registro in usuario.selecionar(condicao, parametros)], [email])

    def test_consultas_visuais_atualizam_relatorios_e_fecham_a_sessao(self):
        terminal = Terminal()
        self.addCleanup(terminal.fechar)
        fontes = {**FONTES, **fontes_das_visoes(self.consultar(CONSULTA_VISOES))}
        for pergunta, chave, argumentos in EXEMPLOS:
            with self.subTest(pergunta=pergunta):
                consulta = consulta_exemplo(fontes[chave], argumentos)
                resultado = terminal.executar(consulta.sql())
                self.assertEqual(resultado.erro, "")
                self.assertEqual(resultado.colunas, [titulo for titulo, _ in consulta.colunas()])
        self.assertEqual(terminal.executar("CALL public.pr_atualizar_materializadas()").erro, "")
        conexao = terminal.conexao
        terminal.fechar()
        self.assertTrue(conexao.closed)

    def test_ranking_da_tela_inicial(self):
        ranking = MaisTocadas().selecionar()
        self.assertGreater(len(ranking), 0)
        self.assertLessEqual(len(ranking), 10)
        contagens = [linha[3] for linha in ranking]
        self.assertEqual(contagens, sorted(contagens, reverse=True))

    def test_navegacao_preserva_sessoes_e_encerramento_fecha_conexoes(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QCoreApplication, QEvent
        from PySide6.QtWidgets import QApplication
        from shiboken6 import isValid
        from src.Interface.gerenciador_janelas import GerenciadorJanelas

        app = QApplication.instance() or QApplication([])
        g = GerenciadorJanelas()
        self.addCleanup(g.deleteLater)
        self.addCleanup(g.liberar_janelas)
        self.assertTrue(g.abrir("terminal"))
        terminal = g.controladores["terminal"].operacoes
        self.assertEqual(terminal.executar("BEGIN; SELECT 42").linhas, [(42,)])
        conexao = terminal.conexao
        self.assertTrue(g.abrir("blocos"))
        metadados = g.controladores["blocos"].metadados.executor.conexao
        self.assertTrue(g.abrir("blocos_visual"))
        visual = g.controladores["blocos_visual"].operacoes.conexao
        self.assertTrue(g.abrir("terminal"))
        self.assertIs(terminal.conexao, conexao)
        self.assertEqual(terminal.executar("SELECT 42").linhas, [(42,)])
        self.assertTrue(all(c is not None and not c.closed for c in (conexao, metadados, visual)))
        principal = g.principal
        g.liberar_janelas()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertFalse(isValid(principal))
        self.assertTrue(all(c.closed for c in (conexao, metadados, visual)))

    def test_consulta_visual_escapa_rotulos_da_visao(self):
        terminal = Terminal()
        self.addCleanup(terminal.fechar)
        criado = terminal.executar('CREATE VIEW public.vw_teste_rotulo AS SELECT 7 AS "total""real"')
        self.assertEqual(criado.erro, "")
        self.addCleanup(terminal.executar, "DROP VIEW public.vw_teste_rotulo")
        fonte = fontes_das_visoes(self.consultar(CONSULTA_VISOES))["vw_teste_rotulo"]
        for consulta in (Consulta(fonte), Consulta(fonte, grupo='total"real', medida='soma:total"real')):
            resultado = terminal.executar(consulta.sql())
            self.assertEqual(resultado.erro, "")
            self.assertEqual(resultado.colunas, [titulo for titulo, _ in consulta.colunas()])
            self.assertEqual(resultado.linhas[0][0], 7)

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
