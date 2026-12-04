"""Identidade visual: cores, telas, ícones e capas geradas. Fonte única dos tokens."""
from functools import lru_cache
from zlib import crc32

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPixmap
from PySide6.QtSvg import QSvgRenderer

CORES = {
    "fundo": "#000000",
    "painel": "#121212",
    "elevado": "#1f1f1f",
    "realce": "#2a2a2a",
    "borda": "#3a3a3a",
    "texto": "#ffffff",
    "texto2": "#b3b3b3",
    "inativo": "#8a8a8a",
    "verde": "#22e07f",
    "verde_claro": "#4bf09b",
    "verde_escuro": "#17b866",
    "sobre_verde": "#04150c",
    "perigo": "#ff8a8a",
    "perigo_fundo": "#4a1d20",
}

# nome: (título, substantivo no singular, no plural, ícone, cor da capa)
TELAS = {
    "inicio": ("Início", "", "", "inicio", "#0f7d55"),
    "musicas": ("Músicas", "música", "músicas", "musica", "#5a45d6"),
    "albuns": ("Álbuns", "álbum", "álbuns", "disco", "#c2481f"),
    "artistas": ("Artistas", "artista", "artistas", "microfone", "#b5306c"),
    "generos": ("Gêneros", "gênero", "gêneros", "etiqueta", "#a3710d"),
    "playlists": ("Playlists", "playlist", "playlists", "lista", "#1c74b8"),
    "musicas_playlist": ("Faixas das playlists", "faixa", "faixas", "lista_mais", "#0c857c"),
    "usuarios": ("Usuários", "usuário", "usuários", "pessoas", "#7d46bd"),
    "historico": ("Histórico", "reprodução", "reproduções", "relogio", "#4a6f94"),
    "blocos_visual": ("Blocos (visual)", "", "", "funil", "#0c857c"),
    "terminal": ("Terminal SQL", "", "", "terminal", "#3f4a5c"),
    "blocos": ("Blocos SQL", "", "", "blocos", "#3f4a5c"),
}

GRUPOS = (
    ("", ("inicio",)),
    ("Catálogo", ("musicas", "albuns", "artistas", "generos")),
    ("Ouvintes", ("playlists", "musicas_playlist", "usuarios", "historico")),
    ("SQL", ("blocos_visual", "terminal", "blocos")),
)

# Traços próprios em grade de 24, espessura 2.
TRACOS = {
    "inicio": '<path d="M4 10.5 12 4l8 6.5V20h-5.5v-6h-5v6H4z"/>',
    "musica": '<circle cx="7" cy="18" r="3"/><circle cx="17" cy="16" r="3"/><path d="M10 18V6l10-2v12"/>',
    "disco": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="2.5"/>'
             '<path d="M6.5 12A5.5 5.5 0 0 1 12 6.5"/>',
    "microfone": '<rect x="9" y="3" width="6" height="11" rx="3"/>'
                 '<path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3M9 21h6"/>',
    "etiqueta": '<path d="M4 4h8l8.5 8.5-8 8L4 12z"/><circle cx="8.5" cy="8.5" r="1"/>',
    "lista": '<path d="M4 6h16M4 11h16M4 16h7"/><path d="m15 14.5 5 3-5 3z"/>',
    "lista_mais": '<path d="M4 6h16M4 11h16M4 16h7M17.5 14v7M14 17.5h7"/>',
    "pessoas": '<circle cx="9" cy="8" r="4"/>'
               '<path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a4 4 0 0 1 0 7M18.5 14.5A6.5 6.5 0 0 1 21.5 20"/>',
    "relogio": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
    "terminal": '<rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="m7 9 3 3-3 3M13 15h4"/>',
    "blocos": '<rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/>'
              '<rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/>'
              '<rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/><path d="M17 4v6M14 7h6"/>',
    "funil": '<path d="M3.5 5h17L14 12.5V20l-4-2v-5.5z"/>',
    "fechar": '<path d="m6 6 12 12M18 6 6 18"/>',
    "ordem": '<path d="M7 5v14M3.5 15.5 7 19l3.5-3.5M14 6h7M14 11h5M14 16h3"/>',
    "grafico": '<path d="M5 20v-7M12 20V4M19 20v-11"/>',
    "mais": '<path d="M12 5v14M5 12h14"/>',
    "busca": '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m15.5 15.5 5 5"/>',
    "editar": '<path d="M4 20l1-4.5L16 4.5l3.5 3.5L8.5 19z"/>',
    "lixeira": '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
    "voltar": '<path d="M5 12a7.5 7.5 0 1 1 2.2 5.3M5 6v6h6"/>',
    "tocar": '<path d="M7 4.5v15l12-7.5z"/>',
    "copiar": '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V4H4v12h4"/>',
}
ESCALA = 3


