"""Cursor com resultados locais e metadados compatíveis com o Scutify."""
from collections import namedtuple
from operator import index

from .exceptions import ProgrammingError
from .types import decode, extended_query
from .protocol import cstring, packet


class Column(namedtuple(
    "Column", "name type_code display_size internal_size precision scale null_ok"
)):
    def __new__(cls, name, oid, size, precision, scale, table_oid, table_column):
        instance = super().__new__(cls, name, oid, None, size, precision, scale, None)
        instance.table_oid = table_oid or None
        instance.table_column = table_column or None
        return instance


def column(name, oid, size, modifier, table_oid, table_column):
    precision = scale = None
    if oid == 1700 and modifier >= 4:
        precision = (modifier - 4) >> 16
        scale = (modifier - 4) & 0xffff
        size = precision
    if oid in (1042, 1043) and modifier >= 4:
        size = modifier - 4
    return Column(name, oid, size, precision, scale, table_oid, table_column)


class Cursor:
    arraysize = 1

    def __init__(self, connection):
        self.connection = connection
        self.closed = False
        self._reset()

    def _reset(self):
        self.description = None
        self.rowcount = -1
        self.statusmessage = None
        self._rows = []
        self._offset = 0

    def _check(self):
        if self.closed:
            raise ProgrammingError("Cursor fechado")
        self.connection._check()

    def execute(self, query, params=None):
        self._check()
        self._reset()
        if not isinstance(query, str):
            raise ProgrammingError("A consulta deve ser uma string")
        request = packet(b"Q", cstring(query)) if params is None else extended_query(query, params)
        result = self.connection._execute(request)
        self.description, rows, self.statusmessage, count = result
        if self.description is not None:
            try:
                self._rows = [
                    tuple(None if data is None else decode(col.type_code, data)
                          for col, data in zip(self.description, row))
                    for row in rows
                ]
            except Exception:
                self._reset()
                raise
        self.rowcount = count

    def fetchmany(self, size=None):
        self._check()
        if self.description is None:
            raise ProgrammingError("A consulta não retornou linhas")
        size = index(self.arraysize if size is None else size)
        end = len(self._rows) if size < 0 else self._offset + size
        rows = self._rows[self._offset:end]
        self._offset += len(rows)
        return rows

    def fetchone(self):
        rows = self.fetchmany(1)
        return rows[0] if rows else None

    def fetchall(self):
        return self.fetchmany(-1)

    def close(self):
        self.closed = True
        self._reset()

    def __enter__(self):
        self._check()
        return self

    def __exit__(self, *exc):
        self.close()
