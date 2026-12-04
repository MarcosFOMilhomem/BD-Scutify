"""Adaptação dos parâmetros e conversão de resultados em formato texto."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal
import json
import re
from struct import pack

from .exceptions import DataError, ProgrammingError
from .protocol import cstring, packet


def parameter(value):
    if value is None:
        return 0, None
    if isinstance(value, bool):
        return 16, b"true" if value else b"false"
    if isinstance(value, int):
        if -(2**31) <= value < 2**31:
            oid = 23
        elif -(2**63) <= value < 2**63:
            oid = 20
        else:
            oid = 1700
        return oid, str(value).encode()
    if isinstance(value, (bytes, bytearray, memoryview)):
        return 17, b"\\x" + bytes(value).hex().encode()
    if isinstance(value, str):
        return 0, cstring(value)[:-1]
    if isinstance(value, datetime):
        return 1184 if value.utcoffset() is not None else 1114, value.isoformat().encode()
    if isinstance(value, time):
        return 1266 if value.utcoffset() is not None else 1083, value.isoformat().encode()
    if isinstance(value, date):
        return 1082, value.isoformat().encode()
    if isinstance(value, timedelta):
        return 1186, f"{value.days} days {value.seconds}.{value.microseconds:06} seconds".encode()
    if isinstance(value, (float, Decimal)):
        return (701 if isinstance(value, float) else 1700), str(value).encode()
    raise ProgrammingError(f"Tipo de parâmetro não suportado: {type(value).__name__}")


def extended_query(query, params):
    if not isinstance(params, (tuple, list)) or len(params) > 65535:
        raise ProgrammingError("Os parâmetros devem ser uma sequência posicional de até 65535 valores")
    index = 0

    def substitute(match):
        nonlocal index
        token = match.group()
        if token == "%%":
            return "%"
        if token != "%s":
            raise ProgrammingError("Use %s para parâmetros e %% para percentuais literais")
        index += 1
        return f"${index}"

    sql = re.sub(r"%%|%s|%", substitute, query)
    if index != len(params):
        raise ProgrammingError("Quantidade de parâmetros incompatível com a consulta")
    count = pack("!H", index)
    oids = bytearray()
    values = bytearray()
    for value in params:
        oid, encoded = parameter(value)
        oids.extend(pack("!I", oid))
        if encoded is None:
            values.extend(pack("!i", -1))
        else:
            values.extend(pack("!i", len(encoded)))
            values.extend(encoded)
    return b"".join((
        packet(b"P", b"\0" + cstring(sql) + count + oids),
        packet(b"B", b"\0\0\0\0" + count + values + b"\0\0"),
        packet(b"D", b"P\0"), packet(b"E", b"\0\0\0\0\0"), packet(b"S"),
    ))


def boolean(value):
    return {"t": True, "f": False}[value]


def bytea(value):
    if value.startswith("\\x"):
        return memoryview(bytes.fromhex(value[2:])).cast("c")
    parts = re.split(r"(\\\\|\\[0-7]{3})", value)
    output = bytearray()
    for index, part in enumerate(parts):
        if index % 2:
            output.append(92 if part == "\\\\" else int(part[1:], 8))
        else:
            output.extend(part.encode("ascii"))
    return memoryview(bytes(output)).cast("c")


def temporal(value, cls):
    if cls is not time:
        if value == "infinity":
            return cls.max
        if value == "-infinity":
            return cls.min
    return cls.fromisoformat(value)


def interval(value):
    # Formato postgres: anos e meses convertidos como no psycopg2.
    match = re.fullmatch(
        r"(?:(-?\d+) years? )?(?:(-?\d+) mons? )?(?:(-?\d+) days? ?)?"
        r"(?:([+-]?)(\d+):(\d\d):(\d\d)(?:\.(\d{1,6}))?)?", value
    )
    if not match:
        raise ValueError("IntervalStyle precisa ser postgres")
    years, months, days, sign, hours, minutes, seconds, fraction = match.groups()
    clock = timedelta(hours=int(hours or 0), minutes=int(minutes or 0),
                      seconds=int(seconds or 0), microseconds=int((fraction or "").ljust(6, "0")))
    return timedelta(days=int(years or 0) * 365 + int(months or 0) * 30 + int(days or 0)) + (
        -clock if sign == "-" else clock
    )


CONVERTERS = {
    16: boolean, 17: bytea, 20: int, 21: int, 23: int, 26: int, 28: int, 29: int,
    114: json.loads, 700: float, 701: float, 1082: lambda v: temporal(v, date),
    1083: lambda v: temporal(v, time), 1114: lambda v: temporal(v, datetime),
    1184: lambda v: temporal(v, datetime), 1186: interval,
    1266: lambda v: temporal(v, time), 1700: Decimal, 3802: json.loads,
}


def decode(oid, data):
    value = data.decode("utf-8")
    converter = CONVERTERS.get(oid)
    if converter is None:
        return value
    try:
        return converter(value)
    except (ValueError, ArithmeticError, KeyError) as error:
        raise DataError(f"Valor PostgreSQL do tipo OID {oid} não pôde ser convertido") from error
