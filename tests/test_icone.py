"""Valida o ícone global com janelas Qt e handles Win32 reais."""
import os
from pathlib import Path
import subprocess
import sys
import unittest

from postgres_temporario import bloquear_banco

ROOT = Path(__file__).resolve().parents[1]


class IconeTest(unittest.TestCase):
    def test_icone_nas_doze_janelas_e_132_transicoes(self):
        env = dict(os.environ, QT_QPA_PLATFORM='windows' if sys.platform == 'win32' else 'offscreen',
                   QT_QPA_FONTDIR=str(Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'))
        resultado = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), '--validar'],
                                   cwd=ROOT.parent, env=env, capture_output=True, text=True, timeout=90)
        self.assertEqual(resultado.returncode, 0, resultado.stdout + resultado.stderr)
        self.assertEqual(resultado.stderr, '')
        self.assertIn('ICONE_OK: 1 janela, 12 paginas, 132 transicoes', resultado.stdout)


def validar():
    sys.path.insert(0, str(ROOT))
    from unittest.mock import patch
    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QImage
    from main import criar_aplicacao
    from src.Interface.gerenciador_janelas import GerenciadorJanelas
    from src.Operacoes.tabela import Tabela
    from src.Operacoes.terminal import ResultadoTerminal
    metadados = patch("src.Operacoes.blocos.MetadadosBlocos.atualizar", return_value=ResultadoTerminal())
    metadados.start()
    app = criar_aplicacao([])
    fonte = QImage(str(ROOT / 'src/Interface/Logo Scutify_ Música do Seu Jeito.png'))
    recurso = QImage(':/imagens/Logo Scutify_ Música do Seu Jeito.png')
    assert not fonte.isNull() and fonte == recurso
    assert not app.windowIcon().isNull()
    if sys.platform == 'win32':
        import ctypes
        from ctypes import wintypes
        shell = ctypes.WinDLL('shell32')
        obter_id = shell.GetCurrentProcessExplicitAppUserModelID
        obter_id.argtypes = [ctypes.POINTER(ctypes.c_wchar_p)]
        obter_id.restype = ctypes.c_long
        app_id = ctypes.c_wchar_p()
        assert obter_id(ctypes.byref(app_id)) == 0
        assert app_id.value == 'Scutify.Desktop'
        liberar = ctypes.WinDLL('ole32').CoTaskMemFree
        liberar.argtypes = [ctypes.c_void_p]
        liberar.restype = None
        liberar(ctypes.cast(app_id, ctypes.c_void_p))
        mensagem = ctypes.WinDLL('user32').SendMessageW
        mensagem.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        mensagem.restype = wintypes.LPARAM
        user32 = ctypes.WinDLL('user32')
        estilo = user32.GetWindowLongW
        estilo.argtypes = [wintypes.HWND, ctypes.c_int]
        estilo.restype = wintypes.LONG
        tamanho_titulo = user32.GetWindowTextLengthW
        tamanho_titulo.argtypes = [wintypes.HWND]
        tamanho_titulo.restype = ctypes.c_int

    with patch.object(Tabela, 'executar', return_value=[]), bloquear_banco():
        g = GerenciadorJanelas()
        g.abrir('inicio')
        contagem = 0
        principal = g.principal
        handle = principal.windowHandle()

        def verificar():
            nonlocal contagem
            try:
                for origem in g.TELAS:
                    g.abrir(origem)
                    for destino in g.TELAS:
                        if destino == origem: continue
                        g.abrir(origem)
                        g.acoes[origem][destino].trigger()
                        app.processEvents()
                        for janela in g.janelas.values():
                            assert janela.windowIcon().cacheKey() == app.windowIcon().cacheKey()
                        assert g.principal is principal and principal.windowHandle() is handle
                        assert handle.icon().cacheKey() == app.windowIcon().cacheKey()
                        assert all(w.windowHandle() is None for w in g.janelas.values())
                        if sys.platform == 'win32':
                            hwnd = int(principal.winId())
                            assert estilo(hwnd, -16) & 0x00C00000 == 0x00C00000, 'Cabeçalho nativo ausente'
                            assert tamanho_titulo(hwnd) > 0, 'Título nativo vazio'
                            assert mensagem(hwnd, 0x007F, 0, 0), 'Ícone pequeno ausente'
                            assert mensagem(hwnd, 0x007F, 1, 0), 'Ícone grande ausente'
                        contagem += 1
                        assert g.atual.menuBar().isVisible()
                        assert sum(w.isVisible() for w in g.janelas.values()) == 1
                assert contagem == 132
                print('ICONE_OK: 1 janela, 12 paginas, 132 transicoes')
            except BaseException:
                sys.excepthook(*sys.exc_info())
            finally:
                g.encerrar()
        QTimer.singleShot(0, verificar)
        app.exec()
    metadados.stop()
    return app, g


if __name__ == '__main__':
    if '--validar' in sys.argv:
        referencias = validar()
    else:
        unittest.main()
