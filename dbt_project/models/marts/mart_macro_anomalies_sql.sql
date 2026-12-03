-- Deteccao de anomalias mensais por Z-Score movel de 24 meses em SQL puro
-- para variacao mensal do IPCA e inadimplencia Pessoa Fisica (>90 dias).
WITH rolling_24m AS (
    SELECT
        calendar_key,
        competence_month,
        month_seq,
        ipca_mensal_pct,
        inadimplencia_pf_pct,
        regime_monetario,
        AVG(ipca_mensal_pct) OVER (
            ORDER BY competence_month
            ROWS BETWEEN 23 PRECEDING AND CURRENT ROW
        ) AS ipca_ma_24m_raw,
        STDDEV_SAMP(ipca_mensal_pct) OVER (
            ORDER BY competence_month
            ROWS BETWEEN 23 PRECEDING AND CURRENT ROW
        ) AS ipca_sd_24m_raw,
        AVG(inadimplencia_pf_pct) OVER (
            ORDER BY competence_month
            ROWS BETWEEN 23 PRECEDING AND CURRENT ROW
        ) AS inad_pf_ma_24m_raw,
        STDDEV_SAMP(inadimplencia_pf_pct) OVER (
            ORDER BY competence_month
            ROWS BETWEEN 23 PRECEDING AND CURRENT ROW
        ) AS inad_pf_sd_24m_raw
    FROM {{ ref('fct_macro_credit_monthly') }}
),
zscores AS (
    SELECT
        calendar_key,
        competence_month,
        month_seq,
        regime_monetario,
        ipca_mensal_pct,
        CASE WHEN month_seq >= 24 THEN ROUND(ipca_ma_24m_raw, 3) END AS ipca_ma_24m_pct,
        CASE WHEN month_seq >= 24 THEN ROUND(ipca_sd_24m_raw, 3) END AS ipca_sd_24m_pp,
        CASE
            WHEN month_seq >= 24 THEN
                ROUND((ipca_mensal_pct - ipca_ma_24m_raw) / NULLIF(ipca_sd_24m_raw, 0), 3)
        END AS zscore_ipca_24m,
        inadimplencia_pf_pct,
        CASE WHEN month_seq >= 24 THEN ROUND(inad_pf_ma_24m_raw, 3) END AS inad_pf_ma_24m_pct,
        CASE WHEN month_seq >= 24 THEN ROUND(inad_pf_sd_24m_raw, 3) END AS inad_pf_sd_24m_pp,
        CASE
            WHEN month_seq >= 24 THEN
                ROUND((inadimplencia_pf_pct - inad_pf_ma_24m_raw) / NULLIF(inad_pf_sd_24m_raw, 0), 3)
        END AS zscore_inad_pf_24m
    FROM rolling_24m
)
SELECT
    calendar_key,
    competence_month,
    regime_monetario,
    ipca_mensal_pct,
    ipca_ma_24m_pct,
    ipca_sd_24m_pp,
    zscore_ipca_24m,
    inadimplencia_pf_pct,
    inad_pf_ma_24m_pct,
    inad_pf_sd_24m_pp,
    zscore_inad_pf_24m,
    COALESCE(ABS(zscore_ipca_24m) >= 2.0, FALSE) AS is_ipca_anomaly,
    COALESCE(ABS(zscore_inad_pf_24m) >= 2.0, FALSE) AS is_inad_pf_anomaly,
    (
        COALESCE(ABS(zscore_ipca_24m) >= 2.0, FALSE)
        OR COALESCE(ABS(zscore_inad_pf_24m) >= 2.0, FALSE)
    ) AS is_any_anomaly,
    CASE
        WHEN COALESCE(ABS(zscore_ipca_24m) >= 2.0, FALSE)
             AND COALESCE(ABS(zscore_inad_pf_24m) >= 2.0, FALSE)
            THEN 'Choque Duplo'
        WHEN COALESCE(ABS(zscore_ipca_24m) >= 2.0, FALSE)
            THEN 'Choque IPCA'
        WHEN COALESCE(ABS(zscore_inad_pf_24m) >= 2.0, FALSE)
            THEN 'Choque Inadimplencia PF'
        ELSE 'Normal'
    END AS anomaly_classification
FROM zscores
ORDER BY competence_month
