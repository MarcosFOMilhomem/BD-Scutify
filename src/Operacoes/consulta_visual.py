"""Consultas somente leitura montadas com nomes do dia a dia e traduzidas para SQL."""
import re
from dataclasses import dataclass, field
from datetime import date, datetime

from src.Operacoes.campos_blocos import identificador, literal_sql, nome_sensivel


@dataclass(frozen=True)
class Campo:
    rotulo: str
    sql: str
    tipo: str = "texto"  # texto, numero, duracao, data ou data_hora
    juncao: str = ""
    identidade: str = ""  # separa registros diferentes com o mesmo nome ao agrupar
    inicial: bool = True


@dataclass(frozen=True)
class Fonte:
    titulo: str
    singular: str
    plural: str
    tabela: str
    campos: dict
    juncoes: dict = field(default_factory=dict)  # nome: (junção necessária antes, SQL)
    tela: str = ""  # tela do app que empresta ícone e cor
    tipo: str = "tabela"  # tabela, visao ou materializada


def _juncao(tabela, origem, chave, antes="", apelido=""):
    nome = apelido or tabela
    return antes, f"INNER JOIN public.{tabela} AS {nome} ON {nome}.{chave} = {origem}.{chave}"


ALBUM = _juncao("album", "musica", "id_album")
ARTISTA = _juncao("artista", "album", "id_artista", "album")
GENERO = _juncao("genero", "musica", "id_genero")


def _musica(juncao, inicial=True):
    """Campos alcançados a partir de uma música; juncao é como se chega nela."""
    return {
        "musica": Campo("Música", "musica.titulo", "texto", juncao, "musica.id_musica"),
        "artista": Campo("Artista", "artista.nome_artistico", "texto", "artista", "artista.id_artista"),
        "album": Campo("Álbum", "album.titulo", "texto", "album", "album.id_album", inicial),
        "genero": Campo("Gênero", "genero.nome", "texto", "genero", "genero.id_genero", inicial),
        "duracao": Campo("Duração", "musica.duracao", "duracao", juncao, inicial=inicial),
    }


def _via_musica(origem):
    return {"musica": _juncao("musica", origem, "id_musica"), "album": ("musica", ALBUM[1]),
            "artista": ARTISTA, "genero": ("musica", GENERO[1])}


FONTES = {
    "musicas": Fonte("Músicas", "música", "músicas", "public.musica AS musica", _musica(""),
                     {"album": ALBUM, "artista": ARTISTA, "genero": GENERO}, "musicas"),
    "albuns": Fonte("Álbuns", "álbum", "álbuns", "public.album AS album", {
        "album": Campo("Álbum", "album.titulo", identidade="album.id_album"),
        "artista": Campo("Artista", "artista.nome_artistico", juncao="artista", identidade="artista.id_artista"),
        "lancamento": Campo("Lançamento", "album.data_lancamento", "data"),
    }, {"artista": ("", ARTISTA[1])}, "albuns"),
    "artistas": Fonte("Artistas", "artista", "artistas", "public.artista AS artista", {
        "artista": Campo("Artista", "artista.nome_artistico", identidade="artista.id_artista"),
        "pais": Campo("País", "artista.pais_origem"),
        "biografia": Campo("Biografia", "artista.biografia", inicial=False),
    }, {}, "artistas"),
    "playlists": Fonte("Playlists", "playlist", "playlists", "public.playlist AS playlist", {
        "playlist": Campo("Playlist", "playlist.nome", identidade="playlist.id_playlist"),
        "dono": Campo("Dono", "usuario.nome", juncao="usuario", identidade="usuario.id_usuario"),
        "visibilidade": Campo("Visibilidade", "playlist.visibilidade"),
        "descricao": Campo("Descrição", "playlist.descricao", inicial=False),
    }, {"usuario": _juncao("usuario", "playlist", "id_usuario")}, "playlists"),
    "faixas": Fonte("Faixas das playlists", "faixa", "faixas", "public.playlist_musica AS faixa", {
        "playlist": Campo("Playlist", "playlist.nome", juncao="playlist", identidade="playlist.id_playlist"),
        "ordem": Campo("Ordem", "faixa.ordem", "numero"),
        **_musica("musica", False),
        "inclusao": Campo("Incluída em", "faixa.data_inclusao", "data_hora", inicial=False),
    }, {"playlist": _juncao("playlist", "faixa", "id_playlist"), **_via_musica("faixa")}, "musicas_playlist"),
    "usuarios": Fonte("Usuários", "usuário", "usuários", "public.usuario AS usuario", {
        "usuario": Campo("Usuário", "usuario.nome", identidade="usuario.id_usuario"),
        "plano": Campo("Plano", "usuario.plano"),
        "cadastro": Campo("Cadastro", "usuario.data_cadastro", "data_hora"),
        "nascimento": Campo("Nascimento", "usuario.data_nascimento", "data", inicial=False),
    }, {}, "usuarios"),
    "historico": Fonte("Reproduções", "reprodução", "reproduções", "public.historico_reproducao AS historico", {
        "usuario": Campo("Usuário", "usuario.nome", juncao="usuario", identidade="usuario.id_usuario"),
        **_musica("musica", False),
        "plano": Campo("Plano", "usuario.plano", juncao="usuario", inicial=False),
        "quando": Campo("Quando", "historico.data_hora", "data_hora"),
    }, {"usuario": _juncao("usuario", "historico", "id_usuario"), **_via_musica("historico")}, "historico"),
}

