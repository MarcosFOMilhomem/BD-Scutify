"""SCRAM-SHA-256 conforme a variante usada pelo PostgreSQL."""
import base64
import hashlib
import hmac
import secrets
import stringprep
import unicodedata
from struct import pack

from .exceptions import NotSupportedError, OperationalError, ProtocolError

MECHANISM = "SCRAM-SHA-256"


def saslprep(password):
    # O PostgreSQL usa a senha original quando SASLprep falha.
    mapped = "".join(
        " " if stringprep.in_table_c12(char) else char
        for char in password if not stringprep.in_table_b1(char)
    )
    normalized = unicodedata.ucd_3_2_0.normalize("NFKC", mapped)
    prohibited = (
        stringprep.in_table_a1, stringprep.in_table_c12, stringprep.in_table_c21,
        stringprep.in_table_c22, stringprep.in_table_c3, stringprep.in_table_c4,
        stringprep.in_table_c5, stringprep.in_table_c6, stringprep.in_table_c7,
        stringprep.in_table_c8, stringprep.in_table_c9,
    )
    if any(check(char) for char in normalized for check in prohibited):
        return password
    if any(map(stringprep.in_table_d1, normalized)) and (
        any(map(stringprep.in_table_d2, normalized))
        or not stringprep.in_table_d1(normalized[0])
        or not stringprep.in_table_d1(normalized[-1])
    ):
        return password
    return normalized


def attributes(message):
    result = {}
    for item in message.split(b","):
        key, separator, value = item.partition(b"=")
        if not separator or len(key) != 1 or key in result or key == b"m":
            raise ProtocolError("Atributo SCRAM inválido ou não suportado")
        result[key] = value
    return result


class Scram:
    def __init__(self, mechanisms, password):
        if MECHANISM not in mechanisms:
            raise NotSupportedError("O servidor não oferece SCRAM-SHA-256")
        if not password:
            raise OperationalError("Senha necessária para autenticação SCRAM")
        self.password = password
        self.nonce = secrets.token_urlsafe(24).encode("ascii")
        self.first = b"n=,r=" + self.nonce
        self.signature = None

    def initial(self):
        first = b"n,," + self.first
        return MECHANISM.encode("ascii") + b"\0" + pack("!i", len(first)) + first

    def respond(self, challenge):
        fields = attributes(challenge)
        try:
            nonce = fields[b"r"]
            salt = base64.b64decode(fields[b"s"], validate=True)
            rounds = fields[b"i"]
            if not rounds.isdigit() or len(rounds) > 7:
                raise ValueError
            iterations = int(rounds)
        except (KeyError, ValueError) as error:
            raise ProtocolError("Desafio SCRAM inválido") from error
        if (
            not nonce.startswith(self.nonce) or len(nonce) <= len(self.nonce)
            or any(byte < 33 or byte > 126 for byte in nonce)
            or not salt or not 1 <= iterations <= 1_000_000
        ):
            raise ProtocolError("Nonce, salt ou iterações SCRAM inválidos")
        salted = hashlib.pbkdf2_hmac(
            "sha256", saslprep(self.password).encode("utf-8"), salt, iterations
        )
        self.password = None
        final = b"c=biws,r=" + nonce
        transcript = b",".join((self.first, challenge, final))
        client_key = hmac.digest(salted, b"Client Key", "sha256")
        client_signature = hmac.digest(hashlib.sha256(client_key).digest(), transcript, "sha256")
        proof = bytes(a ^ b for a, b in zip(client_key, client_signature))
        server_key = hmac.digest(salted, b"Server Key", "sha256")
        self.signature = base64.b64encode(hmac.digest(server_key, transcript, "sha256"))
        return final + b",p=" + base64.b64encode(proof)

    def verify(self, message):
        fields = attributes(message)
        if b"e" in fields or not hmac.compare_digest(fields.get(b"v", b""), self.signature):
            raise OperationalError("Falha na verificação da assinatura SCRAM do servidor")
