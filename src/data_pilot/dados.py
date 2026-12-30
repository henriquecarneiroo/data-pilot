"""Camada de dados do Data Pilot.

Responsabilidade única: ler o ``sales.csv`` bruto, limpar e entregar um
DataFrame confiável para as métricas. Nenhuma regra de negócio mora aqui.
"""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
CAMINHO_BRUTO = RAIZ / "data" / "sales.csv"
CAMINHO_LIMPO = RAIZ / "data" / "sales_clean.csv"

COLUNAS_TEXTO = ["pedido_id", "produto", "categoria", "cliente_id", "cidade", "canal", "status"]


def _sem_acento(texto: str) -> str:
    """Remove acentos para padronizar valores como 'concluído' -> 'concluido'."""
    return "".join(
        caractere
        for caractere in unicodedata.normalize("NFKD", texto)
        if not unicodedata.combining(caractere)
    )


def limpar_dados(df_bruto: pd.DataFrame) -> pd.DataFrame:
    """Limpa a base bruta e cria a coluna ``receita``.

    Passos, na ordem:
    1. padroniza nomes de colunas e tira espaços das bordas dos textos;
    2. padroniza o status (minúsculas, sem acento): ``concluido``/``cancelado``;
    3. converte a data e descarta linhas com data inválida;
    4. converte quantidade e preço para número (aceita vírgula decimal);
    5. remove duplicados (linha inteira e depois ``pedido_id`` repetido);
    6. cria ``receita = quantidade * preco_unitario``.
    """
    df = df_bruto.copy()
    df.columns = [str(coluna).strip() for coluna in df.columns]

    for coluna in COLUNAS_TEXTO:
        df[coluna] = df[coluna].astype(str).str.strip()

    df["status"] = df["status"].map(lambda valor: _sem_acento(valor).lower())

    df["data"] = pd.to_datetime(df["data"], errors="coerce")
    df = df.dropna(subset=["data"])

    for coluna in ["quantidade", "preco_unitario"]:
        df[coluna] = pd.to_numeric(
            df[coluna].astype(str).str.replace(",", ".", regex=False).str.strip(),
            errors="coerce",
        )
    df = df.dropna(subset=["quantidade", "preco_unitario"])
    df = df[(df["quantidade"] > 0) & (df["preco_unitario"] >= 0)]
    df["quantidade"] = df["quantidade"].astype(int)

    df = df.drop_duplicates()
    df = df.drop_duplicates(subset=["pedido_id"], keep="first")

    df["receita"] = (df["quantidade"] * df["preco_unitario"]).round(2)
    df["mes"] = df["data"].dt.to_period("M").astype(str)
    colunas = [
        "pedido_id", "data", "produto", "categoria", "cliente_id", "cidade",
        "canal", "quantidade", "preco_unitario", "status", "mes", "receita",
    ]
    return df[colunas].sort_values("data").reset_index(drop=True)


def preparar_arquivo(
    caminho_bruto: Path = CAMINHO_BRUTO,
    caminho_limpo: Path = CAMINHO_LIMPO,
) -> pd.DataFrame:
    """Lê o bruto, limpa e salva o limpo no padrão brasileiro.

    O arquivo limpo usa ``;`` como separador e vírgula como decimal, que é o
    formato que o Excel em português abre sem quebrar as colunas.
    """
    df_bruto = pd.read_csv(caminho_bruto, sep=",", dtype=str, keep_default_na=False)
    # dtype=str + keep_default_na=False: a limpeza decide o que é inválido,
    # em vez de o pandas transformar textos como "data-invalida" em NaN antes.
    df_limpo = limpar_dados(df_bruto)
    caminho_limpo.parent.mkdir(parents=True, exist_ok=True)
    df_limpo.to_csv(
        caminho_limpo,
        sep=";",
        decimal=",",
        index=False,
        date_format="%Y-%m-%d",
        encoding="utf-8",
    )
    return df_limpo


def carregar_dados() -> pd.DataFrame:
    """Carrega a base limpa do mesmo jeito que ela foi salva (``;`` e vírgula).

    Se o arquivo limpo ainda não existir, ele é gerado a partir do bruto.
    """
    if not CAMINHO_LIMPO.exists():
        preparar_arquivo()
    df = pd.read_csv(CAMINHO_LIMPO, sep=";", decimal=",", parse_dates=["data"])
    return df
