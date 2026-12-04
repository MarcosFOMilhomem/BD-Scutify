"""Erros do driver e diagnósticos recebidos do PostgreSQL."""
from types import SimpleNamespace


class Error(Exception):
    pgcode = pgerror = None


class OperationalError(Error):
    pass


class ProtocolError(OperationalError):
    pass


class NotSupportedError(Error):
    pass


class ProgrammingError(Error):
    pass


class DataError(Error):
    pass


class ServerError(Error):
    def __init__(self, fields):
        self.pgcode = fields.get("C")
        self.sqlstate = self.pgcode
        self.pgerror = format_diagnostic(fields)
        self.diag = SimpleNamespace(
            sqlstate=self.pgcode, severity=fields.get("S"),
            message_primary=fields.get("M"), message_detail=fields.get("D"),
            message_hint=fields.get("H"), statement_position=fields.get("P"),
            schema_name=fields.get("s"), table_name=fields.get("t"),
            column_name=fields.get("c"), constraint_name=fields.get("n"),
        )
        super().__init__(self.pgerror.rstrip())


def format_diagnostic(fields):
    message = f"{fields.get('S', 'ERROR')}:  {fields.get('M', '')}"
    if "P" in fields:
        message += f" (posição {fields['P']})"
    for key, label in (("D", "DETAIL"), ("H", "HINT"), ("W", "CONTEXT")):
        if key in fields:
            message += f"\n{label}:  {fields[key]}"
    return message + "\n"
