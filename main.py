
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication
from src.Interface.gerenciador_janelas import GerenciadorJanelas
from src.Interface.tema import aplicar_tema


def criar_aplicacao(argumentos):
    if sys.platform == "win32":
        import ctypes

        definir_id = ctypes.WinDLL("shell32").SetCurrentProcessExplicitAppUserModelID
        definir_id.argtypes = [ctypes.c_wchar_p]
        definir_id.restype = ctypes.c_long
        resultado = definir_id("Scutify.Desktop")
        if resultado != 0:
            raise OSError(f"Não foi possível definir o AppUserModelID: {resultado:#x}")

    app = QApplication(argumentos)
    app.setApplicationName("Scutify")
    icone = QIcon(":/imagens/Logo Scutify_ Música do Seu Jeito.png")
    if icone.isNull() or icone.pixmap(32, 32).isNull():
        raise RuntimeError("Não foi possível carregar o ícone do Scutify.")
    app.setWindowIcon(icone)
    aplicar_tema(app)
    return app


def main():
    app = criar_aplicacao(sys.argv)

    gerenciador = GerenciadorJanelas()
    gerenciador.abrir("inicio")

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
