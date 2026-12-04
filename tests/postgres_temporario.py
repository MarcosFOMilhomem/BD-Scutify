"""Cluster PostgreSQL descartável compartilhado pelas suítes de integração."""
from contextlib import ExitStack, contextmanager
import os
import secrets
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import unittest
from unittest.mock import patch

@contextmanager
def bloquear_banco():
    with ExitStack() as stack:
        for target in ("psycopg2.connect", "src.Banco.driver.connect"):
            stack.enter_context(patch(target, side_effect=AssertionError("Banco original proibido")))
        yield


class PostgresTemporario:
    @classmethod
    def setUpClass(cls):
        from src.Banco.conexao import conectar

        encontrado = shutil.which("initdb")
        cls.bin = Path(os.getenv("SCUTIFY_POSTGRES_BIN") or
                       (Path(encontrado).parent if encontrado else "C:/Program Files/PostgreSQL/18/bin"))
        if not (cls.bin / "initdb.exe").exists() and not (cls.bin / "initdb").exists():
            raise unittest.SkipTest("Binários PostgreSQL não encontrados")
        cls.temporario = tempfile.TemporaryDirectory(prefix="scutify_terminal_")
        cls.raiz = Path(cls.temporario.name).resolve()
        assert cls.raiz.parent == Path(tempfile.gettempdir()).resolve()
        cls.dados = cls.raiz / "dados"
        cls.iniciado = False
        cls.addClassCleanup(cls.limpar)
        with socket.socket() as porta:
            porta.bind(("127.0.0.1", 0))
            cls.porta = porta.getsockname()[1]
        cls.senha = "Scutify-" + secrets.token_urlsafe(24) + "á"
        arquivo_senha = cls.raiz / "senha"
        arquivo_senha.write_text(cls.senha + "\n", encoding="utf-8")
        try:
            cls.rodar("initdb", "-D", str(cls.dados), "-U", "scutify_test",
                      "--auth-host=scram-sha-256", "--auth-local=scram-sha-256",
                      "--pwfile", str(arquivo_senha), "--no-locale", "--encoding=UTF8")
        finally:
            arquivo_senha.unlink()
        cls.rodar("pg_ctl", "-D", str(cls.dados), "-l", str(cls.raiz / "postgres.log"),
                  "-o", f"-h 127.0.0.1 -p {cls.porta} -F", "-w", "start")
        cls.iniciado = True
        cls.ambiente = patch.dict(os.environ, {
            "DB_HOST": "127.0.0.1", "DB_PORT": str(cls.porta), "DB_NAME": "postgres",
            "DB_USER": "scutify_test", "DB_PASSWORD": cls.senha, "DB_SSLMODE": "disable",
            "SCUTIFY_DB_DRIVER": os.getenv("SCUTIFY_TEST_DRIVER", os.getenv("SCUTIFY_DB_DRIVER", "psycopg2")),
        })
        cls.ambiente.start()
        # Confirma a identidade do servidor descartável antes de criar objetos.
        conexao = conectar()
        try:
            with conexao.cursor() as cursor:
                cursor.execute("SELECT current_database(), current_user, "
                               "current_setting('data_directory'), inet_server_port()")
                banco, usuario, diretorio, porta = cursor.fetchone()
                assert banco == "postgres" and usuario == "scutify_test"
                assert Path(diretorio).resolve() == cls.dados.resolve()
                assert porta == cls.porta
        finally:
            conexao.close()

    @classmethod
    def rodar(cls, programa, *args, env=None):
        # initdb inicia processos filhos que podem herdar pipes no Windows.
        # Um arquivo evita aguardar EOF de um pipe herdado ao atingir o timeout.
        log = cls.raiz / f"{programa}.log"
        with log.open("w", encoding="utf-8") as saida:
            resultado = subprocess.run([str(cls.bin / programa), *args], stdout=saida,
                                       stderr=subprocess.STDOUT, timeout=45, env=env,
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if resultado.returncode:
            raise RuntimeError(log.read_text(encoding="utf-8", errors="replace"))

    @classmethod
    def limpar(cls):
        if hasattr(cls, "ambiente"):
            cls.ambiente.stop()
        if cls.iniciado:
            cls.rodar("pg_ctl", "-D", str(cls.dados), "-m", "immediate", "-w", "stop")
        # O caminho de exclusão foi validado dentro da pasta temporária do SO.
        cls.temporario.cleanup()
