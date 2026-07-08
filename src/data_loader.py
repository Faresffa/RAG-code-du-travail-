"""Chargement des chunks du Code du travail (export LEGI + embeddings bge-m3)."""

import sys
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_PARQUET = DATA_DIR / "legi_code_du_travail_part_0.parquet"


def read_chunks(
    parquet_path: str | Path = DEFAULT_PARQUET,
    status: str | list[str] | None = None,
    columns: list[str] | None = None,
) -> pd.DataFrame:
    """Charge les chunks depuis le fichier parquet.

    Args:
        parquet_path: chemin vers le fichier parquet.
        status: filtre optionnel sur la colonne `status` (ex: "VIGUEUR"
            ou ["VIGUEUR", "VIGUEUR_DIFF"]). Par défaut, aucun filtre.
        columns: sous-ensemble de colonnes à charger. Par défaut, toutes.

    Returns:
        Un DataFrame avec une ligne par chunk.
    """
    df = pd.read_parquet(parquet_path, columns=columns)

    if status is not None:
        statuses = [status] if isinstance(status, str) else status
        df = df[df["status"].isin(statuses)]

    return df.reset_index(drop=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    df = read_chunks()
    for _, row in df.head(10).iterrows():
        print(f"--- {row['number']} ({row['status']}) ---")
        print(row["text"])
        print()
