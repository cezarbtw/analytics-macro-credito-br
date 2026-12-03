-- Varredura dinamica de defasagens (0..18 meses) entre Selic(t - k) e Inadimplencia PF(t)
-- utilizando funcoes estatisticas nativas SQL (CORR, COVAR_SAMP, REGR_*, QUALIFY) e
-- correlacao de Spearman por postos medios ajustados para empates em SQL puro.
WITH lag_grid AS (
    SELECT UNNEST(GENERATE_SERIES(0, 18)) AS lag_months
),
paired AS (
    SELECT
        g.lag_months,
        cur.competence_month,
        cur.inadimplencia_pf_pct AS y_inad_pf,
        prev.selic_meta_eom_pct AS x_selic_lag
    FROM lag_grid AS g
    CROSS JOIN {{ ref('fct_macro_credit_monthly') }} AS cur
    INNER JOIN {{ ref('fct_macro_credit_monthly') }} AS prev
        ON prev.competence_month = CAST(
            cur.competence_month - (g.lag_months * INTERVAL '1 month')
            AS DATE
        )
    WHERE prev.selic_meta_eom_pct IS NOT NULL
      AND cur.inadimplencia_pf_pct IS NOT NULL
),
ranked_for_spearman AS (
    SELECT
        lag_months,
        y_inad_pf,
        x_selic_lag,
        (
            RANK() OVER (PARTITION BY lag_months ORDER BY x_selic_lag)
            + (COUNT(*) OVER (PARTITION BY lag_months, x_selic_lag) - 1) / 2.0
        ) AS rank_x,
        (
            RANK() OVER (PARTITION BY lag_months ORDER BY y_inad_pf)
            + (COUNT(*) OVER (PARTITION BY lag_months, y_inad_pf) - 1) / 2.0
        ) AS rank_y
    FROM paired
),
ols_stats AS (
    SELECT
        CAST(lag_months AS INTEGER) AS lag_months,
        CAST(COUNT(*) AS INTEGER) AS n_obs,
        ROUND(CORR(y_inad_pf, x_selic_lag), 6) AS corr_pearson,
        ROUND(CORR(rank_y, rank_x), 6) AS corr_spearman,
        ROUND(COVAR_SAMP(y_inad_pf, x_selic_lag), 6) AS covar_samp,
        ROUND(REGR_SLOPE(y_inad_pf, x_selic_lag), 6) AS regr_slope_pp_per_selic,
        ROUND(REGR_INTERCEPT(y_inad_pf, x_selic_lag), 6) AS regr_intercept_pct,
        ROUND(REGR_R2(y_inad_pf, x_selic_lag), 6) AS regr_r2,
        ROUND(AVG(x_selic_lag), 2) AS selic_lag_mean_pct,
        ROUND(AVG(y_inad_pf), 2) AS inadimplencia_pf_mean_pct
    FROM ranked_for_spearman
    GROUP BY lag_months
),
peak_pearson AS (
    SELECT lag_months AS peak_pearson_lag
    FROM ols_stats
    QUALIFY ROW_NUMBER() OVER (ORDER BY ABS(corr_pearson) DESC, lag_months ASC) = 1
),
peak_spearman AS (
    SELECT lag_months AS peak_spearman_lag
    FROM ols_stats
    QUALIFY ROW_NUMBER() OVER (ORDER BY ABS(corr_spearman) DESC, lag_months ASC) = 1
)
SELECT
    o.lag_months,
    o.n_obs,
    o.corr_pearson,
    o.corr_spearman,
    o.covar_samp,
    o.regr_slope_pp_per_selic,
    o.regr_intercept_pct,
    o.regr_r2,
    o.selic_lag_mean_pct,
    o.inadimplencia_pf_mean_pct,
    CAST(ROW_NUMBER() OVER (ORDER BY ABS(o.corr_pearson) DESC, o.lag_months ASC) AS INTEGER) AS rank_abs_pearson,
    CAST(ROW_NUMBER() OVER (ORDER BY ABS(o.corr_spearman) DESC, o.lag_months ASC) AS INTEGER) AS rank_abs_spearman,
    (o.lag_months = pp.peak_pearson_lag) AS is_peak_pearson_lag,
    (o.lag_months = ps.peak_spearman_lag) AS is_peak_spearman_lag
FROM ols_stats AS o
CROSS JOIN peak_pearson AS pp
CROSS JOIN peak_spearman AS ps
ORDER BY o.lag_months
