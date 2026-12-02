"""Aplica o tema a toda a aplicação a partir de tema.qss e dos tokens de visual.py."""
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, Qt, QTranslator
from PySide6.QtGui import QColor, QFontDatabase, QPalette

from src.Interface.visual import CORES

PASTA = Path(__file__).resolve().parent


def folha_de_estilo():
    texto = (PASTA / "tema.qss").read_text(encoding="utf-8")
    # Nomes maiores primeiro: @verde não pode consumir @verde_claro.
    for nome in sorted(CORES, key=len, reverse=True):
        texto = texto.replace(f"@{nome}", CORES[nome])
    return texto.replace("@imagens", (PASTA / "imagens").as_posix())


def aplicar_tema(app):
    for arquivo in sorted((PASTA / "fontes").glob("*.ttf")):
        if QFontDatabase.addApplicationFont(str(arquivo)) < 0:
            raise RuntimeError(f"Não foi possível carregar a fonte {arquivo.name}.")
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    app.setStyle("Fusion")
    paleta = QPalette()
    papeis = QPalette.ColorRole
    for papel, cor in {
        papeis.Window: "painel", papeis.Base: "elevado", papeis.AlternateBase: "realce",
        papeis.Button: "realce", papeis.ToolTipBase: "realce", papeis.Text: "texto",
        papeis.WindowText: "texto", papeis.ButtonText: "texto", papeis.ToolTipText: "texto",
        papeis.PlaceholderText: "inativo", papeis.Highlight: "verde_escuro",
        papeis.HighlightedText: "sobre_verde", papeis.Link: "verde",
    }.items():
        paleta.setColor(papel, QColor(CORES[cor]))
    for papel in (papeis.Text, papeis.WindowText, papeis.ButtonText):
        paleta.setColor(QPalette.ColorGroup.Disabled, papel, QColor(CORES["inativo"]))
    app.setPalette(paleta)
    app.setStyleSheet(folha_de_estilo())
    # Botões padrão dos diálogos (Sim/Não) em português.
    tradutor = QTranslator(app)
    if tradutor.load("qtbase_pt_BR", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(tradutor)
