"""Cluster PostgreSQL descartável compartilhado pelas suítes de integração."""
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from src.Banco.conexao import conectar


class PostgresTemporario:
    @classmethod
    def setUpClass(cls):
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
        cls.rodar("initdb", "-D", str(cls.dados), "-U", "scutify_test", "-A", "trust",
                  "--no-locale", "--encoding=UTF8")
        cls.rodar("pg_ctl", "-D", str(cls.dados), "-l", str(cls.raiz / "postgres.log"),
                  "-o", f"-h 127.0.0.1 -p {cls.porta} -F", "-w", "start")
        cls.iniciado = True
        cls.ambiente = patch.dict(os.environ, {
            "DB_HOST": "127.0.0.1", "DB_PORT": str(cls.porta), "DB_NAME": "postgres",
            "DB_USER": "scutify_test", "DB_PASSWORD": "",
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
    def rodar(cls, programa, *args):
        # initdb inicia processos filhos que podem herdar pipes no Windows.
        # Um arquivo evita aguardar EOF de um pipe herdado ao atingir o timeout.
        log = cls.raiz / f"{programa}.log"
        with log.open("w", encoding="utf-8") as saida:
            resultado = subprocess.run([str(cls.bin / programa), *args], stdout=saida,
                                       stderr=subprocess.STDOUT, timeout=45,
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
