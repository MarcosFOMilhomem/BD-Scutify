from pathlib import Path

from functools import partial

from PySide6.QtCore import QObject, QEvent, Qt, QTimer
from PySide6.QtGui import QAction
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton

from src.Interface.janelas.inicio_janela import InicioJanela
from src.Interface.janelas.usuario_janela import UsuarioJanela
from src.Interface.janelas.artista_janela import ArtistaJanela
from src.Interface.janelas.genero_janela import GeneroJanela
from src.Interface.janelas.playlist_janela import PlaylistJanela
from src.Interface.janelas.album_janela import AlbumJanela
from src.Interface.janelas.musica_janela import MusicaJanela
from src.Interface.janelas.playlist_musica_janela import PlaylistMusicaJanela
from src.Interface.janelas.historico_reproducao_janela import HistoricoReproducaoJanela
from src.Interface.janelas.terminal_janela import TerminalJanela
from src.Interface.janelas.blocos_janela import BlocosJanela
from src.Interface.janelas.blocos_visual_janela import BlocosVisualJanela
from src.Interface.barra_lateral import BarraLateral
from src.Interface.layout_janelas import configurar_redimensionamento
import src.Interface.recursos_rc

class GerenciadorJanelas(QObject):
    # Fonte única de identidade, arquivo, ação, controlador e relacionamentos.
    TELAS = {
        "blocos_visual": ("BlocosVisualJanela.ui", "actionBlocosVisual", BlocosVisualJanela, ()),
        "blocos": ("BlocosJanela.ui", "actionBlocos", BlocosJanela, ()),
        "terminal": ("TerminalJanela.ui", "actionTerminal", TerminalJanela, ()),
        "inicio": ("MainJanela.ui", "actionInicio", InicioJanela, ()),
        "usuarios": ("UsuarioJanela.ui", "actionUsuarios", UsuarioJanela, ()),
        "artistas": ("ArtistaJanela.ui", "actionArtistas", ArtistaJanela, ()),
        "generos": ("GeneroJanela.ui", "actionGeneros", GeneroJanela, ()),
        "albuns": ("AlbumJanela.ui", "actionAlbuns", AlbumJanela,
                   ("carregar_artistas",)),
        "musicas": ("MusicaJanela.ui", "actionMusicas", MusicaJanela,
                    ("carregar_albuns", "carregar_generos")),
        "playlists": ("PlaylistJanela.ui", "actionPlaylists", PlaylistJanela,
                      ("carregar_usuarios",)),
        "musicas_playlist": ("Playlist_MusicaJanela.ui", "actionMusicasPlaylist",
                             PlaylistMusicaJanela,
                             ("carregar_playlists", "carregar_musicas")),
        "historico": ("HistoricoJanela.ui", "actionHistoricoReproducao",
                      HistoricoReproducaoJanela,
                      ("carregar_usuarios", "carregar_musicas")),
    }

    def __init__(self):
        super().__init__(QApplication.instance())
        self.pasta = Path(__file__).resolve().parent
        self.loader = QUiLoader(self)
        self.arquivos = {nome: dados[0] for nome, dados in self.TELAS.items()}
        self.janelas = {}
        self.controladores = {}
        self.acoes = {}
        self.atual = None
        self.nome_atual = None
        self._menus_conectados = False
        self._navegando = False
        self._confirmando_saida = False
        self._encerrando = False
        self._liberado = False

        for nome, (arquivo, _, classe, _) in self.TELAS.items():
            janela = self.loader.load(str(self.pasta / arquivo))
            if janela is None:
                raise RuntimeError(
                    f"Erro ao carregar {arquivo}: {self.loader.errorString()}"
                )
            self.janelas[nome] = janela
            configurar_redimensionamento(janela, nome)
            BarraLateral(janela, nome, self.abrir)
            # São janelas de topo reutilizáveis, não filhas umas das outras.
            janela.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
            janela.destroyed.connect(partial(self._janela_destruida, nome))
            janela.installEventFilter(self)
            if classe is not None:
                self.controladores[nome] = classe(janela)

        self.conectar_menus()
        QApplication.instance().aboutToQuit.connect(self.liberar_janelas)

    def conectar_menus(self):
        """Conecta as ações editáveis no Designer uma única vez."""
        if self._menus_conectados:
            return
        for origem, janela in self.janelas.items():
            self.acoes[origem] = {}
            for destino, (_, nome_acao, _, _) in self.TELAS.items():
                acao = janela.findChild(QAction, nome_acao)
                if acao is None:
                    raise RuntimeError(f"Ação {nome_acao} não encontrada em {origem}!")
                acao.setEnabled(destino != origem)
                acao.triggered.connect(partial(self.abrir, destino))
                self.acoes[origem][destino] = acao
            sair = janela.findChild(QAction, "actionSair")
            if sair is None:
                raise RuntimeError(f"Ação actionSair não encontrada em {origem}!")
            sair.triggered.connect(self.encerrar)
        for destino in self.TELAS:
            atalho = self.janelas["inicio"].findChild(QPushButton, f"atalho_{destino}")
            if atalho is not None:
                atalho.clicked.connect(partial(self.abrir, destino))
        self._menus_conectados = True

    def confirmar_saida(self):
        if self._confirmando_saida:
            return False
        pendentes = [(nome, controlador) for nome, controlador in self.controladores.items()
                     if getattr(controlador, "estado", None) in ("inserindo", "atualizando")]
        for nome, controlador in pendentes:
            self._confirmando_saida = True
            try:
                resposta = QMessageBox.question(
                    self.atual,
                    "Alterações não salvas",
                    f"Há um formulário em edição em {self.janelas[nome].windowTitle()}. "
                    "Deseja descartar as alterações e sair?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
            finally:
                self._confirmando_saida = False
            if (self._liberado or self._encerrando
                    or self.controladores.get(nome) is not controlador):
                return False
            if resposta != QMessageBox.StandardButton.Yes:
                return False
        return True

    def atualizar_destino(self, nome):
        controlador = self.controladores.get(nome)
        if controlador is None or not hasattr(controlador, "carregar_registros"):
            return True
        if controlador.estado != "inicial":
            return True
        # Uma consulta por relacionamento e uma para a tabela de destino.
        # Nenhuma janela intermediária é aberta ou atualizada.
        for metodo in self.TELAS[nome][3]:
            getattr(controlador, metodo)()
        if not controlador.carregar_registros():
            return False
        controlador.estado_inicial()
        return True

    def abrir(self, nome, _checked=False):
        """Único ponto de transição; repetir a tela atual é uma operação vazia."""
        if nome not in self.TELAS:
            raise ValueError(f"Tela desconhecida: {nome}")
        if (self._liberado or self._encerrando or self._confirmando_saida
                or nome == self.nome_atual or self._navegando):
            return False
        if nome not in self.janelas:
            return False
        self._navegando = True
        try:
            # Os construtores já carregaram os dados na inicialização.
            if self.atual is not None and not self.atualizar_destino(nome):
                return False
            proxima = self.janelas[nome]
            maximizada = True
            geometria = None
            if self.atual is not None:
                maximizada = bool(self.atual.windowState() & Qt.WindowState.WindowMaximized)
                geometria = self.atual.normalGeometry()
            # Todas as telas são janelas de topo com título e menus próprios.
            # Ocultar primeiro evita sobreposição durante a transição.
            for janela in self.janelas.values():
                if janela is not proxima:
                    janela.hide()
            if maximizada:
                # Não restaure/redimensione uma janela maximizada enquanto oculta:
                # o HWND pode manter o tamanho máximo e o QWidget ficar menor.
                proxima.showMaximized()
            else:
                # Primeiro conclua a restauração nativa; só então transfira os
                # limites normais escolhidos pelo usuário para a janela visível.
                proxima.showNormal()
                if geometria is not None and geometria.isValid():
                    proxima.setGeometry(geometria)
            self.atual = proxima
            self.nome_atual = nome
            controlador = self.controladores.get(nome)
            if controlador is not None and hasattr(controlador, "ao_abrir"):
                controlador.ao_abrir()
            return True
        finally:
            self._navegando = False

    def eventFilter(self, objeto, evento):
        tipo = evento.type()
        if tipo == QEvent.Type.Close:
            # Consome Close: a destruição será agendada fora desta pilha.
            evento.ignore()
            if objeto is self.atual:
                self.encerrar()
            return True
        if tipo == QEvent.Type.DeferredDelete:
            # Também cobre deleteLater externo ao gerenciador.
            objeto.removeEventFilter(self)
        # QObject não tem processamento padrão necessário neste filtro.
        # Não devolva um wrapper em destruição ao método C++ da classe-base.
        return False

    def encerrar(self, _checked=False):
        """Pedido do X ou do menu; cancelamento mantém todas as instâncias."""
        if (self._encerrando or self._liberado or self._navegando
                or self._confirmando_saida):
            return False
        if not self.confirmar_saida():
            return False
        self._encerrando = True
        QTimer.singleShot(0, self._concluir_encerramento)
        return True

    def _concluir_encerramento(self):
        self.liberar_janelas()
        QApplication.instance().quit()

    def liberar_janelas(self):
        """Limpeza idempotente, inclusive para quit externo/aboutToQuit."""
        if self._liberado:
            return
        self._liberado = True
        self._encerrando = True
        janelas = list(self.janelas.values())
        # Retire TODOS os filtros antes de ocultar ou destruir qualquer janela.
        for janela in janelas:
            janela.removeEventFilter(self)
        self.atual = None
        self.nome_atual = None
        self.janelas.clear()
        for controlador in self.controladores.values():
            if hasattr(controlador, "fechar"):
                controlador.fechar()
        self.controladores.clear()
        self.acoes.clear()
        for janela in janelas:
            janela.hide()
            janela.deleteLater()

    def _janela_destruida(self, nome, _objeto=None):
        # Nunca consulte o objeto recebido: sua instância C++ está em destruição.
        self.janelas.pop(nome, None)
        controlador = self.controladores.pop(nome, None)
        if controlador is not None and hasattr(controlador, "fechar"):
            controlador.fechar()
        self.acoes.pop(nome, None)
        if self.nome_atual == nome:
            self.atual = None
            self.nome_atual = None
