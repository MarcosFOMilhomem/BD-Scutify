"""Condição WHERE das pesquisas dos cadastros: campos vazios são ignorados e os demais se somam."""
import re
from datetime import date

from src.Operacoes.consulta_visual import ler_valor


def periodo(texto):
    """Dia, mês ou ano digitado -> (início, fim), com o fim fora do período."""
    partes = re.fullmatch(r"(?:(?:(\d{1,2})/)?(\d{1,2})/)?(\d{4})", texto)
    try:
        dia, mes, ano = (int(p) if p else None for p in partes.groups())
        inicio = date(ano, 1 if mes is None else mes, 1 if dia is None else dia)
        if dia:
            return inicio, date.fromordinal(inicio.toordinal() + 1)
        if mes:
            return inicio, date(ano + mes // 12, mes % 12 + 1, 1)
        return inicio, date(ano + 1, 1, 1)
    except (AttributeError, ValueError, OverflowError):
        raise ValueError(f"Data inválida: {texto}\nUse 20/01/2016, 01/2016 ou 2016.") from None


def condicao_pesquisa(valores):
    """Recebe (coluna, tipo, valor); as colunas vêm do código e os valores vão como parâmetros."""
    condicoes, parametros = [], []
    for coluna, tipo, valor in valores:
        texto = str(valor).strip()
        if not texto:
            continue
        if tipo == "exato":
            condicoes.append(f"{coluna} = %s")
            parametros.append(valor)
        elif tipo == "data":
            condicoes.append(f"{coluna} >= %s AND {coluna} < %s")
            parametros.extend(periodo(texto))
        elif tipo in ("numero", "duracao"):
            numero = ler_valor(tipo, texto)
            if numero is None or not numero.lstrip("-").isdigit():
                exemplo = "segundos (210) ou minutos (3:30)" if tipo == "duracao" else "um número inteiro"
                raise ValueError(f"Valor inválido: {texto}\nUse {exemplo}.")
            condicoes.append(f"{coluna} = %s")
            parametros.append(int(numero))
        else:
            # % e _ digitados são procurados como texto comum.
            condicoes.append(f"{coluna} ILIKE %s ESCAPE '!'")
            parametros.append("%" + re.sub(r"([!%_])", r"!\1", texto) + "%")
    if not condicoes:
        raise ValueError("Preencha pelo menos um campo para pesquisar!")
    return " AND ".join(condicoes), tuple(parametros)
