"""Gera o ``data/sales_clean.csv`` a partir do ``data/sales.csv`` bruto.

Uso: ``python scripts/preparar_dados.py``
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from data_pilot.dados import CAMINHO_BRUTO, CAMINHO_LIMPO, preparar_arquivo  # noqa: E402


def main() -> None:
    df = preparar_arquivo()
    print(f"Lido:  {CAMINHO_BRUTO}")
    print(f"Salvo: {CAMINHO_LIMPO} (separador ';', decimal ',')")
    print(f"Linhas na base limpa: {len(df)}")
    print(f"Período: {df['data'].min():%Y-%m-%d} a {df['data'].max():%Y-%m-%d}")
    print("Status:", df["status"].value_counts().to_dict())


if __name__ == "__main__":
    main()
