"""IntegraÃ§Ã£o Qt sem conexÃ£o ao banco: python -B -m unittest discover -s tests -v."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"))
import unittest
import sys
from datetime import date, datetime
from unittest.mock import patch
from PySide6.QtCore import QDate, QTimer, qInstallMessageHandler, SIGNAL, QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QMessageBox, QLineEdit, QComboBox, QDateEdit
from src.Interface.gerenciador_janelas import GerenciadorJanelas
from src.Operacoes.tabela import Tabela
from src.Operacoes.terminal import ResultadoTerminal


class NavegacaoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.consultas = []
        self.linhas = {}
        self.proximos = {}
        self.erros = []
        self.qt_mensagens = []
        def mensagem_qt(tipo, contexto, texto):
            self.qt_mensagens.append(texto)
            print(texto, file=sys.stderr)
        self.handler = qInstallMessageHandler(mensagem_qt)
        self.patches = [
            patch("src.Operacoes.blocos.MetadadosBlocos.atualizar", return_value=ResultadoTerminal()),
            patch('src.Banco.conexao.psycopg2.connect', side_effect=AssertionError('Banco real proibido')),
            patch.object(Tabela, 'executar', autospec=True, side_effect=self.executar),
            patch.object(QMessageBox, 'critical', side_effect=lambda *a: self.erros.append(a[2])),
            patch.object(QMessageBox, 'information', return_value=QMessageBox.StandardButton.Ok),
            patch.object(QMessageBox, 'warning', side_effect=lambda *a: self.erros.append(a[2])),
            patch.object(QMessageBox, 'question', return_value=QMessageBox.StandardButton.Yes),
        ]
        for p in self.patches: p.start()
        self.g = GerenciadorJanelas()
        self.g.abrir('inicio')
        self.consultas.clear()

    def tearDown(self):
        self.g.liberar_janelas()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.g.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()
        for p in reversed(self.patches): p.stop()
        qInstallMessageHandler(self.handler)
        self.assertEqual(self.erros, [])
        self.assertEqual(self.qt_mensagens, [])

    def executar(self, operacao, sql, parametros=None, fetch=False):
        # Banco simulado isolado; os mÃ©todos SQL reais das oito entidades continuam ativos.
        nome = type(operacao).__name__
        dados = self.linhas.setdefault(nome, [])
        self.consultas.append((nome, sql, parametros))
        if fetch:
            resultado = list(dados)
            if ' WHERE ' in sql:
                if 'ILIKE' in sql:
                    termo = parametros[0].strip('%').lower()
                    resultado = [r for r in dados if termo in str(r[1]).lower()]
                elif nome == 'PlaylistMusica':
                    # Playlist, música e ordem; o período da data é coberto em test_pesquisa.py.
                    chave = tuple(parametros[:3])
                    resultado = [r for r in dados if tuple(r[:len(chave)]) == chave]
                elif 'id_usuario = %s' in sql and nome == 'HistoricoReproducao':
                    resultado = [r for r in dados if r[1] == parametros[0]]
                else:
                    resultado = [r for r in dados if r[0] == parametros[0]]
            return resultado
        if 'INSERT INTO' in sql:
            if nome == 'PlaylistMusica': linha = tuple(parametros)
            else:
                novo = self.proximos.get(nome, 1)
                self.proximos[nome] = novo + 1
                linha = (novo, *parametros)
                if nome == 'Usuario': linha += (datetime(2026, 1, 1),)
            dados.append(linha)
        elif 'UPDATE ' in sql:
            for i, r in enumerate(dados):
                if nome == 'PlaylistMusica' and r[:2] == tuple(parametros[-2:]):
                    dados[i] = (*r[:2], *parametros[:2])
                elif nome != 'PlaylistMusica' and r[0] == parametros[-1]:
                    dados[i] = (r[0], *parametros[:-1])
        elif 'DELETE FROM' in sql:
            dados[:] = [r for r in dados if (r[:2] != tuple(parametros) if nome == 'PlaylistMusica' else r[0] != parametros[0])]

    def test_72_transicoes_e_repeticao(self):
        identidades = {n: id(j) for n, j in self.g.janelas.items()}
        for origem in self.g.TELAS:
            self.g.abrir(origem)
            for destino in self.g.TELAS:
                if origem == destino: continue
                self.g.abrir(origem)
                self.consultas.clear()
                self.g.acoes[origem][destino].trigger()
                self.app.processEvents()
                self.assertEqual(self.g.nome_atual, destino)
                self.assertEqual(sum(j.isVisible() for j in self.g.janelas.values()), 1)
                self.assertFalse(self.g.acoes[destino][destino].isEnabled())
                nomes = [c[0] for c in self.consultas]
                self.assertEqual(len(nomes), len(set(nomes)), 'Consulta duplicada na transiÃ§Ã£o')
                antes = len(self.consultas)
                self.assertFalse(self.g.abrir(destino))
                self.assertEqual(len(self.consultas), antes)
        self.assertEqual(identidades, {n: id(j) for n, j in self.g.janelas.items()})

    def test_conexoes_idempotentes(self):
        antes = {
            (origem, destino): acao.receivers(SIGNAL('triggered(bool)'))
            for origem, acoes in self.g.acoes.items()
            for destino, acao in acoes.items()
        }
        self.g.conectar_menus()
        self.g.conectar_menus()
        self.g.acoes['inicio']['musicas'].trigger()
        self.assertEqual([r[0] for r in self.consultas], ['Album', 'Genero', 'Musica'])
        from PySide6.QtUiTools import QUiLoader
        from PySide6.QtGui import QAction
        for origem, acoes in self.g.acoes.items():
            base = QUiLoader().load(str(self.g.pasta / self.g.arquivos[origem]))
            for destino, acao in acoes.items():
                original = base.findChild(QAction, self.g.TELAS[destino][1])
                self.assertEqual(acao.receivers(SIGNAL('triggered(bool)')),
                                 original.receivers(SIGNAL('triggered(bool)')) + 1)
                self.assertEqual(acao.receivers(SIGNAL('triggered(bool)')), antes[origem, destino])
            base.deleteLater()

    def preencher(self, controlador):
        for campo in controlador.janela.findChildren(QLineEdit):
            if campo.isEnabled() and not campo.isReadOnly(): campo.setText('2000' if campo.objectName().startswith('pesquisa_') else '2' if campo.objectName() in ('txtDuracao', 'txtNumFaixa', 'txtOrdem') else 'Teste')
        for campo in controlador.janela.findChildren(QDateEdit):
            if campo.isEnabled(): campo.setDate(QDate(2000, 1, 1))
        for campo in controlador.janela.findChildren(QComboBox):
            if campo.isEnabled(): campo.setCurrentIndex(0)

    def test_crud_apos_navegar_e_relacionamentos(self):
        for nome in ('usuarios', 'artistas', 'generos', 'albuns', 'musicas', 'playlists', 'musicas_playlist', 'historico'):
            self.g.abrir('inicio')
            self.g.abrir(nome)
            c = self.g.controladores[nome]
            c.btn_inserir.click()
            self.preencher(c)
            c.btn_inserir.click()
            self.assertEqual(c.tabela.rowCount(), 1, nome)
            self.g.abrir('inicio')
            self.g.abrir(nome)
            self.assertEqual(c.tabela.rowCount(), 1)
            c.tabela.selectRow(0)
            c.btn_atualizar.click()
            self.preencher(c)
            c.btn_atualizar.click()
            self.assertEqual(c.estado, 'inicial')
            c.btn_pesquisar.click()
            self.preencher(c)
            c.btn_pesquisar.click()
            self.assertEqual(c.tabela.rowCount(), 1)
            c.btn_resetar.click()
        self.g.abrir('musicas')
        c = self.g.controladores['musicas']
        self.assertEqual(c.combo_album.count(), 1)
        self.assertEqual(c.combo_genero.count(), 1)
        # EdiÃ§Ã£o no cadastro relacionado aparece no combo apÃ³s a transiÃ§Ã£o.
        self.linhas['Album'][0] = (1, 'Renomeado', date(2000, 1, 1), 'capa', 1)
        self.g.abrir('inicio'); self.g.abrir('musicas')
        self.assertEqual(c.combo_album.itemText(0), 'Renomeado')
        # RemoÃ§Ãµes em ordem de dependÃªncia, exercitando o fluxo dos botÃµes.
        for nome in ('historico', 'musicas_playlist', 'playlists', 'musicas', 'albuns', 'generos', 'artistas', 'usuarios'):
            self.g.abrir(nome)
            c = self.g.controladores[nome]
            c.tabela.selectRow(0)
            c.btn_deletar.click()
            self.assertEqual(c.tabela.rowCount(), 0)

    def test_atualizacao_herdada_preserva_chave_composta(self):
        self.linhas['Playlist'] = [(1, 'Lista', 'Descrição', 'Pública', 1)]
        self.linhas['Musica'] = [(1, 'A', 100, 1, 'a.mp3', 1, 1),
                                 (2, 'B', 100, 2, 'b.mp3', 1, 1)]
        agora = datetime(2026, 1, 1)
        self.linhas['PlaylistMusica'] = [(1, 1, 1, agora), (1, 2, 2, agora)]
        self.g.abrir('musicas_playlist')
        c = self.g.controladores['musicas_playlist']
        c.tabela.setSortingEnabled(False)
        c.carregar_registros()
        c.tabela.selectRow(1)
        self.assertEqual(c.id_selecionado, (1, 2))
        c.btn_atualizar.click()
        c.txt_ordem.setText('3')
        c.btn_atualizar.click()
        self.assertEqual(self.linhas['PlaylistMusica'][0], (1, 1, 1, agora))
        self.assertEqual(self.linhas['PlaylistMusica'][1][0:3], (1, 2, 3))
        escritas = [(sql, parametros) for _, sql, parametros in self.consultas
                    if 'UPDATE public.Playlist_Musica' in sql]
        self.assertEqual(len(escritas), 1)
        self.assertEqual(escritas[0][1][-2:], (1, 2))
        self.assertEqual(c.estado, 'inicial')

    def test_edicao_preservada_ao_navegar_e_confirmada_ao_sair(self):
        self.g.abrir('generos')
        c = self.g.controladores['generos']
        c.btn_inserir.click()
        c.txt_nome.setText('Rascunho')
        with patch.object(QMessageBox, 'question') as confirmar:
            self.assertTrue(self.g.abrir('usuarios'))
            self.assertTrue(self.g.abrir('terminal'))
            self.assertTrue(self.g.abrir('generos'))
            confirmar.assert_not_called()
        self.assertEqual(c.txt_nome.text(), 'Rascunho')
        self.assertEqual(c.estado, 'inserindo')
        self.g.abrir('terminal')
        with patch.object(QMessageBox, 'question', return_value=QMessageBox.StandardButton.No):
            self.g.atual.close()
        self.assertFalse(self.g._encerrando)
        self.assertEqual(c.txt_nome.text(), 'Rascunho')
        self.assertTrue(self.g.atual.isVisible())

    def test_falha_de_atualizacao_mantem_origem(self):
        with patch.object(self.g.controladores['generos'], 'carregar_registros', return_value=False):
            self.assertFalse(self.g.abrir('generos'))
        self.assertEqual(self.g.nome_atual, 'inicio')
        self.assertTrue(self.g.atual.isVisible())
        self.assertEqual(sum(j.isVisible() for j in self.g.janelas.values()), 1)

    def test_encerramento(self):
        self.g.abrir('historico')
        QTimer.singleShot(0, self.g.atual.close)
        QTimer.singleShot(1000, self.app.quit)
        self.app.exec()
        self.assertFalse(any(j.isVisible() for j in self.g.janelas.values()))


if __name__ == '__main__': unittest.main()
