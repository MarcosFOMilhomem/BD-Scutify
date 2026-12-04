"""Enquadramento e leitura das mensagens PostgreSQL 3.0."""
import struct
import time

from .exceptions import OperationalError, ProgrammingError, ProtocolError

MAX_MESSAGE = 64 * 1024 * 1024


def cstring(value):
    if "\0" in value:
        raise ProgrammingError("O protocolo PostgreSQL não aceita NUL em strings SQL")
    return value.encode("utf-8") + b"\0"


def packet(kind, payload=b""):
    if len(payload) > MAX_MESSAGE - 4:
        raise ProgrammingError("Mensagem PostgreSQL excede o limite do driver")
    return kind + struct.pack("!I", 4 + len(payload)) + payload


class Wire:
    def __init__(self, sock, timeout):
        self.socket = sock
        self.timeout = timeout
        self.reset_deadline()

    def reset_deadline(self):
        self.deadline = time.monotonic() + self.timeout

    def remaining(self):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise OperationalError("Tempo limite da operação PostgreSQL excedido")
        return remaining

    def read(self, size):
        data = bytearray(size)
        offset = 0
        while offset < size:
            self.socket.settimeout(self.remaining())
            count = self.socket.recv_into(memoryview(data)[offset:])
            if not count:
                raise OperationalError("Conexão encerrada pelo PostgreSQL")
            offset += count
        return bytes(data)

    def send(self, data):
        self.socket.settimeout(self.remaining())
        self.socket.sendall(data)

    def message(self):
        header = self.read(5)
        length, = struct.unpack("!I", header[1:])
        if not 4 <= length <= MAX_MESSAGE:
            raise ProtocolError("Tamanho de mensagem PostgreSQL inválido")
        return header[:1], Reader(self.read(length - 4))


class Reader:
    def __init__(self, data):
        self.data = data
        self.offset = 0

    def take(self, size):
        end = self.offset + size
        if size < 0 or end > len(self.data):
            raise ProtocolError("Mensagem PostgreSQL truncada")
        value = self.data[self.offset:end]
        self.offset = end
        return value

    def unpack(self, fmt):
        return struct.unpack("!" + fmt, self.take(struct.calcsize("!" + fmt)))

    def string(self):
        end = self.data.find(b"\0", self.offset)
        if end < 0:
            raise ProtocolError("String PostgreSQL sem terminador")
        return self.take(end - self.offset + 1)[:-1].decode("utf-8")

    def rest(self):
        return self.take(len(self.data) - self.offset)

    def finish(self):
        if self.offset != len(self.data):
            raise ProtocolError("Dados adicionais na mensagem PostgreSQL")

    def fields(self):
        fields = {}
        while (key := self.take(1)) != b"\0":
            fields[key.decode("ascii")] = self.string()
        self.finish()
        return fields
