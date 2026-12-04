"""Seleciona o driver PostgreSQL usado por todas as operações do Scutify."""
import os

from dotenv import load_dotenv

from .driver.connection import TRANSACTION_STATUS_INERROR

load_dotenv()


def conectar():
    driver = os.getenv("SCUTIFY_DB_DRIVER", "psycopg2")
    options = dict(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
    )
    if driver == "psycopg2":
        import psycopg2

        return psycopg2.connect(**options)
    if driver == "proprio":
        from .driver import connect

        return connect(
            **options,
            sslmode=os.getenv("DB_SSLMODE", "verify-full"),
            sslrootcert=os.getenv("DB_SSLROOTCERT") or None,
            timeout=float(os.getenv("DB_TIMEOUT", "30")),
        )
    raise ValueError(f"Driver PostgreSQL desconhecido: {driver}")
