from src.Operacoes.tabela import Tabela


class MaisTocadas(Tabela):
    """Consulta somente leitura usada na tela inicial."""

    def selecionar(self, condicao=None, parametros=None):
        return self.executar(
            """
            SELECT m.titulo, ar.nome_artistico, al.titulo, COUNT(*), m.duracao
            FROM public.historico_reproducao h
            JOIN public.musica m ON m.id_musica = h.id_musica
            JOIN public.album al ON al.id_album = m.id_album
            JOIN public.artista ar ON ar.id_artista = al.id_artista
            GROUP BY m.id_musica, m.titulo, ar.nome_artistico, al.titulo, m.duracao
            ORDER BY COUNT(*) DESC, m.titulo
            LIMIT 10
            """,
            fetch=True
        )

    def inserir(self, dados):
        raise NotImplementedError("Consulta somente leitura.")

    def atualizar(self, dados):
        raise NotImplementedError("Consulta somente leitura.")

    def deletar(self, condicao, parametros=None):
        raise NotImplementedError("Consulta somente leitura.")
