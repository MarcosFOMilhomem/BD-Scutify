"""Comparação com psycopg2 usando exclusivamente PostgreSQL descartável."""
from contextlib import closing
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import os
from pathlib import Path
import shutil
import subprocess
from time import monotonic, sleep
import unittest
from unittest.mock import patch

import psycopg2

from postgres_temporario import PostgresTemporario
from src.Banco.driver import connect
from src.Banco.driver.exceptions import OperationalError, ServerError
from src.Operacoes.album import Album
from src.Operacoes.artista import Artista
from src.Operacoes.genero import Genero
from src.Operacoes.historico_reproducao import HistoricoReproducao
from src.Operacoes.musica import Musica
from src.Operacoes.playlist import Playlist
from src.Operacoes.playlist_musica import PlaylistMusica
from src.Operacoes.usuario import Usuario
from src.Operacoes.senha import proteger_senha


@unittest.skipUnless(os.getenv("SCUTIFY_TEST_POSTGRES") == "1", "Requer cluster temporário opt-in")
class DriverPostgresTest(PostgresTemporario, unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.options = dict(host="127.0.0.1", port=self.porta, database="postgres",
                            user="scutify_test", password=self.senha)
        self.reference = psycopg2.connect(**self.options, sslmode="disable")
        self.driver = connect(**self.options, sslmode="disable")
        self.addCleanup(self.reference.close)
        self.addCleanup(self.driver.close)

    @staticmethod
    def execute(conn, sql, params=None):
        with conn.cursor() as cursor:
            cursor.execute(sql, params)
            columns = tuple(tuple(col) for col in cursor.description or ())
            rows = cursor.fetchall() if cursor.description is not None else None
            return columns, rows, cursor.rowcount, cursor.statusmessage

    def compare(self, sql, params=None):
        expected = self.execute(self.reference, sql, params)
        actual = self.execute(self.driver, sql, params)
        self.assertEqual(actual, expected)
        for row, original in zip(actual[1] or (), expected[1] or ()):
            self.assertEqual(tuple(map(type, row)), tuple(map(type, original)))
        return actual[1]

    def test_dml_metadados_tipos_e_rollback(self):
        self.compare("""CREATE TEMP TABLE itens_driver (
            id integer PRIMARY KEY, nome varchar(60), nota numeric(8,2),
            dia date, hora time, registro timestamptz, duracao interval, dados bytea,
            ativo boolean, opcional text)""")
        self.reference.commit()
        self.driver.commit()
        value = "ação; ' \" \\ %s --"
        self.compare("INSERT INTO itens_driver VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", (
            1, value, Decimal("12.25"), date(2026, 12, 4), time(12, 30, 0, 345),
            datetime(2026, 12, 4, 12, 30, tzinfo=timezone(timedelta(hours=-3))),
            timedelta(days=-1, seconds=36), b"\x00\x81", True, None,
        ))
        self.compare("SELECT * FROM itens_driver WHERE nome = %s", (value,))
        self.compare("UPDATE itens_driver SET ativo = %s WHERE id = %s RETURNING ativo", (False, 1))
        self.compare("DELETE FROM itens_driver WHERE id = %s", (1,))
        self.reference.rollback()
        self.driver.rollback()
        self.assertEqual(self.compare("SELECT * FROM itens_driver"), [])

    def test_join_agregacao_subconsulta_e_cursor(self):
        rows = self.compare("""SELECT a.id, count(b.id) AS n
            FROM (VALUES (1),(2),(3)) a(id)
            LEFT JOIN (VALUES (1),(1),(2)) b(id) ON a.id = b.id
            INNER JOIN (SELECT generate_series(1,3) AS id) c ON c.id = a.id
            GROUP BY a.id HAVING count(b.id) > 0 ORDER BY n DESC""")
        self.assertEqual(rows, [(1, 2), (2, 1)])
        with self.driver.cursor() as cursor:
            cursor.execute("SELECT generate_series(1,4)")
            self.assertEqual(cursor.fetchone(), (1,))
            self.assertEqual(cursor.fetchmany(2), [(2,), (3,)])
            self.assertEqual(cursor.fetchall(), [(4,)])
            self.assertIsNone(cursor.fetchone())

    def test_crud_das_oito_tabelas_do_scutify(self):
        schema = (Path(__file__).resolve().parents[1] / "BD-Scutify.sql").read_text(encoding="utf-8-sig")
        day = "2026-12-04"
        timestamp = "2026-12-04 09:00:00"
        user = ("Usuário", "teste@example.test", proteger_senha("valor de teste"), day, "gratuito")
        fixtures = (
            (Usuario(), "id_usuario", user, user + (timestamp, 1)),
            (Artista(), "id_artista", ("Artista", "Biografia", "BR", ""), ("Artista", "Nova", "BR", "", 1)),
            (Genero(), "id_genero", ("Gênero",), ("Novo", 1)),
            (Album(), "id_album", ("Álbum", day, "", 1), ("Novo", day, "", 1, 1)),
            (Musica(), "id_musica", ("Música", 120, 1, "", 1, 1), ("Música", 125, 1, "", 1, 1, 1)),
            (Playlist(), "id_playlist", ("Playlist", "", "privada", 1), ("Nova", "", "privada", 1, 1)),
            (PlaylistMusica(), "id_playlist", (1, 1, 1, timestamp), (2, timestamp, 1, 1)),
            (HistoricoReproducao(), "id_historico", (1, 1, timestamp), (1, 1, day + " 10:00:00", 1)),
        )
        snapshots = []
        for driver in ("psycopg2", "proprio"):
            # O mixin já verificou o diretório, porta e identidade do cluster isolado.
            self.execute(self.reference, "DROP SCHEMA public CASCADE; CREATE SCHEMA public")
            self.execute(self.reference, schema)
            self.reference.commit()
            with patch.dict(os.environ, {"SCUTIFY_DB_DRIVER": driver}):
                rows = []
                for table, key, insertion, update in fixtures:
                    table.inserir(insertion)
                    condition = f"{key} = %s"
                    before = table.selecionar(condition, (1,))
                    self.assertEqual(len(before), 1)
                    table.atualizar(update)
                    after = table.selecionar(condition, (1,))
                    self.assertEqual(len(after), 1)
                    self.assertNotEqual(before, after)
                    rows.extend(after)
                for table, key, _, _ in reversed(fixtures):
                    table.deletar(f"{key} = %s", (1,))
                    self.assertEqual(table.selecionar(), [])
                snapshots.append(rows)
        self.assertEqual(*snapshots)

    def test_sqlstate_e_sincronizacao_simple_e_extended(self):
        self.compare("CREATE TEMP TABLE itens_driver (id integer PRIMARY KEY)")
        self.compare("INSERT INTO itens_driver VALUES (1)")
        self.driver.commit()
        self.reference.commit()
        for sql, params, state in (
            ("SELEC 1", None, "42601"),
            ("INSERT INTO itens_driver VALUES (%s)", (1,), "23505"),
        ):
            with self.assertRaises(psycopg2.Error) as expected:
                self.execute(self.reference, sql, params)
            with self.assertRaises(ServerError) as actual:
                self.execute(self.driver, sql, params)
            self.assertEqual(actual.exception.pgcode, state)
            self.assertEqual(actual.exception.pgcode, expected.exception.pgcode)
            self.assertEqual(actual.exception.diag.message_primary, expected.exception.diag.message_primary)
            self.assertEqual(self.driver.get_transaction_status(), 3)
            self.reference.rollback()
            self.driver.rollback()
            self.compare("SELECT 42")
            self.reference.rollback()
            self.driver.rollback()

    def test_senha_invalida(self):
        with self.assertRaises(ServerError) as caught:
            connect(**dict(self.options, password="senha-incorreta"), sslmode="disable")
        self.assertEqual(caught.exception.pgcode, "28P01")

    def test_desconexao_inesperada(self):
        pid, = self.execute(self.driver, "SELECT pg_backend_pid()")[1][0]
        self.assertEqual(self.execute(self.reference, "SELECT pg_terminate_backend(%s, 5000)", (pid,))[1],
                         [(True,)])
        with self.assertRaises((OperationalError, ServerError)):
            self.execute(self.driver, "SELECT 42")
        self.assertTrue(self.driver.closed)

    def test_tls_validacao_de_certificado_e_nome(self):
        openssl = shutil.which("openssl")
        if openssl is None:
            self.skipTest("Requer openssl para gerar certificado descartável")
        key, cert = self.raiz / "teste.key", self.raiz / "teste.crt"
        subprocess.run([
            openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
            "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost",
            "-keyout", str(key), "-out", str(cert),
        ], check=True, capture_output=True, timeout=20)
        self.reference.autocommit = True
        try:
            for name, value in (("ssl_cert_file", str(cert)), ("ssl_key_file", str(key)), ("ssl", "on")):
                with self.reference.cursor() as cursor:
                    cursor.execute(f"ALTER SYSTEM SET {name} = %s", (value,))
            self.rodar("pg_ctl", "-D", str(self.dados), "reload")
            # Reload é assíncrono. Espera limitada até o servidor carregar o certificado.
            end = monotonic() + 5
            while self.execute(self.reference, "SHOW ssl")[1] != [("on",)]:
                if monotonic() >= end:
                    self.fail("TLS não foi ativado no cluster descartável")
                sleep(0.05)
            with self.assertRaises(OperationalError):
                connect(**self.options)
            with self.assertRaises(OperationalError):
                connect(**self.options, sslrootcert=str(cert))
            with closing(connect(**dict(self.options, host="localhost"), sslrootcert=str(cert))) as conn:
                self.assertEqual(self.execute(conn, "SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()")[1],
                                 [(True,)])
            with closing(connect(**self.options, sslmode="verify-ca", sslrootcert=str(cert))) as conn:
                self.assertEqual(self.execute(conn, "SELECT 1")[1], [(1,)])
        finally:
            self.execute(self.reference, "ALTER SYSTEM RESET ssl")
            self.rodar("pg_ctl", "-D", str(self.dados), "reload")
