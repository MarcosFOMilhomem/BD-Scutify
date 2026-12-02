"""Blocos (visual) e complemento automático dos Blocos SQL, sem banco real."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"))

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QComboBox, QPushButton

from src.Interface.gerenciador_janelas import GerenciadorJanelas
from src.Interface.tabela_visual import PROPORCAO
from src.Operacoes.blocos import ConstrutorBlocos
from src.Operacoes.campos_blocos import Coluna, OpcaoColuna
from src.Operacoes.consulta_visual import (
    CONSULTA_VISOES, FONTES, Consulta, Filtro, fontes_das_visoes, ler_valor, mostrar,
)
from src.Operacoes.tabela import Tabela
from src.Operacoes.terminal import ResultadoTerminal

VISOES = [
    ("mv_reproducoes_musica", "public.mv_reproducoes_musica", True, "id_musica", "id_musica", "integer"),
    ("mv_reproducoes_musica", "public.mv_reproducoes_musica", True, "musica", "musica", "character varying"),
    ("mv_reproducoes_musica", "public.mv_reproducoes_musica", True, "reproducoes", "reproducoes", "bigint"),
]


class ConsultaVisualTest(unittest.TestCase):
    def test_so_junta_as_tabelas_usadas(self):
        musicas = FONTES["musicas"]
        self.assertEqual(Consulta(musicas, campos=["musica"]).sql(),
                         'SELECT musica.titulo AS "Música"\nFROM public.musica AS musica')
        sql = Consulta(musicas, campos=["musica"], filtros=[Filtro("artista", "é", "Lua")]).sql()
        self.assertLess(sql.index("JOIN public.album"), sql.index("JOIN public.artista"))
        self.assertNotIn("genero", sql)

    def test_filtros_escapam_texto_e_ignoram_valor_invalido(self):
        c = Consulta(FONTES["musicas"], filtros=[Filtro("musica", "é", "D'Água"), Filtro("duracao", "maior que", "x")])
        self.assertIn("WHERE musica.titulo = 'D''Água'", c.sql())
        self.assertNotIn("AND", c.sql())
        c.filtros = [Filtro("musica", "contém", "50%_!"), Filtro("duracao", "maior que", "3:30")]
        c.todas = False
        self.assertIn("musica.titulo ILIKE '%50!%!_!!%' ESCAPE '!'\n   OR musica.duracao > 210", c.sql())
        self.assertEqual(c.descricao(), "Música contém 50%_! ou Duração maior que 3:30")

    def test_agrupamento_separa_homonimos_e_ajusta_ordem(self):
        c = Consulta(FONTES["historico"], grupo="musica", medida="soma:duracao", ordem="quando")
        c.ajustar_ordem()
        self.assertEqual((c.ordem, c.decrescente), ("medida", True))
        self.assertIn("GROUP BY musica.id_musica, musica.titulo", c.sql())
        self.assertEqual(c.colunas(), [("Música", "texto"), ("Soma de Duração", "duracao")])

    def test_valores_e_visoes(self):
        self.assertEqual([ler_valor("duracao", v) for v in ("3:30", "90", "3:99", "")], ["210", "90", None, None])
        self.assertEqual([mostrar(v, "duracao") for v in (65, 3661, None)], ["1:05", "1:01:01", "—"])
        fonte = fontes_das_visoes(VISOES)["mv_reproducoes_musica"]
        self.assertEqual((fonte.tipo, [c.rotulo for c in fonte.campos.values()]),
                         ("materializada", ["Música", "Reproduções"]))
        self.assertFalse(any("senha" in c.sql or "email" in c.sql for f in FONTES.values() for c in f.campos.values()))


class ComplementoBlocosTest(unittest.TestCase):
    def montar(self, *blocos):
        c = ConstrutorBlocos()
        for indice, dados in enumerate(blocos):
            c.inserir(indice, *dados)
        return c

    def test_completa_somente_consultas_com_uma_tabela(self):
        titulo = OpcaoColuna(Coluna("public", "album", "titulo", "text"))
        c = self.montar(("WHERE",))
        c.blocos[0].campos = {"coluna": titulo, "valor1": "Terra Molhada"}
        self.assertEqual(c.blocos_faltantes(), [(0, "FROM", '"public"."album"'), (0, "SELECT", "*")])
        for faltante in c.blocos_faltantes():
            c.inserir(*faltante)
        self.assertEqual(c.gerar_sql(),
                         'SELECT *\nFROM "public"."album"\nWHERE "public"."album"."titulo" = \'Terra Molhada\'')
        self.assertEqual(c.blocos_faltantes(), [])
        self.assertEqual(self.montar(("SELECT", "public.album.titulo")).blocos_faltantes(),
                         [(1, "FROM", '"public"."album"')])
        self.assertEqual(self.montar(("SELECT", "1")).blocos_faltantes(), [])
        outra = self.montar(("WHERE",), ("AND",))
        outra.blocos[0].campos = {"coluna": titulo}
        outra.blocos[1].campos = {"coluna": OpcaoColuna(Coluna("public", "musica", "titulo", "text"))}
        self.assertEqual(outra.blocos_faltantes(), [])
        for comando in ("DELETE FROM", "UPDATE", "SQL Livre"):
            c = self.montar((comando, "public.album"), ("WHERE",))
            c.blocos[1].campos = {"coluna": titulo}
            self.assertEqual(c.blocos_faltantes(), [], comando)


class BlocosVisualInterfaceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        for alvo in (
            patch.object(Tabela, "executar", return_value=[]),
            patch("src.Operacoes.blocos.MetadadosBlocos.atualizar", return_value=ResultadoTerminal()),
            patch("src.Banco.conexao.psycopg2.connect", side_effect=AssertionError("Banco real proibido")),
        ):
            alvo.start()
            self.addCleanup(alvo.stop)
        self.g = GerenciadorJanelas()
        self.addCleanup(self.liberar)
        self.c = self.g.controladores["blocos_visual"]
        self.enviados = []
        self.linhas = [("Chuva Mansa", 4), ("Barro", 2)]
        self.c.operacoes.executar = self.executar
        self.g.abrir("blocos_visual")

    def liberar(self):
        self.g.liberar_janelas()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def executar(self, sql):
        self.enviados.append(sql)
        if sql == CONSULTA_VISOES:
            return ResultadoTerminal(linhas=VISOES)
        if sql.startswith("SELECT DISTINCT"):
            return ResultadoTerminal(linhas=[("Fado",), ("MPB",)])
        return ResultadoTerminal(linhas=self.linhas)

    def escolher(self, nome, chave):
        combo = self.g.atual.findChild(QComboBox, nome)
        indice = combo.findData(chave)
        self.assertGreaterEqual(indice, 0, (nome, chave))
        combo.setCurrentIndex(indice)
        combo.activated.emit(indice)

    def clicar(self, nome):
        self.g.atual.findChild(QPushButton, nome).click()

    def test_resultado_acompanha_os_blocos(self):
        self.clicar("adicionar_filtrar")
        self.escolher("filtro0_campo", "genero")
        valor = self.g.atual.findChild(QComboBox, "filtro0_valor")
        self.assertEqual([valor.itemText(i) for i in range(valor.count())], ["Fado", "MPB"])
        valor.setEditText("MPB")
        self.assertTrue(self.c.espera.isActive())
        self.c.espera.timeout.emit()
        self.assertIn("genero.nome = 'MPB'", self.enviados[-1])
        self.assertEqual(self.c.sql.toPlainText(), self.enviados[-1])
        self.clicar("adicionar_agrupar")
        self.assertIn("GROUP BY genero.id_genero, genero.nome", self.enviados[-1])
        self.assertEqual([self.c.tabela.item(i, 1).data(PROPORCAO) for i in range(2)], [1.0, 0.5])
        next(b for b in self.c.conteudo.findChildren(QPushButton) if b.toolTip() == "Remover somente se").click()
        self.assertNotIn("WHERE", self.enviados[-1])

    def test_nomes_tecnicos_ficam_fora_da_tela(self):
        for chave in self.c.fontes:
            self.c.abrir_consulta(self.c.nova_consulta(chave))
            textos = [b.text() for b in self.c.conteudo.findChildren(QPushButton)]
            for combo in self.c.conteudo.findChildren(QComboBox):
                textos += [combo.itemText(i) for i in range(combo.count())]
            self.assertFalse([t for t in textos if "." in t or "_" in t], chave)

    def test_ultima_coluna_nao_pode_ser_desmarcada(self):
        self.linhas = []
        for nome in ("musica", "artista", "album", "genero", "duracao"):
            self.clicar(f"coluna_{nome}")
        self.assertEqual(self.c.consulta.campos, ["duracao"])
        self.assertTrue(self.g.atual.findChild(QPushButton, "coluna_duracao").isChecked())

    def test_relatorio_materializado_sql_e_falhas(self):
        self.assertTrue(self.c.btn_relatorio.isHidden())
        self.escolher("escolhaFonte", "mv_reproducoes_musica")
        self.assertFalse(self.c.btn_relatorio.isHidden())
        self.c.btn_relatorio.click()
        self.assertIn("CALL public.pr_atualizar_materializadas()", self.enviados)
        self.assertTrue(self.c.painel_sql.isHidden())
        self.c.btn_sql.click()
        self.assertFalse(self.c.painel_sql.isHidden())
        self.linhas = []
        self.c.atualizar()
        self.assertIn("Nada encontrado", self.c.aviso.text())
        self.c.operacoes.executar = lambda _sql: ResultadoTerminal(erro="sem conexão")
        self.c.atualizar()
        self.assertEqual((self.c.tabela.rowCount(), self.c.aviso.toolTip()), (0, "sem conexão"))
        self.assertFalse(self.c.aviso.isHidden())

    def test_consulta_preservada_ao_navegar(self):
        self.c.menu_exemplos.actions()[0].trigger()
        sql = self.enviados[-1]
        self.assertIn("LIMIT 5", sql)
        self.g.abrir("inicio")
        self.g.abrir("blocos_visual")
        self.assertEqual(self.enviados[-1], sql)


if __name__ == "__main__":
    unittest.main()