def _tela(tamanho):
    pixmap = QPixmap(tamanho * ESCALA, tamanho * ESCALA)
    pixmap.setDevicePixelRatio(ESCALA)
    pixmap.fill(Qt.GlobalColor.transparent)
    return pixmap


def _desenhar_traco(pintor, nome, cor, area):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{cor}" '
           f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{TRACOS[nome]}</svg>')
    QSvgRenderer(QByteArray(svg.encode())).render(pintor, area)


def icone(nome, cor=CORES["texto2"], ativo=None, desativado="#9a9a9a"):
    resultado = QIcon()
    for modo, tinta in ((QIcon.Mode.Normal, cor), (QIcon.Mode.Active, ativo or cor),
                        (QIcon.Mode.Disabled, desativado)):
        pixmap = _tela(24)
        pintor = QPainter(pixmap)
        _desenhar_traco(pintor, nome, tinta, QRectF(0, 0, 24, 24))
        pintor.end()
        resultado.addPixmap(pixmap, modo)
    return resultado


def _fundo_capa(pintor, tamanho, cor, raio):
    degrade = QLinearGradient(0, 0, tamanho, tamanho)
    degrade.setColorAt(0, QColor(cor).lighter(135))
    degrade.setColorAt(1, QColor(cor).darker(135))
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    pintor.setPen(Qt.PenStyle.NoPen)
    pintor.setBrush(degrade)
    pintor.drawRoundedRect(QRectF(0, 0, tamanho, tamanho), raio, raio)


def capa_tela(nome, tamanho, raio=6):
    _titulo, _um, _varios, traco, cor = TELAS[nome]
    pixmap = _tela(tamanho)
    pintor = QPainter(pixmap)
    _fundo_capa(pintor, tamanho, cor, raio)
    margem = tamanho * .26
    _desenhar_traco(pintor, traco, "#ffffff",
                    QRectF(margem, margem, tamanho - 2 * margem, tamanho - 2 * margem))
    pintor.end()
    return pixmap


@lru_cache(maxsize=512)
def capa_registro(inicial, chave, redonda=False, tamanho=32):
    """Capa estável: a mesma chave (ex.: o álbum) gera sempre a mesma cor."""
    matiz = crc32(str(chave).encode()) % 360
    pixmap = _tela(tamanho)
    pintor = QPainter(pixmap)
    _fundo_capa(pintor, tamanho, QColor.fromHsv(matiz, 150, 150), tamanho / 2 if redonda else 4)
    fonte = pintor.font()
    fonte.setPixelSize(int(tamanho * .45))
    fonte.setBold(True)
    pintor.setFont(fonte)
    pintor.setPen(QColor("#ffffff"))
    pintor.drawText(QRectF(0, 0, tamanho, tamanho), Qt.AlignmentFlag.AlignCenter, inicial.upper())
    pintor.end()
    return pixmap


def arredondar(original, tamanho, raio):
    pixmap = _tela(tamanho)
    pintor = QPainter(pixmap)
    pintor.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    contorno = QPainterPath()
    contorno.addRoundedRect(QRectF(0, 0, tamanho, tamanho), raio, raio)
    pintor.setClipPath(contorno)
    pintor.drawPixmap(QRectF(0, 0, tamanho, tamanho), original, QRectF(original.rect()))
    pintor.end()
    return pixmap


def emblema(tamanho):
    """Só o símbolo da logo, sem o texto, para tamanhos pequenos."""
    original = QPixmap(":/imagens/Logo Scutify_ Música do Seu Jeito.png")
    lado = original.width()
    recorte = original.copy(int(lado * .245), int(lado * .092), int(lado * .508), int(lado * .508))
    return arredondar(recorte, tamanho, tamanho / 4)


def duracao(segundos):
    segundos = int(segundos)
    return f"{segundos // 60}:{segundos % 60:02d}"


def vestir_botao(botao, papel, traco, cor):
    botao.setIcon(icone(traco, cor))
    if botao.property("papel") != papel:
        botao.setProperty("papel", papel)
        # O QSS só reavalia propriedades quando o estilo é reaplicado.
        botao.style().unpolish(botao)
        botao.style().polish(botao)
