"""Camada de métricas do Data Pilot.

Uma função por pergunta de negócio. É esta camada que o painel desenha e que
o chat chama como ferramenta: o Python calcula, a IA só explica.

Regra geral: receita, pedidos, ticket médio e clientes únicos consideram
apenas pedidos **concluídos**. A taxa de cancelamento é a exceção óbvia: ela
divide os cancelados pelo total de pedidos do recorte.
"""

from __future__ import annotations

import pandas as pd


def filtrar_categoria(df: pd.DataFrame, categoria: str | None = None) -> pd.DataFrame:
    """Recorta o DataFrame por categoria (``None``/``"todas"`` = base inteira)."""
    if not categoria or str(categoria).strip().lower() in {"todas", "todos", "geral"}:
        return df
    alvo = str(categoria).strip().lower()
    return df[df["categoria"].str.strip().str.lower() == alvo]


def _concluidos(df: pd.DataFrame, categoria: str | None = None) -> pd.DataFrame:
    recorte = filtrar_categoria(df, categoria)
    return recorte[recorte["status"] == "concluido"]


def receita_total(df: pd.DataFrame, categoria: str | None = None) -> float:
    """Soma da receita dos pedidos concluídos."""
    return round(float(_concluidos(df, categoria)["receita"].sum()), 2)


def total_pedidos(df: pd.DataFrame, categoria: str | None = None) -> int:
    """Quantidade de pedidos concluídos."""
    return int(_concluidos(df, categoria)["pedido_id"].nunique())


def ticket_medio(df: pd.DataFrame, categoria: str | None = None) -> float:
    """Receita por pedido concluído."""
    pedidos = total_pedidos(df, categoria)
    if pedidos == 0:
        return 0.0
    return round(receita_total(df, categoria) / pedidos, 2)


def clientes_unicos(df: pd.DataFrame, categoria: str | None = None) -> int:
    """Clientes distintos que concluíram pelo menos um pedido."""
    return int(_concluidos(df, categoria)["cliente_id"].nunique())


def taxa_cancelamento(df: pd.DataFrame, categoria: str | None = None) -> float:
    """Percentual de pedidos cancelados sobre o total do recorte (0 a 100)."""
    recorte = filtrar_categoria(df, categoria)
    if len(recorte) == 0:
        return 0.0
    cancelados = int((recorte["status"] == "cancelado").sum())
    return round(cancelados / len(recorte) * 100, 2)


def receita_por_mes(df: pd.DataFrame, categoria: str | None = None) -> list[dict]:
    """Receita e pedidos concluídos por mês, sem pular mês vazio."""
    concluidos = _concluidos(df, categoria).copy()
    if concluidos.empty:
        return []
    concluidos["mes"] = concluidos["data"].dt.to_period("M")
    agrupado = (
        concluidos.groupby("mes")
        .agg(receita=("receita", "sum"), pedidos=("pedido_id", "nunique"))
        .reindex(pd.period_range(concluidos["mes"].min(), concluidos["mes"].max(), freq="M"))
        .fillna(0)
    )
    return [
        {
            "mes": str(mes),
            "receita": round(float(linha["receita"]), 2),
            "pedidos": int(linha["pedidos"]),
        }
        for mes, linha in agrupado.iterrows()
    ]


def receita_media_por_cliente(df: pd.DataFrame, categoria: str | None = None) -> float:
    """Melhoria escolhida: receita concluída dividida pelos clientes únicos.

    Diferente do ticket médio (por pedido), esta métrica mostra quanto cada
    cliente vale no período inteiro, contando quem comprou mais de uma vez.
    """
    clientes = clientes_unicos(df, categoria)
    if clientes == 0:
        return 0.0
    return round(receita_total(df, categoria) / clientes, 2)


def top_cidades(
    df: pd.DataFrame, limite: int = 5, categoria: str | None = None
) -> list[dict]:
    """Melhoria escolhida: cidades com maior receita concluída."""
    concluidos = _concluidos(df, categoria)
    if concluidos.empty:
        return []
    limite = max(1, min(int(limite), 12))
    agrupado = (
        concluidos.groupby("cidade")
        .agg(receita=("receita", "sum"), pedidos=("pedido_id", "nunique"))
        .sort_values("receita", ascending=False)
        .head(limite)
    )
    return [
        {
            "cidade": cidade,
            "receita": round(float(linha["receita"]), 2),
            "pedidos": int(linha["pedidos"]),
        }
        for cidade, linha in agrupado.iterrows()
    ]


def receita_por_periodo(
    df: pd.DataFrame,
    data_inicio: str,
    data_fim: str,
    categoria: str | None = None,
) -> dict:
    """Melhoria escolhida: receita concluída entre duas datas (inclusive)."""
    inicio = pd.to_datetime(data_inicio, errors="coerce")
    fim = pd.to_datetime(data_fim, errors="coerce")
    if pd.isna(inicio) or pd.isna(fim):
        raise ValueError("Datas inválidas. Use o formato AAAA-MM-DD.")
    if inicio > fim:
        inicio, fim = fim, inicio
    concluidos = _concluidos(df, categoria)
    recorte = concluidos[(concluidos["data"] >= inicio) & (concluidos["data"] <= fim)]
    receita = round(float(recorte["receita"].sum()), 2)
    pedidos = int(recorte["pedido_id"].nunique())
    return {
        "data_inicio": inicio.strftime("%Y-%m-%d"),
        "data_fim": fim.strftime("%Y-%m-%d"),
        "receita": receita,
        "pedidos": pedidos,
        "ticket_medio": round(receita / pedidos, 2) if pedidos else 0.0,
    }


def _receita_por_grupo(df: pd.DataFrame, coluna: str, categoria: str | None = None) -> list[dict]:
    concluidos = _concluidos(df, categoria)
    if concluidos.empty:
        return []
    agrupado = (
        concluidos.groupby(coluna)
        .agg(receita=("receita", "sum"), pedidos=("pedido_id", "nunique"))
        .sort_values("receita", ascending=False)
    )
    return [
        {
            coluna: valor,
            "receita": round(float(linha["receita"]), 2),
            "pedidos": int(linha["pedidos"]),
        }
        for valor, linha in agrupado.iterrows()
    ]


def receita_por_categoria(df: pd.DataFrame) -> list[dict]:
    """Receita concluída de cada categoria, da maior para a menor."""
    return _receita_por_grupo(df, "categoria")


def receita_por_canal(df: pd.DataFrame, categoria: str | None = None) -> list[dict]:
    """Receita concluída de cada canal de venda (site, aplicativo...)."""
    return _receita_por_grupo(df, "canal", categoria)


def top_produtos(
    df: pd.DataFrame, limite: int = 5, categoria: str | None = None
) -> list[dict]:
    """Produtos com maior receita concluída."""
    return _receita_por_grupo(df, "produto", categoria)[: max(1, min(int(limite), 14))]


def resumo(df: pd.DataFrame, categoria: str | None = None) -> dict:
    """Todas as métricas dos cards do painel, de uma vez."""
    return {
        "receita_total": receita_total(df, categoria),
        "total_pedidos": total_pedidos(df, categoria),
        "ticket_medio": ticket_medio(df, categoria),
        "clientes_unicos": clientes_unicos(df, categoria),
        "taxa_cancelamento": taxa_cancelamento(df, categoria),
        "receita_media_por_cliente": receita_media_por_cliente(df, categoria),
    }