TITULOS_VISOES = {
    "vw_catalogo": ("Catálogo completo", "musicas"),
    "vw_playlist_faixas": ("Faixas de cada playlist", "musicas_playlist"),
    "vw_historico_detalhado": ("Histórico detalhado", "historico"),
    "vw_playlists_publicas": ("Playlists públicas", "playlists"),
    "vw_artistas_albuns": ("Artistas e seus álbuns", "artistas"),
    "vw_usuarios_playlists": ("Usuários e suas playlists", "usuarios"),
    "vw_musicas_nunca_tocadas": ("Músicas nunca tocadas", "musicas"),
    "vw_generos_musicas": ("Gêneros e suas músicas", "generos"),
    "vw_musicas_e_playlists": ("Músicas e playlists", "playlists"),
    "vw_ultima_reproducao": ("Última reprodução de cada usuário", "historico"),
    "mv_reproducoes_musica": ("Reproduções por música", "musicas"),
    "mv_reproducoes_artista": ("Reproduções por artista", "artistas"),
    "mv_reproducoes_genero": ("Reproduções por gênero", "generos"),
    "mv_resumo_album": ("Resumo dos álbuns", "albuns"),
    "mv_resumo_playlist": ("Resumo das playlists", "playlists"),
    "mv_tempo_usuario": ("Tempo ouvido por usuário", "usuarios"),
    "mv_reproducoes_plano": ("Reproduções por plano e gênero", "usuarios"),
    "mv_reproducoes_mes": ("Reproduções por mês", "historico"),
    "mv_popularidade_playlist": ("Músicas em mais playlists", "playlists"),
    "mv_diversidade_usuario": ("Variedade de gêneros por usuário", "generos"),
}
ROTULOS = {
    "musica": "Música", "album": "Álbum", "genero": "Gênero", "usuario": "Usuário", "duracao": "Duração",
    "descricao": "Descrição", "data_hora": "Quando", "data_lancamento": "Lançamento", "reproducoes": "Reproduções",
    "duracao_total": "Duração total", "segundos": "Tempo ouvido", "segundos_ouvidos": "Tempo ouvido", "mes": "Mês",
    "generos_distintos": "Gêneros diferentes",
}
DURACOES = {"duracao", "duracao_total", "segundos", "segundos_ouvidos"}

CONSULTA_VISOES = """
SELECT c.relname, quote_ident(n.nspname) || '.' || quote_ident(c.relname), c.relkind = 'm',
       a.attname, quote_ident(a.attname), format_type(a.atttypid, NULL)
FROM pg_catalog.pg_class c
JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
JOIN pg_catalog.pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
WHERE n.nspname = 'public' AND c.relkind IN ('v', 'm')
ORDER BY c.relkind DESC, c.relname, a.attnum
"""


def _tipo(nome, tipo_sql):
    if nome in DURACOES:
        return "duracao"
    if tipo_sql in ("smallint", "integer", "bigint", "numeric", "real", "double precision"):
        return "numero"
    if tipo_sql.startswith("timestamp"):
        return "data_hora"
    return "data" if tipo_sql == "date" else "texto"


def fontes_das_visoes(linhas):
    """As visões do banco viram fontes sem cadastro manual; códigos internos e senhas ficam de fora."""
    grupos = {}
    for visao, tabela, materializada, coluna, sql, tipo in linhas:
        if coluna.startswith("id_") or nome_sensivel(coluna):
            continue
        campos = grupos.setdefault(visao, (tabela, materializada, {}))[2]
        rotulo = ROTULOS.get(coluna, coluna.replace("_", " ").capitalize())
        campos[coluna] = Campo(rotulo, sql, _tipo(coluna, tipo))
    fontes = {}
    for visao, (tabela, materializada, campos) in grupos.items():
        padrao = re.sub(r"^(vw|mv)_", "", visao).replace("_", " ").capitalize(), "historico"
        titulo, tela = TITULOS_VISOES.get(visao, padrao)
        fontes[visao] = Fonte(titulo, "linha", "linhas", tabela, campos, {}, tela,
                              "materializada" if materializada else "visao")
    return fontes


