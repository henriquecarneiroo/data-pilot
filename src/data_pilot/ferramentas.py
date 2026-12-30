"""Ferramentas que o modelo de linguagem pode chamar.

Cada ferramenta é uma função de ``metricas.py`` descrita com nome, descrição
e parâmetros. A descrição é o que o modelo lê para decidir qual ferramenta
chamar, então ela diz **quando usar** e **quando não confundir** com outra
parecida. O modelo nunca calcula: ele escolhe a ferramenta, o Python executa
e devolve o número pronto.
"""

from __future__ import annotations

import json

import pandas as pd

from data_pilot import metricas

_PARAM_CATEGORIA = {
    "type": "string",
    "description": (
        "Categoria opcional para filtrar, exatamente como aparece na base "
        "(ex.: 'Eletrônicos', 'Móveis'). Omita para considerar todas."
    ),
}


def _ferramenta(nome: str, descricao: str, propriedades: dict, obrigatorios: list[str]) -> dict:
    return {
        "type": "function",
        "function": {
            "name": nome,
            "description": descricao,
            "parameters": {
                "type": "object",
                "properties": propriedades,
                "required": obrigatorios,
            },
        },
    }


FERRAMENTAS: list[dict] = [
    _ferramenta(
        "receita_total",
        "Receita total (faturamento) dos pedidos concluídos, no geral ou de uma "
        "categoria. Use para 'quanto vendemos/faturamos'. Não use para média por "
        "pedido (ticket_medio) nem por cliente (receita_media_por_cliente).",
        {"categoria": _PARAM_CATEGORIA},
        [],
    ),
    _ferramenta(
        "total_pedidos",
        "Quantidade de pedidos concluídos, no geral ou de uma categoria. "
        "Use para 'quantos pedidos/vendas tivemos'.",
        {"categoria": _PARAM_CATEGORIA},
        [],
    ),
    _ferramenta(
        "ticket_medio",
        "Ticket médio: receita dividida pelo número de pedidos concluídos. "
        "Use para 'qual o valor médio de cada pedido/compra'.",
        {"categoria": _PARAM_CATEGORIA},
        [],
    ),
    _ferramenta(
        "clientes_unicos",
        "Quantidade de clientes distintos que concluíram pedidos. "
        "Use para 'quantos clientes compraram'.",
        {"categoria": _PARAM_CATEGORIA},
        [],
    ),
    _ferramenta(
        "taxa_cancelamento",
        "Percentual de pedidos cancelados sobre o total de pedidos. "
        "Use para 'qual a taxa/percentual de cancelamento'.",
        {"categoria": _PARAM_CATEGORIA},
        [],
    ),
    _ferramenta(
        "receita_por_mes",
        "Receita e pedidos concluídos agrupados por mês. Use para evolução "
        "mensal, melhor/pior mês ou comparação entre meses do ano inteiro. "
        "Para um intervalo de datas específico, use receita_por_periodo.",
        {"categoria": _PARAM_CATEGORIA},
        [],
    ),
    _ferramenta(
        "receita_media_por_cliente",
        "Receita média por cliente: receita concluída dividida pelos clientes "
        "únicos. Use para 'quanto cada cliente gasta/vale em média no período'. "
        "É diferente do ticket médio, que é por pedido.",
        {"categoria": _PARAM_CATEGORIA},
        [],
    ),
    _ferramenta(
        "top_cidades",
        "Ranking das cidades com maior receita concluída. Use para 'quais "
        "cidades mais vendem' ou 'top cidades'. O limite padrão é 5.",
        {
            "limite": {
                "type": "integer",
                "description": "Quantas cidades retornar (1 a 12). Padrão: 5.",
            },
            "categoria": _PARAM_CATEGORIA,
        },
        [],
    ),
    _ferramenta(
        "receita_por_categoria",
        "Receita concluída agrupada por categoria, da maior para a menor. "
        "Use para 'qual categoria vende mais' ou comparar categorias.",
        {},
        [],
    ),
    _ferramenta(
        "receita_por_canal",
        "Receita concluída agrupada por canal de venda (site, aplicativo, "
        "marketplace, loja física). Use para 'qual canal vende mais'.",
        {"categoria": _PARAM_CATEGORIA},
        [],
    ),
    _ferramenta(
        "top_produtos",
        "Ranking dos produtos com maior receita concluída. Use para 'quais "
        "produtos mais vendem'. O limite padrão é 5.",
        {
            "limite": {
                "type": "integer",
                "description": "Quantos produtos retornar (1 a 14). Padrão: 5.",
            },
            "categoria": _PARAM_CATEGORIA,
        },
        [],
    ),
    _ferramenta(
        "receita_por_periodo",
        "Receita, pedidos e ticket médio dos pedidos concluídos entre duas "
        "datas, inclusive. Use quando a pergunta citar um período, um mês "
        "específico ou um intervalo (ex.: 'em março', 'de 01/06 a 30/06'). "
        "Converta o período citado para datas no formato AAAA-MM-DD; a base "
        "cobre o ano de 2025.",
        {
            "data_inicio": {
                "type": "string",
                "description": "Data inicial no formato AAAA-MM-DD.",
            },
            "data_fim": {
                "type": "string",
                "description": "Data final no formato AAAA-MM-DD.",
            },
            "categoria": _PARAM_CATEGORIA,
        },
        ["data_inicio", "data_fim"],
    ),
]


