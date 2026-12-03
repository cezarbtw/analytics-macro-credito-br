{{
    config(
        materialized='incremental',
        unique_key='calendar_key',
        incremental_strategy='delete+insert'
    )
}}

SELECT
    c.calendar_key,
    m.competence_month,
    m.month_seq,
    m.selic_meta_avg_pct,
    m.selic_meta_eom_pct,
    m.ipca_mensal_pct,
    m.ipca_12m_pct,
    m.juro_real_ex_post_pct,
    m.usd_ptax_avg_brl,
    m.usd_ptax_eom_brl,
    m.credito_saldo_total_mi,
    m.credito_saldo_pj_mi,
    m.credito_saldo_pf_mi,
    m.credito_total_yoy_pct,
    m.credito_pj_yoy_pct,
    m.credito_pf_yoy_pct,
    m.credito_pf_share_pct,
    m.inadimplencia_total_pct,
    m.inadimplencia_pj_pct,
    m.inadimplencia_pf_pct,
    m.spread_inadimplencia_pf_pj_pp,
    m.inadimplencia_pf_yoy_pp,
    m.endividamento_familias_pct,
    m.endividamento_familias_yoy_pp,
    m.selic_lag_3m_pct,
    m.selic_lag_6m_pct,
    m.selic_lag_9m_pct,
    m.selic_lag_12m_pct,
    m.juro_real_lag_6m_pct,
    m.juro_real_lag_12m_pct,
    m.regime_monetario
FROM {{ ref('int_macro_credit_enriched') }} AS m
INNER JOIN {{ ref('dim_calendar') }} AS c
    ON m.competence_month = c.competence_month
{% if is_incremental() %}
-- Reprocessa os ultimos 3 meses para absorver revisoes retrospectivas do BCB com idempotencia
WHERE m.competence_month >= (
    SELECT CAST(MAX(competence_month) - INTERVAL '3 months' AS DATE)
    FROM {{ this }}
)
{% endif %}
ORDER BY m.competence_month
