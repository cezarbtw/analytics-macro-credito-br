import shutil

import duckdb
import pandas as pd

from src.config import BRONZE_DIR, DUCKDB_PATH, GOLD_DIR, PROJECT_ROOT
from src.generate_analytics import compute_cross_lag_table, run_charts
from src.run_pipeline import GOLD_TABLES, run_dbt_build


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


def test_sql_ols_lags_reconcile_with_python_scipy() -> None:
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        macro = con.execute(
            "SELECT * FROM gold.fct_macro_credit_monthly ORDER BY competence_month"
        ).fetchdf()
        sql_lags = con.execute(
            "SELECT * FROM gold.mart_monetary_transmission_sql ORDER BY lag_months"
        ).fetchdf()
        anomalies = con.execute(
            "SELECT * FROM gold.mart_macro_anomalies_sql ORDER BY competence_month"
        ).fetchdf()
    finally:
        con.close()

    py_lags = compute_cross_lag_table(macro, max_lag=18)
    merged = sql_lags.merge(py_lags, on="lag_months", suffixes=("_sql", "_py"))

    assert len(merged) == 19
    assert (merged["n_obs_sql"] == merged["n_obs_py"]).all()
    assert (merged["corr_pearson"] - merged["pearson_r"]).abs().max() < 1e-5
    assert (merged["corr_spearman"] - merged["spearman_rho"]).abs().max() < 1e-5

    sql_peak_spearman = int(sql_lags.loc[sql_lags["is_peak_spearman_lag"], "lag_months"].iloc[0])
    py_peak_spearman = int(py_lags.loc[py_lags["spearman_rho"].idxmax(), "lag_months"])
    assert sql_peak_spearman == py_peak_spearman

    assert len(anomalies) == len(macro)
    assert int(anomalies["is_any_anomaly"].sum()) >= 5


def test_inflation_hierarchy_grouping_sets_and_quartiles() -> None:
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        hierarchy = con.execute(
            "SELECT * FROM gold.mart_inflation_hierarchy_rollup ORDER BY hierarchy_id"
        ).fetchdf()
        monthly_q = con.execute(
            """
            SELECT
                MIN(monthly_inflation_quartile) AS min_q,
                MAX(monthly_inflation_quartile) AS max_q,
                MIN(monthly_inflation_percent_rank) AS min_pr,
                MAX(monthly_inflation_percent_rank) AS max_pr
            FROM gold.fct_regional_inflation_monthly
            """
        ).fetchone()
    finally:
        con.close()

    levels = set(hierarchy["aggregation_level"].unique())
    assert levels == {"RM", "Macrorregiao", "Brasil (Media RMs)", "Total Geral"}
    sums_by_level = hierarchy.groupby("aggregation_level")["series_count"].sum().to_dict()
    assert all(val == 40 for val in sums_by_level.values())
    assert set(hierarchy["inflation_quartile"].unique()).issubset({1, 2, 3, 4})
    assert monthly_q == (1, 4, 0.0, 1.0)


def test_incremental_idempotency_and_scd2_snapshot(tmp_path) -> None:
    tmp_data = tmp_path / "data"
    shutil.copytree(BRONZE_DIR, tmp_data / "bronze")

    # 1a execucao (carga inicial completa) e 2a execucao (incremental lookback 3M)
    run_dbt_build(data_dir=tmp_data)
    run_dbt_build(data_dir=tmp_data)

    tmp_duckdb = tmp_data / "lakehouse.duckdb"
    con = duckdb.connect(str(tmp_duckdb), read_only=True)
    try:
        fact_rows, distinct_keys = con.execute(
            "SELECT COUNT(*), COUNT(DISTINCT calendar_key) FROM gold.fct_macro_credit_monthly"
        ).fetchone()
        snap_rows, snap_active = con.execute(
            """
            SELECT
                COUNT(*),
                SUM(CASE WHEN dbt_valid_to IS NULL THEN 1 ELSE 0 END)
            FROM snapshots.snap_indicator_catalog
            """
        ).fetchone()
        asof_rows, asof_bad = con.execute(
            """
            SELECT
                COUNT(*),
                SUM(CASE WHEN competence_month < valid_from OR competence_month > valid_to THEN 1 ELSE 0 END)
            FROM gold.mart_regime_scd2_asof_sql
            """
        ).fetchone()
    finally:
        con.close()

    assert fact_rows == distinct_keys >= 90
    assert snap_rows == 12
    assert snap_active == 12
    assert asof_rows == 600
    assert asof_bad == 0


def test_sql_showcase_queries_execute_cleanly(monkeypatch) -> None:
    sql_path = PROJECT_ROOT / "docs" / "sql" / "analises_avancadas.sql"
    assert sql_path.exists()

    raw_sql = sql_path.read_text(encoding="utf-8")
    statements = [stmt.strip() for stmt in raw_sql.split(";") if stmt.strip()]
    assert len(statements) == 7

    monkeypatch.chdir(PROJECT_ROOT)
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        for idx, stmt in enumerate(statements, start=1):
            rows = con.execute(stmt).fetchall()
            assert len(rows) > 0, f"Query {idx} da vitrine SQL retornou vazio"
    finally:
        con.close()
