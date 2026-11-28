"""Definições reutilizáveis, tipos e geração dos campos estruturados de blocos."""
import csv
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class DefinicaoCampo:
    nome: str
    rotulo: str
    tipo: str
    linha: int
    coluna: int


CONDICAO = (
    DefinicaoCampo("coluna", "Variável", "coluna", 0, 0),
    DefinicaoCampo("comparador", "Comparador", "comparador", 0, 1),
    DefinicaoCampo("valor1", "Valor", "valor", 0, 2),
    DefinicaoCampo("valor2", "AND — Valor final", "valor", 1, 2),
)
ESTRUTURAS = {
    "condicao": CONDICAO,
    "atribuicao": CONDICAO[:3],
    "relacao": (
        DefinicaoCampo("tabela", "Tabela ou view", "tabela", 0, 0),
        DefinicaoCampo("alias", "Alias (opcional)", "texto", 0, 1),
    ),
    "ordenacao": (
        DefinicaoCampo("coluna", "Coluna", "coluna", 0, 0),
        DefinicaoCampo("direcao", "Direção", "direcao", 0, 1),
    ),
    "agrupamento": (DefinicaoCampo("coluna", "Coluna", "coluna", 0, 0),),
    "limite": (DefinicaoCampo("quantidade", "Quantidade", "numero", 0, 0),),
    "alteracao": (
        DefinicaoCampo("tabela", "Tabela", "tabela", 0, 0),
        DefinicaoCampo("acao", "Operação", "acao", 0, 1),
        DefinicaoCampo("coluna_alterar", "Coluna existente", "coluna_alterar", 1, 0),
        DefinicaoCampo("novo_nome", "Novo nome", "texto", 1, 1),
        DefinicaoCampo("tipo", "Tipo SQL", "tipo", 1, 2),
    ),
}
COMPARADORES = ("=", "<>", "!=", ">", "<", ">=", "<=", "LIKE", "ILIKE", "NOT LIKE",
                "NOT ILIKE", "BETWEEN", "NOT BETWEEN", "IN", "NOT IN", "IS NULL", "IS NOT NULL")
PADROES = {"LIKE", "ILIKE", "NOT LIKE", "NOT ILIKE"}
INTERVALOS = {"BETWEEN", "NOT BETWEEN"}
LISTAS = {"IN", "NOT IN"}
SEM_VALOR = {"IS NULL", "IS NOT NULL"}
MODOS_VALOR = ("Literal", "Expressão SQL", "Coluna")
ACOES_ALTER = ("ADD COLUMN", "DROP COLUMN", "ALTER COLUMN TYPE", "RENAME COLUMN", "RENAME TO")
TIPOS_SQL = ("INTEGER", "BIGINT", "VARCHAR(255)", "TEXT", "DATE", "TIMESTAMP", "BOOLEAN", "NUMERIC", "UUID")


def identificador(nome):
    return '"' + nome.replace('"', '""') + '"'


