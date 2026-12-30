from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from data_pilot import metricas  # noqa: E402
from data_pilot.dados import limpar_dados  # noqa: E402
from data_pilot.ferramentas import executar_ferramenta  # noqa: E402


@pytest.fixture()
def df() -> pd.DataFrame:
    bruto = pd.DataFrame(
        [
            # pedido_id, data, produto, categoria, cliente, cidade, canal, qtd, preço, status
            ["PED-1", "2025-01-10", "Mouse", "Acessórios", "CLI-1", "Recife", "site", "2", "50.00", "CONCLUIDO"],
            ["PED-2", "2025-01-20", "Teclado", "Acessórios", "CLI-1", "Recife", "site", "1", "100.00", " concluido "],
            ["PED-3", "2025-02-05", "Notebook", "Eletrônicos", "CLI-2", "São Paulo", "aplicativo", "1", "1000.00", "Concluído"],
            ["PED-4", "2025-02-15", "Notebook", "Eletrônicos", "CLI-3", "São Paulo", "site", "1", "1000.00", "Cancelado"],
            ["PED-5", "data-invalida", "Mouse", "Acessórios", "CLI-4", "Recife", "site", "1", "50.00", "concluido"],
            ["PED-1", "2025-01-10", "Mouse", "Acessórios", "CLI-1", "Recife", "site", "2", "50.00", "CONCLUIDO"],
        ],
        columns=[
            "pedido_id", "data", "produto", "categoria", "cliente_id",
            "cidade", "canal", "quantidade", "preco_unitario", "status",
        ],
    )
    return limpar_dados(bruto)


def test_limpeza_remove_invalida_e_duplicado(df):
    assert len(df) == 4  # data inválida e duplicado saíram
    assert set(df["status"]) == {"concluido", "cancelado"}
    assert df.loc[df["pedido_id"] == "PED-1", "receita"].iloc[0] == 100.00


def test_metricas_sobre_concluidos(df):
    assert metricas.receita_total(df) == 1200.00
    assert metricas.total_pedidos(df) == 3
    assert metricas.ticket_medio(df) == 400.00
    assert metricas.clientes_unicos(df) == 2
    assert metricas.receita_media_por_cliente(df) == 600.00
    assert metricas.taxa_cancelamento(df) == 25.00


def test_filtro_por_categoria(df):
    assert metricas.receita_total(df, "Acessórios") == 200.00
    assert metricas.receita_total(df, "acessórios") == 200.00
    assert metricas.total_pedidos(df, "Eletrônicos") == 1


def test_receita_por_mes_e_periodo(df):
    meses = metricas.receita_por_mes(df)
    assert meses == [
        {"mes": "2025-01", "receita": 200.00, "pedidos": 2},
        {"mes": "2025-02", "receita": 1000.00, "pedidos": 1},
    ]
    periodo = metricas.receita_por_periodo(df, "2025-01-01", "2025-01-31")
    assert periodo["receita"] == 200.00
    assert periodo["pedidos"] == 2


def test_top_cidades(df):
    ranking = metricas.top_cidades(df, limite=2)
    assert ranking[0] == {"cidade": "São Paulo", "receita": 1000.00, "pedidos": 1}
    assert ranking[1]["cidade"] == "Recife"


def test_ferramentas(df):
    resultado = executar_ferramenta("receita_total", '{"categoria": "Eletrônicos"}', df)
    assert resultado["valor"] == 1000.00
    assert resultado["valor_formatado"] == "R$ 1.000,00"

    erro = executar_ferramenta("receita_total", {"categoria": "Brinquedos"}, df)
    assert "erro" in erro
    assert "Acessórios" in erro["categorias_disponiveis"]

    desconhecida = executar_ferramenta("prever_futuro", {}, df)
    assert "erro" in desconhecida
