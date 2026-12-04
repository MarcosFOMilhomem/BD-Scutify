"""Validação local do protocolo sem acessar um servidor configurado no .env."""
import unittest
from unittest.mock import patch

from src.Banco.driver.authentication import Scram, saslprep
from src.Banco.driver.exceptions import OperationalError, ProgrammingError, ProtocolError
from src.Banco.driver.protocol import Wire, packet
from src.Banco.driver.types import extended_query


class SocketFragmentado:
    def __init__(self, data):
        self.data = data

    def settimeout(self, timeout):
        pass

    def recv_into(self, buffer):
        if not self.data:
            return 0
        buffer[0], self.data = self.data[0], self.data[1:]
        return 1


class ProtocolTest(unittest.TestCase):
    def test_fragmentacao_e_tamanho(self):
        wire = Wire(SocketFragmentado(packet(b"C", b"SELECT 1\0")), 1)
        kind, body = wire.message()
        self.assertEqual((kind, body.string()), (b"C", "SELECT 1"))
        body.finish()
        with self.assertRaises(ProtocolError):
            Wire(SocketFragmentado(b"Z\0\0\0\x03"), 1).message()
        with self.assertRaises(OperationalError):
            Wire(SocketFragmentado(b"Z\0\0\0\x05"), 1).message()

    def test_deadline_total(self):
        with patch("src.Banco.driver.protocol.time.monotonic", side_effect=[0, 0.1, 2]):
            wire = Wire(SocketFragmentado(packet(b"Z", b"I")), 1)
            with self.assertRaisesRegex(OperationalError, "Tempo limite"):
                wire.message()

    def test_parametro_permanece_no_bind(self):
        value = "á'; DROP TABLE itens; --"
        data = extended_query("SELECT %s::text, '100%%'", (value,))
        parse_length = int.from_bytes(data[1:5], "big")
        self.assertIn(b"SELECT $1::text, '100%'", data[:parse_length + 1])
        self.assertNotIn(value.encode(), data[:parse_length + 1])
        self.assertIn(value.encode(), data[parse_length + 1:])
        with self.assertRaises(ProgrammingError):
            extended_query("SELECT %s", ())

    def test_scram_vetor_conhecido_e_assinatura_incorreta(self):
        nonce = "rOprNGfwEbeRWgbNEkqO"
        with patch("src.Banco.driver.authentication.secrets.token_urlsafe", return_value=nonce):
            scram = Scram(["SCRAM-SHA-256"], "pencil")
        self.assertTrue(scram.initial().endswith(b"n,,n=,r=" + nonce.encode()))
        scram.first = b"n=user,r=" + nonce.encode()
        challenge = (
            b"r=rOprNGfwEbeRWgbNEkqO%hvYDpWUa2RaTCAfuxFIlj)hNlF$k0,"
            b"s=W22ZaJ0SNY7soEsUEjb6gQ==,i=4096"
        )
        self.assertTrue(scram.respond(challenge).endswith(
            b",p=dHzbZapWIk4jUhN+Ute9ytag9zjfMHgsqmmiz7AndVQ="
        ))
        scram.verify(b"v=6rriTRBi23WpRR/wtup+mMhUZUn/dB5nLTJRsjl95G4=")
        with self.assertRaises(OperationalError):
            scram.verify(b"v=invalid")

    def test_saslprep(self):
        self.assertEqual(saslprep("I\u00adX"), "IX")
        self.assertEqual(saslprep("\u00aa"), "a")
        self.assertEqual(saslprep("\x07"), "\x07")