def formatar_brl(valor: float) -> str:
    """1234.5 -> 'R$ 1.234,50' (padrão brasileiro)."""
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def _resultado(metrica: str, valor, unidade: str, categoria: str | None) -> dict:
    resultado = {
        "metrica": metrica,
        "valor": valor,
        "unidade": unidade,
        "categoria": categoria or "todas",
        "base_calculo": "pedidos concluídos",
    }
    if unidade == "BRL":
        resultado["valor_formatado"] = formatar_brl(float(valor))
    elif unidade == "percentual":
        resultado["valor_formatado"] = f"{float(valor):.2f}%".replace(".", ",")
    return resultado


def executar_ferramenta(nome: str, argumentos, df: pd.DataFrame) -> dict:
    """Executa a ferramenta pedida pelo modelo e devolve um dict serializável.

    Erros de uso (categoria inexistente, data inválida) voltam como dict com
    a chave ``erro`` para o modelo se corrigir e tentar de novo, em vez de
    derrubar o chat.
    """
    if isinstance(argumentos, str):
        try:
            argumentos = json.loads(argumentos) if argumentos.strip() else {}
        except json.JSONDecodeError:
            return {"erro": f"Argumentos inválidos para a ferramenta {nome}."}
    argumentos = argumentos or {}
    categoria = argumentos.get("categoria")

    if categoria:
        disponiveis = sorted(df["categoria"].unique())
        if str(categoria).strip().lower() not in {c.lower() for c in disponiveis}:
            return {
                "erro": f"Categoria '{categoria}' não existe na base.",
                "categorias_disponiveis": disponiveis,
            }

    try:
        if nome == "receita_total":
            return _resultado(nome, metricas.receita_total(df, categoria), "BRL", categoria)
        if nome == "total_pedidos":
            return _resultado(nome, metricas.total_pedidos(df, categoria), "pedidos", categoria)
        if nome == "ticket_medio":
            return _resultado(nome, metricas.ticket_medio(df, categoria), "BRL", categoria)
        if nome == "clientes_unicos":
            return _resultado(nome, metricas.clientes_unicos(df, categoria), "clientes", categoria)
        if nome == "taxa_cancelamento":
            resultado = _resultado(
                nome, metricas.taxa_cancelamento(df, categoria), "percentual", categoria
            )
            resultado["base_calculo"] = "cancelados sobre o total de pedidos"
            return resultado
        if nome == "receita_por_mes":
            return {
                "metrica": nome,
                "categoria": categoria or "todas",
                "base_calculo": "pedidos concluídos",
                "meses": metricas.receita_por_mes(df, categoria),
            }
        if nome == "receita_media_por_cliente":
            return _resultado(
                nome, metricas.receita_media_por_cliente(df, categoria), "BRL", categoria
            )
        if nome == "top_cidades":
            return {
                "metrica": nome,
                "categoria": categoria or "todas",
                "base_calculo": "pedidos concluídos",
                "cidades": metricas.top_cidades(
                    df, limite=argumentos.get("limite", 5), categoria=categoria
                ),
            }
        if nome == "receita_por_categoria":
            return {
                "metrica": nome,
                "base_calculo": "pedidos concluídos",
                "categorias": metricas.receita_por_categoria(df),
            }
        if nome == "receita_por_canal":
            return {
                "metrica": nome,
                "categoria": categoria or "todas",
                "base_calculo": "pedidos concluídos",
                "canais": metricas.receita_por_canal(df, categoria),
            }
        if nome == "top_produtos":
            return {
                "metrica": nome,
                "categoria": categoria or "todas",
                "base_calculo": "pedidos concluídos",
                "produtos": metricas.top_produtos(
                    df, limite=argumentos.get("limite", 5), categoria=categoria
                ),
            }
        if nome == "receita_por_periodo":
            periodo = metricas.receita_por_periodo(
                df,
                data_inicio=argumentos["data_inicio"],
                data_fim=argumentos["data_fim"],
                categoria=categoria,
            )
            periodo.update(
                {
                    "metrica": nome,
                    "categoria": categoria or "todas",
                    "base_calculo": "pedidos concluídos",
                    "receita_formatada": formatar_brl(periodo["receita"]),
                }
            )
            return periodo
    except (KeyError, ValueError) as erro:
        return {"erro": str(erro)}

    return {"erro": f"Ferramenta desconhecida: {nome}."}
