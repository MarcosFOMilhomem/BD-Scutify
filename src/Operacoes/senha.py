"""Proteção de senhas com scrypt (biblioteca padrão), sem guardar o texto digitado."""
import hashlib
import hmac
import os
import re

_PARAMETROS = {"n": 2 ** 14, "r": 8, "p": 1, "dklen": 32}
_FORMATO = re.compile(r"scrypt\$([0-9a-f]{32})\$([0-9a-f]{64})")


def _derivar(senha, sal):
    return hashlib.scrypt(senha.encode("utf-8"), salt=sal, **_PARAMETROS).hex()


def proteger_senha(senha):
    """Devolve 'scrypt$sal$hash'; um valor já protegido é mantido.

    Manter o valor permite atualizar um usuário sem trocar a senha.
    """
    if _FORMATO.fullmatch(senha):
        return senha
    sal = os.urandom(16)
    return f"scrypt${sal.hex()}${_derivar(senha, sal)}"


def conferir_senha(senha, protegida):
    partes = _FORMATO.fullmatch(protegida)
    if partes is None:
        return False
    sal, esperado = partes.groups()
    return hmac.compare_digest(_derivar(senha, bytes.fromhex(sal)), esperado)
