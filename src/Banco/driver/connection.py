"""Conexão TCP, startup e execução síncrona PostgreSQL 3.0."""
from collections import deque
import getpass
import math
import socket
import ssl
from struct import pack
from threading import RLock

from .authentication import Scram
from .cursor import Cursor, column
from .exceptions import (
    NotSupportedError, OperationalError, ProgrammingError, ProtocolError,
    ServerError, format_diagnostic,
)
from .protocol import Wire, cstring, packet

TRANSACTION_STATUS_INERROR = 3
STATES = {b"I": 0, b"T": 2, b"E": TRANSACTION_STATUS_INERROR}


class Connection:
    def __init__(self, *, host=None, port=None, database=None, user=None,
                 password=None, sslmode="verify-full", sslrootcert=None, timeout=30):
        if sslmode not in ("disable", "require", "verify-ca", "verify-full"):
            raise NotSupportedError(f"Modo TLS não suportado: {sslmode}")
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("O timeout PostgreSQL deve ser positivo e finito")
        host = host or "localhost"
        user = user or getpass.getuser()
        self._lock = RLock()
        self._autocommit = False
        self._transaction = 4
        self.closed = 1
        self.notices = deque(maxlen=50)
        self.parameters = {}
        startup = b"".join(
            cstring(key) + cstring(value) for key, value in (
                ("user", user), ("database", database or user),
                ("client_encoding", "UTF8"), ("DateStyle", "ISO"),
                ("IntervalStyle", "postgres"),
            )
        )
        try:
            sock = socket.create_connection((host, int(port or 5432)), timeout=timeout)
            self._wire = Wire(sock, timeout)
            self.closed = 0
            if sslmode != "disable":
                self._enable_tls(host, sslmode, sslrootcert)
            self._wire.send(packet(b"", pack("!I", 196608) + startup + b"\0"))
            self._startup(password)
        except (OSError, UnicodeError) as error:
            self._disconnect()
            raise OperationalError(f"Falha na comunicação PostgreSQL: {error}") from error
        except BaseException:
            self._disconnect()
            raise

    def _enable_tls(self, host, mode, rootcert):
        context = ssl.create_default_context(cafile=rootcert)
        context.check_hostname = mode == "verify-full"
        if mode == "require" and rootcert is None:
            context.verify_mode = ssl.CERT_NONE
        self._wire.send(packet(b"", pack("!I", 80877103)))
        if self._wire.read(1) != b"S":
            raise OperationalError("O servidor recusou a negociação TLS")
        self._wire.socket.settimeout(self._wire.remaining())
        self._wire.socket = context.wrap_socket(self._wire.socket, server_hostname=host)

    def _startup(self, password):
        phase = "initial"
        while True:
            kind, body = self._wire.message()
            if kind == b"R":
                code, = body.unpack("I")
                if code == 10 and phase == "initial":
                    mechanisms = []
                    while (mechanism := body.string()):
                        mechanisms.append(mechanism)
                    body.finish()
                    scram = Scram(mechanisms, password)
                    password = None
                    self._wire.send(packet(b"p", scram.initial()))
                    phase = "challenge"
                elif code == 11 and phase == "challenge":
                    self._wire.send(packet(b"p", scram.respond(body.rest())))
                    phase = "signature"
                elif code == 12 and phase == "signature":
                    scram.verify(body.rest())
                    phase = "verified"
                elif code == 0 and phase in ("initial", "verified"):
                    body.finish()
                    phase = "authenticated"
                else:
                    raise NotSupportedError(f"Solicitação de autenticação inesperada ou não suportada: {code}")
            elif kind == b"E":
                raise ServerError(body.fields())
            elif kind == b"K" and phase == "authenticated":
                body.unpack("II")
                body.finish()
            elif kind == b"Z" and phase == "authenticated":
                self._ready(body)
                return
            elif not self._auxiliary(kind, body):
                raise ProtocolError(f"Mensagem de startup inesperada: {kind!r}")

    def _ready(self, body):
        state = body.take(1)
        body.finish()
        if state not in STATES:
            raise ProtocolError("Estado transacional PostgreSQL inválido")
        self._transaction = STATES[state]

    def _auxiliary(self, kind, body):
        if kind == b"S":
            name, value = body.string(), body.string()
            body.finish()
            if name == "client_encoding" and value != "UTF8":
                raise NotSupportedError("O driver requer client_encoding UTF8")
            self.parameters[name] = value
        elif kind == b"N":
            self.notices.append(format_diagnostic(body.fields()))
        elif kind == b"A":
            body.unpack("I")
            body.string()
            body.string()
            body.finish()
        else:
            return False
        return True

    def _check(self):
        if self.closed:
            raise OperationalError("Conexão PostgreSQL fechada")

    def _disconnect(self):
        if not self.closed:
            self.closed = 1
            self._transaction = 4
            self._wire.socket.close()

    def close(self):
        with self._lock:
            if self.closed:
                return
            try:
                self._wire.reset_deadline()
                self._wire.send(packet(b"X"))
            except (OSError, OperationalError):
                pass
            finally:
                self._disconnect()

    @property
    def autocommit(self):
        return self._autocommit

    @autocommit.setter
    def autocommit(self, value):
        with self._lock:
            self._check()
            if self._transaction != 0:
                raise ProgrammingError("Não é possível alterar autocommit durante uma transação")
            self._autocommit = bool(value)

    def get_transaction_status(self):
        return self._transaction

    def cursor(self):
        self._check()
        return Cursor(self)

    def commit(self):
        self._finish_transaction(b"COMMIT")

    def rollback(self):
        self._finish_transaction(b"ROLLBACK")

    def _finish_transaction(self, command):
        with self._lock:
            self._check()
            if not self._autocommit and self._transaction != 0:
                self._exchange(packet(b"Q", command + b"\0"))

    def _execute(self, request):
        with self._lock:
            self._check()
            if not self._autocommit and self._transaction == 0:
                self._exchange(packet(b"Q", b"BEGIN\0"))
            return self._exchange(request)

    def _exchange(self, request):
        try:
            self._wire.reset_deadline()
            self._wire.send(request)
            return self._receive_result()
        except (OSError, UnicodeError) as error:
            self._disconnect()
            raise OperationalError(f"Falha na comunicação PostgreSQL: {error}") from error
        except BaseException as error:
            if not isinstance(error, ServerError):
                self._disconnect()
            raise

    def _receive_result(self):
        description = status = error = None
        rows = []
        count = -1
        complete = False
        while True:
            try:
                kind, body = self._wire.message()
            except (OSError, OperationalError):
                if error is not None:
                    self._disconnect()
                    raise error
                raise
            if kind == b"Z":
                self._ready(body)
                if error is not None:
                    raise error
                if not complete:
                    raise ProtocolError("Resultado PostgreSQL sem mensagem de conclusão")
                return description, rows, status, count
            if kind == b"E":
                fields = body.fields()
                error = ServerError(fields)
                if fields.get("V", fields.get("S")) in ("FATAL", "PANIC"):
                    self._disconnect()
                    raise error
            elif kind == b"T":
                description = self._description(body)
                rows = []
                complete = False
            elif kind == b"D":
                width, = body.unpack("H")
                if complete or description is None or width != len(description):
                    raise ProtocolError("DataRow incompatível com RowDescription")
                row = []
                for _ in range(width):
                    size, = body.unpack("i")
                    row.append(None if size == -1 else body.take(size))
                body.finish()
                rows.append(tuple(row))
            elif kind in (b"C", b"I"):
                if complete:
                    description, rows = None, []
                status = body.string() if kind == b"C" else ""
                body.finish()
                parts = status.split()
                count = int(parts[-1]) if parts and parts[-1].isascii() and parts[-1].isdigit() else -1
                complete = True
            elif kind in (b"1", b"2", b"n"):
                body.finish()
            elif kind in (b"G", b"H", b"W"):
                raise NotSupportedError("COPY via streaming não é suportado. A conexão foi encerrada.")
            elif not self._auxiliary(kind, body):
                raise ProtocolError(f"Mensagem de consulta inesperada: {kind!r}")

    @staticmethod
    def _description(body):
        width, = body.unpack("H")
        columns = []
        for _ in range(width):
            name = body.string()
            table_oid, table_column, oid, size, modifier, fmt = body.unpack("IhIhiH")
            if fmt != 0:
                raise ProtocolError("Formato de coluna diferente de texto")
            columns.append(column(name, oid, size, modifier, table_oid, table_column))
        body.finish()
        return tuple(columns)
