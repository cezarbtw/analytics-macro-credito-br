from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

import duckdb

from src.config import DATA_DIR, DBT_DIR, DUCKDB_PATH, GOLD_DIR
from src.extract_bronze import run_extraction

GOLD_TABLES = (
    "dim_calendar",
    "dim_region",
    "dim_indicator",
    "fct_macro_credit_monthly",
    "fct_regional_inflation_monthly",
    "fct_ipca_grupos_brasil_monthly",
    "mart_monetary_regime_cycles",
    "mart_monetary_transmission_sql",
    "mart_macro_anomalies_sql",
    "mart_inflation_hierarchy_rollup",
    "mart_regime_scd2_asof_sql",
)


def run_dbt_build(dbt_dir: Path = DBT_DIR, data_dir: Path = DATA_DIR) -> None:
    """Executa dbt deps (se aplicavel) e dbt build apontando para DuckDB no diretorio de dados."""
    dbt_exe = Path(sys.executable).parent / ("dbt.exe" if os.name == "nt" else "dbt")
    dbt_cmd = str(dbt_exe) if dbt_exe.exists() else "dbt"

    env = os.environ.copy()
    env["DBT_DATA_DIR"] = data_dir.resolve().as_posix()

    cmd = [
        dbt_cmd,
        "build",
        "--project-dir",
        str(dbt_dir),
        "--profiles-dir",
        str(dbt_dir),
    ]
    result = subprocess.run(cmd, env=env, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"dbt build falhou com codigo {result.returncode}")


def export_gold_parquets(
    duckdb_path: Path = DUCKDB_PATH,
    gold_dir: Path = GOLD_DIR,
) -> dict[str, int]:
    """Exporta todas as tabelas Star Schema Gold do DuckDB para arquivos Parquet."""
    gold_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(duckdb_path), read_only=True)
    counts: dict[str, int] = {}
    try:
        for table in GOLD_TABLES:
            out_path = (gold_dir / f"{table}.parquet").resolve().as_posix()
            con.execute(f"COPY gold.{table} TO '{out_path}' (FORMAT PARQUET)")
            row_count = con.execute(f"SELECT COUNT(*) FROM gold.{table}").fetchone()[0]
            counts[table] = int(row_count)
    finally:
        con.close()
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Orquestra Bronze (BCB/IBGE) -> dbt build (Silver/Gold DuckDB) -> Gold Parquet."
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Usa arquivos Bronze ja persistidos sem chamar APIs externas.",
    )
    args = parser.parse_args(argv)

    run_extraction(offline=args.offline)
    run_dbt_build()
    counts = export_gold_parquets()
    for table, rows in counts.items():
        print(f"[GOLD OK] {table}.parquet: {rows} linhas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