# tipo do campo -> {texto mostrado: operador}
IGUALDADE = {"é": "=", "não é": "<>"}
VAZIO = {"está vazio": "IS NULL", "está preenchido": "IS NOT NULL"}
TEMPO = {"em": "=", "a partir de": ">=", "até": "<="}
OPERADORES = {
    "texto": {**IGUALDADE, "contém": "contem", "começa com": "comeca", **VAZIO},
    "numero": {**IGUALDADE, "maior que": ">", "menor que": "<", **VAZIO},
    "duracao": {"maior que": ">", "menor que": "<", **IGUALDADE, **VAZIO},
    "data": {**TEMPO, **VAZIO},
    "data_hora": {**TEMPO, **VAZIO},
}


def ler_valor(tipo, texto):
    """Valor pronto para o SQL ou None quando o texto não serve para o tipo."""
    texto = str(texto).strip()
    if tipo == "duracao" and (tempo := re.fullmatch(r"(\d+):([0-5]?\d)", texto)):
        return str(int(tempo[1]) * 60 + int(tempo[2]))
    if tipo in ("numero", "duracao"):
        texto = texto.replace(",", ".")
        return texto if re.fullmatch(r"-?\d+(\.\d+)?", texto) else None
    if tipo in ("data", "data_hora"):
        try:
            return date.fromisoformat(texto).isoformat()
        except ValueError:
            return None
    return texto or None


def mostrar(valor, tipo):
    if valor is None:
        return "—"
    if tipo == "duracao":
        segundos = int(valor)
        horas, minutos = segundos // 3600, segundos // 60 % 60
        return f"{horas}:{minutos:02d}:{segundos % 60:02d}" if horas else f"{minutos}:{segundos % 60:02d}"
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y %H:%M")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    return str(valor).replace(".", ",") if tipo == "numero" else str(valor)


@dataclass
class Filtro:
    campo: str
    operador: str
    valor: str = ""


