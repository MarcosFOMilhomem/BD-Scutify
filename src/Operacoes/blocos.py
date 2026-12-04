"""Catálogo de fragmentos e montagem textual de SQL, sem interpretar comandos."""
from dataclasses import dataclass, field, replace
import json
import re

from src.Operacoes.campos_blocos import (
    TOKEN_IDENTIFICADOR, Coluna, OpcaoColuna, colunas_no_contexto, corpo_estruturado,
    identificador, nome_sensivel,
)
from src.Operacoes.terminal import Terminal


@dataclass(frozen=True)
class DefinicaoBloco:
    prefixo: str
    editor: str = "texto"
    metadados: tuple = ()
    estrutura: str = ""
    modo_valor: str = "Literal"


# As diferenças entre comandos são configurações, não subclasses.
CATALOGO = {
    nome: DefinicaoBloco(nome, editor, fontes)
    for nomes, editor, fontes in (
        (("SELECT", "SELECT DISTINCT", "ON", "WHERE", "AND", "OR", "GROUP BY",
          "ORDER BY", "HAVING", "RETURNING"), "combo", ("colunas", "funcoes")),
        (("FROM", "INNER JOIN", "LEFT JOIN", "RIGHT JOIN", "FULL JOIN", "CROSS JOIN"),
         "combo", ("tabelas", "views")),
        (("INSERT INTO", "UPDATE", "DELETE FROM", "ALTER TABLE", "DROP TABLE"),
         "combo", ("tabelas",)),
        (("DROP VIEW",), "combo", ("views",)),
        (("DROP INDEX",), "combo", ("indices",)),
        (("DROP FUNCTION",), "combo", ("funcoes",)),
        (("DROP DATABASE",), "combo", ("bancos",)),
        (("LIMIT", "OFFSET", "UNION", "UNION ALL", "INTERSECT", "EXCEPT",
          "CREATE TABLE", "DROP TRIGGER", "CREATE DATABASE", "BEGIN", "COMMIT", "ROLLBACK"),
         "texto", ()),
        (("VALUES", "SET", "CREATE VIEW", "CREATE INDEX", "CREATE FUNCTION",
          "CREATE TRIGGER", "GRANT", "REVOKE", "WITH", "EXPLAIN"), "multilinha", ()),
    )
    for nome in nomes
}
CATALOGO["SQL Livre"] = DefinicaoBloco("", "multilinha")
for estrutura, comandos in {
    "condicao": ("WHERE", "AND", "OR", "ON"),
    "relacao": ("FROM", "INNER JOIN", "LEFT JOIN", "RIGHT JOIN", "FULL JOIN", "CROSS JOIN", "UPDATE", "DELETE FROM"),
    "atribuicao": ("SET",), "ordenacao": ("ORDER BY",), "agrupamento": ("GROUP BY",),
    "limite": ("LIMIT", "OFFSET"), "alteracao": ("ALTER TABLE",),
}.items():
    for comando in comandos:
        CATALOGO[comando] = replace(CATALOGO[comando], estrutura=estrutura,
                                    modo_valor="Coluna" if comando == "ON" else "Literal")


CONSULTA = {"SELECT", "SELECT DISTINCT"}
# Só consultas são completadas; qualquer outro bloco (DELETE, UPDATE, SQL Livre...) fica como está.
COMPLETAVEIS = CONSULTA | {"FROM", "WHERE", "AND", "OR", "GROUP BY", "ORDER BY", "HAVING", "LIMIT", "OFFSET"}
COLUNA_COMPLETA = re.compile(
    rf"\s*({TOKEN_IDENTIFICADOR}\.{TOKEN_IDENTIFICADOR})\.{TOKEN_IDENTIFICADOR}\s*", re.UNICODE)


@dataclass
class BlocoSQL:
    comando: str = "SELECT"
    valor: str = ""
    estruturado: bool = False
    campos: dict = field(default_factory=dict)
    estados: dict = field(default_factory=dict)

    def corpo(self):
        return corpo_estruturado(CATALOGO[self.comando].estrutura, self.campos) if self.estruturado else self.valor

    def fragmento(self):
        prefixo = CATALOGO[self.comando].prefixo
        corpo = self.corpo()
        return f"{prefixo} {corpo}" if prefixo and corpo else prefixo or corpo


class ConstrutorBlocos:
    def __init__(self):
        self.blocos = []

    def inserir(self, indice, comando="SELECT", valor=""):
        if comando not in CATALOGO:
            raise ValueError(f"Comando desconhecido: {comando}")
        bloco = BlocoSQL(comando, valor, estruturado=bool(CATALOGO[comando].estrutura and not valor))
        self.blocos.insert(indice, bloco)
        return bloco

    def remover(self, indice):
        return self.blocos.pop(indice)

    def limpar(self):
        self.blocos.clear()

    def gerar_sql(self):
        return "\n".join(bloco.fragmento() for bloco in self.blocos)

    def blocos_faltantes(self):
        """(índice, comando, valor) para completar uma consulta sem SELECT ou sem FROM."""
        comandos = [b.comando for b in self.blocos]
        if not comandos or not set(comandos) <= COMPLETAVEIS:
            return []
        faltantes = []
        tem_select = comandos[0] in CONSULTA
        if "FROM" not in comandos:
            tabelas = set()
            for bloco in self.blocos:
                coluna = bloco.campos.get("coluna") if bloco.estruturado else None
                if isinstance(coluna, OpcaoColuna) and not coluna.alias:
                    tabelas.add(".".join(map(identificador, coluna.coluna.chave[:2])))
                elif bloco.comando in CONSULTA and (texto := COLUNA_COMPLETA.fullmatch(bloco.valor)):
                    tabelas.add(".".join(identificador(p.strip('"')) for p in texto[1].split(".")))
            # Com zero ou várias tabelas não há uma escolha segura: o usuário decide.
            if len(tabelas) != 1:
                return []
            faltantes.append((int(tem_select), "FROM", tabelas.pop()))
        if not tem_select:
            grupos = [b.corpo() for b in self.blocos if b.comando == "GROUP BY" and b.corpo()]
            faltantes.append((0, "SELECT", ", ".join([*grupos, "COUNT(*)"]) if grupos else "*"))
        return faltantes

    def colunas_disponiveis(self, metadados):
        relacoes = [b.corpo() for b in self.blocos if CATALOGO[b.comando].estrutura == "relacao"]
        return colunas_no_contexto(metadados.colunas, relacoes)