def nome_identificador(texto):
    texto = texto.strip()
    if len(texto) >= 2 and texto[0] == texto[-1] == '"':
        return texto[1:-1].replace('""', '"')
    # Em UTF-8, PostgreSQL normaliza apenas letras ASCII de nomes sem aspas.
    if re.fullmatch(r"[^\W\d][\w$]*", texto, re.UNICODE):
        return texto.translate(str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"))
    return texto


@dataclass(frozen=True)
class Coluna:
    esquema: str
    tabela: str
    nome: str
    tipo: str
    udt: str = ""
    referencia: dict | None = None
    visivel: bool = True

    @property
    def chave(self):
        return self.esquema, self.tabela, self.nome

    @property
    def familia(self):
        if self.udt in ("int2", "int4", "int8", "numeric", "float4", "float8", "money") or self.tipo in (
                "smallint", "integer", "bigint", "numeric", "real", "double precision", "decimal"):
            return "numero"
        if self.tipo == "date" or self.udt == "date":
            return "data"
        if "timestamp" in self.tipo or self.udt in ("timestamp", "timestamptz"):
            return "data_hora"
        if self.tipo == "boolean" or self.udt == "bool":
            return "booleano"
        if self.tipo in ("text", "character varying", "character", "varchar", "char") or self.udt in (
                "text", "varchar", "bpchar", "char", "name"):
            return "texto"
        return "outro"

    @property
    def sensivel(self):
        return nome_sensivel(self.nome)


def nome_sensivel(nome):
    nome = nome.casefold()
    return (any(parte in nome for parte in ("senha", "password", "passwd", "passphrase"))
            or any(parte in ("pwd", "pass", "passcode") for parte in re.split(r"\W+|_+", nome)))


@dataclass(frozen=True)
class OpcaoColuna:
    coluna: Coluna
    alias: str = ""

    @property
    def sql(self):
        partes = (self.alias, self.coluna.nome) if self.alias else self.coluna.chave
        return ".".join(identificador(parte) for parte in partes)

    @property
    def rotulo(self):
        partes = (self.alias, self.coluna.nome) if self.alias else self.coluna.chave
        return ".".join(partes)


TOKEN_IDENTIFICADOR = r'(?:"(?:[^"]|"")*"|[^\W\d][\w$]*)'
PADRAO_RELACAO = re.compile(
    rf"^\s*(?P<primeiro>{TOKEN_IDENTIFICADOR})(?:\s*\.\s*(?P<segundo>{TOKEN_IDENTIFICADOR}))?"
    rf"(?:\s+(?:AS\s+)?(?P<alias>{TOKEN_IDENTIFICADOR}))?\s*$", re.IGNORECASE | re.UNICODE)


def ler_relacao(texto):
    """Reconhece apenas nomes/aliases simples; não tenta interpretar SQL livre."""
    match = PADRAO_RELACAO.fullmatch(texto)
    if not match:
        return None
    primeiro, segundo, alias = match.group("primeiro", "segundo", "alias")
    return (nome_identificador(primeiro) if segundo else None,
            nome_identificador(segundo or primeiro), nome_identificador(alias) if alias else "")


def colunas_no_contexto(colunas, relacoes):
    disponiveis = []
    reconhecida = False
    for texto in relacoes:
        relacao = ler_relacao(texto)
        if relacao is None:
            continue
        esquema, tabela, alias = relacao
        candidatas = [c for c in colunas if c.tabela == tabela and (esquema is None or c.esquema == esquema)]
        if esquema is None and any(c.visivel for c in candidatas):
            candidatas = [c for c in candidatas if c.visivel]
        if candidatas:
            reconhecida = True
        disponiveis.extend(OpcaoColuna(c, alias) for c in candidatas)
    if not reconhecida:
        disponiveis = [OpcaoColuna(c) for c in colunas]
    return list({opcao.sql: opcao for opcao in disponiveis}.values())


def comparadores_compativeis(coluna):
    familia = coluna.familia if coluna else "texto"
    if familia in ("booleano", "outro"):
        return tuple(c for c in COMPARADORES if c in ("=", "<>", "!=", "IN", "NOT IN", "IS NULL", "IS NOT NULL"))
    return tuple(c for c in COMPARADORES if familia == "texto" or c not in PADROES)


def tipos_compativeis(esquerda, direita):
    a, b = esquerda.familia, direita.familia
    if a == b == "outro":
        return (esquerda.tipo, esquerda.udt) == (direita.tipo, direita.udt)
    return a == b or {a, b} <= {"data", "data_hora"}


def literal_sql(valor, coluna=None):
    if valor is None:
        return "NULL"
    texto = str(valor)
    familia = coluna.familia if coluna else "texto"
    if familia == "numero" and re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", texto.strip()):
        return texto.strip()
    if familia == "booleano" and texto.upper() in ("TRUE", "FALSE"):
        return texto.upper()
    escapado = texto.replace("'", "''")
    if "\\" in escapado:
        return "E'" + escapado.replace("\\", "\\\\") + "'"
    return "'" + escapado + "'"


def valor_sql(campos, nome, coluna=None, lista=False):
    valor = campos.get(nome, "")
    modo = campos.get("modo_" + nome, "Literal")
    if modo == "Coluna":
        return valor.sql if isinstance(valor, OpcaoColuna) else ""
    if modo == "Expressão SQL":
        return str(valor)
    if lista:
        # Listas de literais usam vírgulas; aspas simples permitem valores com vírgula.
        # Expressões e subconsultas têm um modo explícito e não passam por este leitor.
        try:
            valores = next(csv.reader([str(valor)], quotechar="'", doublequote=True, skipinitialspace=True))
        except (csv.Error, StopIteration):
            valores = [str(valor)]
        return ", ".join(literal_sql(v, coluna) for v in valores)
    return literal_sql(valor, coluna)


def corpo_estruturado(estrutura, campos):
    opcao = campos.get("coluna")
    coluna = opcao.coluna if isinstance(opcao, OpcaoColuna) else None
    referencia = opcao.sql if coluna else ""
    if estrutura in ("condicao", "atribuicao"):
        operador = "=" if estrutura == "atribuicao" else campos.get("comparador", "=")
        if estrutura == "atribuicao":
            referencia = identificador(coluna.nome) if coluna else ""
        if operador in SEM_VALOR:
            return f"{referencia} {operador}"
        primeiro = valor_sql(campos, "valor1", coluna, operador in LISTAS)
        if operador in LISTAS:
            primeiro = f"({primeiro})"
        if operador in INTERVALOS:
            primeiro += " AND " + valor_sql(campos, "valor2", coluna)
        return f"{referencia} {operador} {primeiro}"
    if estrutura == "relacao":
        tabela, alias = campos.get("tabela", ""), campos.get("alias", "")
        return tabela + (" AS " + identificador(nome_identificador(alias)) if alias else "")
    if estrutura == "ordenacao":
        return referencia + " " + campos.get("direcao", "ASC")
    if estrutura == "agrupamento":
        return referencia
    if estrutura == "limite":
        return str(campos.get("quantidade", ""))
    if estrutura == "alteracao":
        tabela, acao = campos.get("tabela", ""), campos.get("acao", "ADD COLUMN")
        antiga = campos.get("coluna_alterar")
        antiga = identificador(antiga.coluna.nome) if isinstance(antiga, OpcaoColuna) else ""
        nova = identificador(nome_identificador(campos["novo_nome"])) if campos.get("novo_nome") else ""
        tipo = campos.get("tipo", "INTEGER")
        sufixo = {"ADD COLUMN": f"ADD COLUMN {nova} {tipo}", "DROP COLUMN": f"DROP COLUMN {antiga}",
                  "ALTER COLUMN TYPE": f"ALTER COLUMN {antiga} TYPE {tipo}",
                  "RENAME COLUMN": f"RENAME COLUMN {antiga} TO {nova}", "RENAME TO": f"RENAME TO {nova}"}
        return tabela + " " + sufixo[acao]
    return ""
