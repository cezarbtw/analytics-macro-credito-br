WITH pivoted AS (
    SELECT
        competence_month,
        MAX(CASE WHEN series_code = 'selic_meta' THEN monthly_avg_value END) AS selic_meta_avg_pct,
        MAX(CASE WHEN series_code = 'selic_meta' THEN monthly_eom_value END) AS selic_meta_eom_pct,
        MAX(CASE WHEN series_code = 'ipca_mensal' THEN monthly_eom_value END) AS ipca_mensal_pct,
        MAX(CASE WHEN series_code = 'usd_ptax_venda' THEN monthly_avg_value END) AS usd_ptax_avg_brl,
        MAX(CASE WHEN series_code = 'usd_ptax_venda' THEN monthly_eom_value END) AS usd_ptax_eom_brl,
        MAX(CASE WHEN series_code = 'credito_saldo_total' THEN monthly_eom_value END) AS credito_saldo_total_mi,
        MAX(CASE WHEN series_code = 'credito_saldo_pj' THEN monthly_eom_value END) AS credito_saldo_pj_mi,
        MAX(CASE WHEN series_code = 'credito_saldo_pf' THEN monthly_eom_value END) AS credito_saldo_pf_mi,
        MAX(CASE WHEN series_code = 'inadimplencia_total' THEN monthly_eom_value END) AS inadimplencia_total_pct,
        MAX(CASE WHEN series_code = 'inadimplencia_pj' THEN monthly_eom_value END) AS inadimplencia_pj_pct,
        MAX(CASE WHEN series_code = 'inadimplencia_pf' THEN monthly_eom_value END) AS inadimplencia_pf_pct,
        MAX(CASE WHEN series_code = 'endividamento_familias' THEN monthly_eom_value END) AS endividamento_familias_pct
    FROM {{ ref('stg_bcb_monthly') }}
    GROUP BY competence_month
    -- Exclui meses futuros agendados apenas com Selic Copom sem fechamento macroeconomico
    HAVING MAX(CASE WHEN series_code = 'ipca_mensal' THEN monthly_eom_value END) IS NOT NULL
),
rolling_inflation AS (
    SELECT
        *,
        ROW_NUMBER() OVER (ORDER BY competence_month) AS month_seq,
        CASE
            WHEN ROW_NUMBER() OVER (ORDER BY competence_month) >= 12 THEN
                ROUND(
                    (
                        EXP(
                            SUM(LN(1.0 + ipca_mensal_pct / 100.0)) OVER (
                                ORDER BY competence_month
                                ROWS BETWEEN 11 PRECEDING AND CURRENT ROW
                            )
                        ) - 1.0
                    ) * 100.0,
                    2
                )
        END AS ipca_12m_pct
    FROM pivoted
),
rates_and_lags AS (
    SELECT
        *,
        CASE
            WHEN ipca_12m_pct IS NOT NULL THEN
                ROUND(
                    (
                        ((1.0 + selic_meta_eom_pct / 100.0) / (1.0 + ipca_12m_pct / 100.0)) - 1.0
                    ) * 100.0,
                    2
                )
        END AS juro_real_ex_post_pct,
        LAG(selic_meta_eom_pct, 3) OVER (ORDER BY competence_month) AS selic_lag_3m_pct,
        LAG(selic_meta_eom_pct, 6) OVER (ORDER BY competence_month) AS selic_lag_6m_pct,
        LAG(selic_meta_eom_pct, 9) OVER (ORDER BY competence_month) AS selic_lag_9m_pct,
        LAG(selic_meta_eom_pct, 12) OVER (ORDER BY competence_month) AS selic_lag_12m_pct,
        ROUND(
            ((credito_saldo_total_mi / NULLIF(LAG(credito_saldo_total_mi, 12) OVER (ORDER BY competence_month), 0)) - 1.0) * 100.0,
            2
        ) AS credito_total_yoy_pct,
        ROUND(
            ((credito_saldo_pj_mi / NULLIF(LAG(credito_saldo_pj_mi, 12) OVER (ORDER BY competence_month), 0)) - 1.0) * 100.0,
            2
        ) AS credito_pj_yoy_pct,
        ROUND(
            ((credito_saldo_pf_mi / NULLIF(LAG(credito_saldo_pf_mi, 12) OVER (ORDER BY competence_month), 0)) - 1.0) * 100.0,
            2
        ) AS credito_pf_yoy_pct,
        ROUND(
            (credito_saldo_pf_mi / NULLIF(credito_saldo_total_mi, 0)) * 100.0,
            2
        ) AS credito_pf_share_pct,
        ROUND(inadimplencia_pf_pct - inadimplencia_pj_pct, 2) AS spread_inadimplencia_pf_pj_pp,
        ROUND(
            inadimplencia_pf_pct - LAG(inadimplencia_pf_pct, 12) OVER (ORDER BY competence_month),
            2
        ) AS inadimplencia_pf_yoy_pp,
        ROUND(
            endividamento_familias_pct - LAG(endividamento_familias_pct, 12) OVER (ORDER BY competence_month),
            2
        ) AS endividamento_familias_yoy_pp,
        CASE
            WHEN selic_meta_eom_pct > 12.0 THEN 'Aperto (>12%)'
            WHEN selic_meta_eom_pct > 8.0 THEN 'Moderado (8%-12%)'
            ELSE 'Estimulo (<=8%)'
        END AS regime_monetario
    FROM rolling_inflation
)
SELECT
    *,
    LAG(juro_real_ex_post_pct, 6) OVER (ORDER BY competence_month) AS juro_real_lag_6m_pct,
    LAG(juro_real_ex_post_pct, 12) OVER (ORDER BY competence_month) AS juro_real_lag_12m_pct
FROM rates_and_lags