CONSULTA_METADADOS = """
SELECT 'tabelas', format('%I.%I', table_schema, table_name)
FROM information_schema.tables
WHERE table_type IN ('BASE TABLE', 'FOREIGN')
  AND table_schema NOT IN ('pg_catalog', 'information_schema')
UNION ALL
SELECT 'views', format('%I.%I', table_schema, table_name)
FROM information_schema.views
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
UNION ALL
SELECT 'colunas', format('%I.%I.%I', table_schema, table_name, column_name)
FROM information_schema.columns
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
UNION ALL
SELECT 'indices', format('%I.%I', n.nspname, c.relname)
FROM pg_catalog.pg_index i
JOIN pg_catalog.pg_class c ON c.oid = i.indexrelid
JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname NOT IN ('pg_catalog', 'information_schema')
  AND has_schema_privilege(n.oid, 'USAGE')
  AND NOT pg_is_other_temp_schema(n.oid)
UNION ALL
SELECT 'funcoes', format('%I.%I', n.nspname, p.proname)
FROM pg_catalog.pg_proc p
JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
WHERE p.prokind IN ('f', 'a', 'w') AND n.nspname <> 'information_schema'
  AND has_schema_privilege(n.oid, 'USAGE') AND has_function_privilege(p.oid, 'EXECUTE')
UNION ALL
SELECT 'bancos', datname FROM pg_catalog.pg_database
WHERE datallowconn AND has_database_privilege(oid, 'CONNECT')
UNION ALL
SELECT 'detalhes_coluna', json_build_object(
    'esquema', c.table_schema, 'tabela', c.table_name, 'nome', c.column_name,
    'tipo', c.data_type, 'udt', c.udt_name, 'visivel', pg_table_is_visible(r.oid),
    'referencia', (
        SELECT json_build_object('esquema', rn.nspname, 'tabela', rr.relname, 'nome', ra.attname)
        FROM pg_catalog.pg_constraint fk
        JOIN pg_catalog.pg_class rr ON rr.oid = fk.confrelid
        JOIN pg_catalog.pg_namespace rn ON rn.oid = rr.relnamespace
        JOIN pg_catalog.pg_attribute ra ON ra.attrelid = rr.oid
            AND ra.attnum = fk.confkey[array_position(fk.conkey, a.attnum)]
        WHERE fk.contype = 'f' AND fk.conrelid = r.oid AND a.attnum = ANY(fk.conkey)
        ORDER BY fk.oid LIMIT 1
    ))::text
FROM information_schema.columns c
JOIN pg_catalog.pg_namespace n ON n.nspname = c.table_schema
JOIN pg_catalog.pg_class r ON r.relnamespace = n.oid AND r.relname = c.table_name
JOIN pg_catalog.pg_attribute a ON a.attrelid = r.oid AND a.attname = c.column_name
WHERE c.table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY 1, 2
"""


class MetadadosBlocos:
    def __init__(self):
        # Sessão separada para a consulta não interferir em BEGIN/COMMIT do usuário.
        # Conexão, transações e erros continuam pertencendo ao executor validado.
        self.executor = Terminal()
        self.dados = {tipo: [] for tipo in ("tabelas", "views", "colunas", "indices", "funcoes", "bancos")}
        self.colunas = []
        self.cache_valores = {}

    def atualizar(self):
        resultado = self.executor.executar(CONSULTA_METADADOS)
        if not resultado.erro:
            novos = {tipo: [] for tipo in self.dados}
            colunas = []
            for tipo, nome in resultado.linhas:
                if tipo in novos:
                    novos[tipo].append(nome)
                elif tipo == "detalhes_coluna":
                    colunas.append(Coluna(**json.loads(nome)))
            self.dados = {tipo: list(dict.fromkeys(nomes)) for tipo, nomes in novos.items()}
            self.colunas = colunas
            self.cache_valores.clear()
        return resultado

    def sugestoes(self, comando):
        return list(dict.fromkeys(nome for tipo in CATALOGO[comando].metadados
                                  for nome in self.dados[tipo]))

    def valores_distintos(self, coluna):
        """Até 30 sugestões de uma amostra de 200 registros; nunca lê senhas."""
        origem = coluna.referencia or dict(zip(("esquema", "tabela", "nome"), coluna.chave))
        if coluna.sensivel or nome_sensivel(origem["nome"]):
            return []
        chave = tuple(origem[k] for k in ("esquema", "tabela", "nome"))
        if chave not in self.cache_valores:
            esquema, tabela, nome = map(identificador, chave)
            resultado = self.executor.executar(
                f"SELECT DISTINCT sugestao FROM (SELECT {nome}::text AS sugestao "
                f"FROM {esquema}.{tabela} WHERE {nome} IS NOT NULL LIMIT 200) AS amostra LIMIT 30")
            self.cache_valores[chave] = [] if resultado.erro else [linha[0] for linha in resultado.linhas]
        return self.cache_valores[chave]

    def fechar(self):
        self.executor.fechar()