@dataclass
class Consulta:
    fonte: Fonte
    campos: list = None
    filtros: list = field(default_factory=list)
    todas: bool = True
    grupo: str = ""
    medida: str = "contagem"
    ordem: str = ""
    decrescente: bool = False
    limite: int = 0

    def __post_init__(self):
        if self.campos is None:
            self.campos = [nome for nome, campo in self.fonte.campos.items() if campo.inicial]

    def medidas(self):
        """chave: (texto da opção, título da coluna, SQL, tipo)"""
        titulo = self.fonte.plural.capitalize()
        opcoes = {"contagem": (f"a quantidade de {self.fonte.plural}", titulo, "COUNT(*)", "numero")}
        for nome, campo in self.fonte.campos.items():
            if campo.tipo in ("numero", "duracao") and nome != "ordem":
                casas = 0 if campo.tipo == "duracao" else 1
                rotulo = campo.rotulo
                opcoes[f"soma:{nome}"] = (f"a soma de {rotulo}", f"Soma de {rotulo}", f"SUM({campo.sql})", campo.tipo)
                opcoes[f"media:{nome}"] = (f"a média de {rotulo}", f"Média de {rotulo}",
                                           f"ROUND(AVG({campo.sql})::numeric, {casas})", campo.tipo)
        return opcoes

    def colunas(self):
        """(título, tipo) na ordem do resultado."""
        if self.grupo:
            campo, medida = self.fonte.campos[self.grupo], self.medidas()[self.medida]
            return [(campo.rotulo, campo.tipo), (medida[1], medida[3])]
        return [(self.fonte.campos[n].rotulo, self.fonte.campos[n].tipo) for n in self.campos]

    def opcoes_ordem(self):
        if self.grupo:
            return {"medida": self.medidas()[self.medida][1], self.grupo: self.fonte.campos[self.grupo].rotulo}
        return {nome: campo.rotulo for nome, campo in self.fonte.campos.items()}

    def ajustar_ordem(self):
        """Depois de agrupar ou desagrupar, a ordenação antiga pode não existir mais."""
        if self.ordem and self.ordem not in self.opcoes_ordem():
            self.ordem, self.decrescente = ("medida", True) if self.grupo else ("", False)

    def condicao(self, filtro):
        campo = self.fonte.campos[filtro.campo]
        operador = OPERADORES[campo.tipo][filtro.operador]
        if operador.startswith("IS"):
            return f"{campo.sql} {operador}"
        valor = ler_valor(campo.tipo, filtro.valor)
        if valor is None:
            return ""
        if operador in ("contem", "comeca"):
            # % e _ digitados são texto comum; ! é o escape para não depender de barras.
            padrao = re.sub(r"([!%_])", r"!\1", valor) + "%"
            return f"{campo.sql} ILIKE {literal_sql(('%' if operador == 'contem' else '') + padrao)} ESCAPE '!'"
        if campo.tipo in ("numero", "duracao"):
            return f"{campo.sql} {operador} {valor}"
        coluna = campo.sql + ("::date" if campo.tipo == "data_hora" else "")
        return f"{coluna} {operador} {literal_sql(valor)}"

    def _juncoes(self, nomes):
        usadas = set()
        for nome in nomes:
            juncao = self.fonte.campos[nome].juncao
            while juncao and juncao not in usadas:
                usadas.add(juncao)
                juncao = self.fonte.juncoes[juncao][0]
        return [sql for nome, (_antes, sql) in self.fonte.juncoes.items() if nome in usadas]

    def sql(self):
        campos = self.fonte.campos
        condicoes = [(f.campo, c) for f in self.filtros if (c := self.condicao(f))]
        usados = [nome for nome, _ in condicoes]
        if self.grupo:
            campo, medida = campos[self.grupo], self.medidas()[self.medida]
            usados.append(self.grupo)
            if ":" in self.medida:
                usados.append(self.medida.split(":")[1])
            selecao = [f"{campo.sql} AS {identificador(campo.rotulo)}",
                       f"{medida[2]} AS {identificador(medida[1])}"]
        else:
            usados += self.campos
            selecao = [f"{campos[n].sql} AS {identificador(campos[n].rotulo)}" for n in self.campos]
        if self.ordem and self.ordem != "medida":
            usados.append(self.ordem)
        linhas = ["SELECT " + ",\n       ".join(selecao), f"FROM {self.fonte.tabela}", *self._juncoes(usados)]
        if condicoes:
            uniao = "\n  AND " if self.todas else "\n   OR "
            linhas.append("WHERE " + uniao.join(c for _, c in condicoes))
        if self.grupo:
            linhas.append("GROUP BY " + ", ".join(filter(None, (campo.identidade, campo.sql))))
        if self.ordem:
            alvo = medida[2] if self.ordem == "medida" else campos[self.ordem].sql
            desempate = f", {campo.sql}" if self.ordem == "medida" else ""
            linhas.append(f"ORDER BY {alvo} {'DESC NULLS LAST' if self.decrescente else 'ASC'}{desempate}")
        if self.limite:
            linhas.append(f"LIMIT {self.limite}")
        return "\n".join(linhas)

    def sql_valores(self, nome):
        """Opções existentes para o filtro de um campo de texto."""
        campo = self.fonte.campos[nome]
        return "\n".join([f"SELECT DISTINCT {campo.sql}", f"FROM {self.fonte.tabela}", *self._juncoes([nome]),
                          f"WHERE {campo.sql} IS NOT NULL", "ORDER BY 1 LIMIT 200"])

    def titulo(self):
        if not self.grupo:
            return self.fonte.titulo
        return f"{self.medidas()[self.medida][1]} por {self.fonte.campos[self.grupo].rotulo.lower()}"

    def descricao(self):
        partes = []
        for filtro in self.filtros:
            if self.condicao(filtro):
                campo = self.fonte.campos[filtro.campo]
                valor = filtro.valor
                if OPERADORES[campo.tipo][filtro.operador].startswith("IS"):
                    valor = ""
                elif campo.tipo in ("data", "data_hora"):
                    valor = mostrar(date.fromisoformat(valor), "data")
                partes.append(f"{campo.rotulo} {filtro.operador} {valor}".strip())
        return (" e " if self.todas else " ou ").join(partes)


# (pergunta, fonte, argumentos da Consulta); só aparecem as que têm a fonte no banco.
EXEMPLOS = (
    ("Quais são as 5 músicas mais tocadas?", "historico",
     {"grupo": "musica", "ordem": "medida", "decrescente": True, "limite": 5}),
    ("Quais gêneros têm mais músicas?", "musicas", {"grupo": "genero", "ordem": "medida", "decrescente": True}),
    ("Quem passou mais tempo ouvindo?", "historico",
     {"grupo": "usuario", "medida": "soma:duracao", "ordem": "medida", "decrescente": True}),
    ("Quais músicas passam de 4 minutos?", "musicas",
     {"filtros": [("duracao", "maior que", "4:00")], "ordem": "duracao", "decrescente": True}),
    ("Quais músicas ninguém ouviu?", "vw_musicas_nunca_tocadas", {}),
    ("Quais artistas ainda não têm álbum?", "vw_artistas_albuns", {"filtros": [("album", "está vazio", "")]}),
    ("Quantas vezes cada música tocou?", "mv_reproducoes_musica", {"ordem": "reproducoes", "decrescente": True}),
)


def consulta_exemplo(fonte, argumentos):
    filtros = [Filtro(*dados) for dados in argumentos.get("filtros", ())]
    return Consulta(fonte, **{**argumentos, "filtros": filtros})
