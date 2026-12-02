import duckdb
import pandas as pd

from src.config import DUCKDB_PATH, GOLD_DIR
from src.generate_analytics import compute_cross_lag_table, run_charts
from src.run_pipeline import GOLD_TABLES


def test_gold_parquets_exist_and_are_non_empty() -> None:
    for table in GOLD_TABLES:
        path = GOLD_DIR / f"{table}.parquet"
        assert path.exists(), f"Gold Parquet ausente: {path}"
        df = pd.read_parquet(path)
        assert not df.empty, f"Gold Parquet vazio: {path}"


def test_star_schema_integrity_in_duckdb() -> None:
    assert DUCKDB_PATH.exists(), f"Banco DuckDB nao encontrado: {DUCKDB_PATH}"
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        uf_count = con.execute("SELECT COUNT(*) FROM gold.dim_region").fetchone()[0]
        assert uf_count == 27

        rm_monitored = con.execute(
            "SELECT COUNT(*) FROM gold.dim_region WHERE is_ipca_rm_monitored"
        ).fetchone()[0]
        assert rm_monitored == 10

        macro_rows = con.execute("SELECT COUNT(*) FROM gold.fct_macro_credit_monthly").fetchone()[0]
        assert macro_rows >= 90

        orphan_keys = con.execute(
            """
            SELECT COUNT(*)
            FROM gold.fct_macro_credit_monthly f
            LEFT JOIN gold.dim_calendar c ON f.calendar_key = c.calendar_key
            WHERE c.calendar_key IS NULL
            """
        ).fetchone()[0]
        assert orphan_keys == 0

        reconciled_diff = con.execute(
            """
            SELECT MAX(ABS(credito_saldo_total_mi - (credito_saldo_pj_mi + credito_saldo_pf_mi)))
            FROM gold.fct_macro_credit_monthly
            """
        ).fetchone()[0]
        assert reconciled_diff <= 5.0
    finally:
        con.close()


def test_cross_lag_and_chart_generation(tmp_path) -> None:
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        macro = con.execute("SELECT * FROM gold.fct_macro_credit_monthly ORDER BY competence_month").fetchdf()
    finally:
        con.close()

    lags = compute_cross_lag_table(macro, max_lag=12)
    assert len(lags) == 13
    peak_lag = int(lags.loc[lags["spearman_rho"].idxmax(), "lag_months"])
    assert 3 <= peak_lag <= 8
    assert lags["spearman_rho"].max() > 0.8

    outputs = run_charts(
        duckdb_path=DUCKDB_PATH,
        charts_dir=tmp_path / "charts",
        docs_dir=tmp_path / "docs",
    )
    for out_path in outputs.values():
        assert out_path.exists()
        assert out_path.stat().st_size > 1000


def test_monetary_regime_cycles_gaps_and_islands() -> None:
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        cycles = con.execute(
            "SELECT * FROM gold.mart_monetary_regime_cycles ORDER BY cycle_id"
        ).fetchdf()
        fact_count = con.execute(
            "SELECT COUNT(*) FROM gold.fct_macro_credit_monthly"
        ).fetchone()[0]
    finally:
        con.close()

    assert len(cycles) >= 3
    assert int(cycles["duration_months"].sum()) == int(fact_count)
    assert cycles["cycle_id"].tolist() == list(range(1, len(cycles) + 1))
    assert int(cycles["is_current_cycle"].sum()) == 1
    assert (cycles["start_month"] <= cycles["end_month"]).all()
    assert cycles["inadimplencia_pf_peak_pct"].notna().all()
