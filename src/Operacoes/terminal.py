"""Sessão SQL livre; a conexão e a validação pertencem ao PostgreSQL."""
from dataclasses import dataclass, field

from psycopg2.extensions import TRANSACTION_STATUS_INERROR

from src.Banco.conexao import conectar


@dataclass
class ResultadoTerminal:
    colunas: list = field(default_factory=list)
    linhas: list = field(default_factory=list)
    mensagem: str = ""
    avisos: list = field(default_factory=list)
    erro: str = ""
    transacao_revertida: bool = False


class Terminal:
    def __init__(self):
        self.conexao = None

    def executar(self, sql):
        """Envia o texto integral em uma chamada, sem separar ou reescrever SQL.

        Autocommit deixa o servidor controlar transações implícitas e comandos
        BEGIN/COMMIT/ROLLBACK explícitos, inclusive entre execuções. O psycopg2
        disponibiliza somente o resultado da última instrução de cada envio.
        """
        resultado = ResultadoTerminal()
        cursor = None
        try:
            if self.conexao is None or self.conexao.closed:
                self.conexao = conectar()
                self.conexao.autocommit = True
            self.conexao.notices.clear()
            cursor = self.conexao.cursor()
            cursor.execute(sql)
            if cursor.description is not None:
                resultado.colunas = [coluna[0] for coluna in cursor.description]
                resultado.linhas = cursor.fetchall()
            resultado.mensagem = cursor.statusmessage or ""
        except Exception as erro:
            # Preserva o texto original, incluindo DETAIL, HINT e a posição.
            resultado.erro = getattr(erro, "pgerror", None) or str(erro)
            if self.conexao is not None and not self.conexao.closed:
                try:
                    if self.conexao.get_transaction_status() == TRANSACTION_STATUS_INERROR:
                        # BEGIN enviado pelo usuário em autocommit não altera
                        # o estado interno usado por connection.rollback().
                        with self.conexao.cursor() as recuperacao:
                            recuperacao.execute("ROLLBACK")
                        resultado.transacao_revertida = True
                except Exception:
                    # A sessão pode ter sido encerrada pelo próprio servidor.
                    self.fechar()
        finally:
            if self.conexao is not None:
                resultado.avisos = list(self.conexao.notices)
            if cursor is not None:
                cursor.close()
        return resultado

    def fechar(self):
        """Fechar a sessão descarta qualquer transação ainda não confirmada."""
        if self.conexao is not None:
            self.conexao.close()
            self.conexao = None
