-- Cruzamento temporal point-in-time usando DuckDB ASOF JOIN sobre janelas SCD Tipo 2
-- dos regimes monetarios historicos, enriquecendo o IPCA regional (Indice geral) com
-- a versao vigente de politica monetaria em cada mes sem duplicacao de registros.
WITH regime_scd2 AS (
    SELECT
        cycle_id AS regime_version_id,
        regime_monetario,
        start_month AS valid_from,
        CASE
            WHEN is_current_cycle THEN DATE '9999-12-31'
            ELSE end_month
        END AS valid_to,
        is_current_cycle AS is_current_version,
        duration_months AS regime_duration_months
    FROM {{ ref('mart_monetary_regime_cycles') }}
)
SELECT
    r.calendar_key,
    r.competence_month,
    r.uf_code,
    r.uf_sigla,
    r.region_name,
    r.rm_code,
    r.rm_name,
    r.ipca_mensal_pct,
    r.ipca_rm_12m_pct,
    r.spread_vs_brasil_12m_pp,
    scd.regime_version_id,
    scd.regime_monetario,
    scd.valid_from,
    scd.valid_to,
    scd.is_current_version,
    scd.regime_duration_months
FROM {{ ref('fct_regional_inflation_monthly') }} AS r
ASOF LEFT JOIN regime_scd2 AS scd
    ON r.competence_month >= scd.valid_from
WHERE r.category_code = '7169'
ORDER BY r.competence_month, r.rm_code
