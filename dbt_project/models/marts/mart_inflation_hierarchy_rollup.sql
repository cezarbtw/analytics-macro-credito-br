-- Agregacao hierarquica multinivel (RM -> Macrorregiao -> Brasil -> Total Geral)
-- em passagem unica via GROUPING SETS e GROUPING(), ranqueada por quartis (NTILE(4))
-- e percentil relativo (PERCENT_RANK) sobre inflacao acumulada e volatilidade 12M.
WITH rm_base AS (
    SELECT
        region_name,
        rm_code,
        rm_name,
        category_code,
        category_name,
        CAST(COUNT(*) AS INTEGER) AS months_count,
        ROUND((EXP(SUM(LN(1.0 + ipca_mensal_pct / 100.0))) - 1.0) * 100.0, 2) AS ipca_5y_accum_pct,
        ROUND(AVG(ipca_rm_12m_pct), 2) AS ipca_12m_avg_pct,
        ROUND(AVG(volatilidade_12m_pp), 3) AS volatilidade_12m_avg_pp,
        ROUND(STDDEV_SAMP(ipca_mensal_pct), 3) AS volatilidade_mensal_pp,
        ROUND(AVG(spread_vs_brasil_12m_pp), 2) AS spread_vs_brasil_12m_avg_pp
    FROM {{ ref('fct_regional_inflation_monthly') }}
    GROUP BY region_name, rm_code, rm_name, category_code, category_name
),
rolled AS (
    SELECT
        CAST(GROUPING_ID(region_name, rm_name, category_name) AS INTEGER) AS grouping_bitmask,
        CASE
            WHEN GROUPING(region_name) = 0
                 AND GROUPING(rm_name) = 0
                 AND GROUPING(category_name) = 0
                THEN 'RM'
            WHEN GROUPING(region_name) = 0
                 AND GROUPING(rm_name) = 1
                 AND GROUPING(category_name) = 0
                THEN 'Macrorregiao'
            WHEN GROUPING(region_name) = 1
                 AND GROUPING(rm_name) = 1
                 AND GROUPING(category_name) = 0
                THEN 'Brasil (Media RMs)'
            ELSE 'Total Geral'
        END AS aggregation_level,
        COALESCE(region_name, 'Brasil') AS region_name,
        COALESCE(
            rm_name,
            CASE
                WHEN GROUPING(region_name) = 0 THEN 'Subtotal ' || region_name
                ELSE 'Todas RMs'
            END
        ) AS rm_name,
        COALESCE(category_name, 'Todas Categorias') AS category_name,
        CAST(COUNT(*) AS INTEGER) AS series_count,
        ROUND(AVG(ipca_5y_accum_pct), 2) AS ipca_5y_accum_pct,
        ROUND(MIN(ipca_5y_accum_pct), 2) AS ipca_5y_min_pct,
        ROUND(MAX(ipca_5y_accum_pct), 2) AS ipca_5y_max_pct,
        ROUND(AVG(ipca_12m_avg_pct), 2) AS ipca_12m_avg_pct,
        ROUND(AVG(volatilidade_12m_avg_pp), 3) AS volatilidade_12m_avg_pp,
        ROUND(AVG(volatilidade_mensal_pp), 3) AS volatilidade_mensal_pp,
        ROUND(AVG(spread_vs_brasil_12m_avg_pp), 2) AS spread_vs_brasil_12m_avg_pp
    FROM rm_base
    GROUP BY GROUPING SETS (
        (region_name, rm_name, category_name),
        (region_name, category_name),
        (category_name),
        ()
    )
),
ranked AS (
    SELECT
        *,
        CAST(
            NTILE(4) OVER (
                PARTITION BY aggregation_level, category_name
                ORDER BY ipca_5y_accum_pct DESC, volatilidade_12m_avg_pp DESC
            ) AS INTEGER
        ) AS inflation_quartile,
        ROUND(
            PERCENT_RANK() OVER (
                PARTITION BY aggregation_level, category_name
                ORDER BY ipca_5y_accum_pct ASC
            ),
            4
        ) AS inflation_percent_rank,
        ROUND(
            PERCENT_RANK() OVER (
                PARTITION BY aggregation_level, category_name
                ORDER BY volatilidade_12m_avg_pp ASC
            ),
            4
        ) AS volatility_percent_rank
    FROM rolled
)
SELECT
    CAST(
        ROW_NUMBER() OVER (
            ORDER BY grouping_bitmask, category_name, ipca_5y_accum_pct DESC, region_name, rm_name
        ) AS INTEGER
    ) AS hierarchy_id,
    grouping_bitmask,
    aggregation_level,
    region_name,
    rm_name,
    category_name,
    series_count,
    ipca_5y_accum_pct,
    ipca_5y_min_pct,
    ipca_5y_max_pct,
    ipca_12m_avg_pct,
    volatilidade_12m_avg_pp,
    volatilidade_mensal_pp,
    spread_vs_brasil_12m_avg_pp,
    inflation_quartile,
    CASE inflation_quartile
        WHEN 1 THEN 'Q1 - Pressao Muito Alta'
        WHEN 2 THEN 'Q2 - Pressao Moderada-Alta'
        WHEN 3 THEN 'Q3 - Pressao Moderada-Baixa'
        ELSE 'Q4 - Menor Pressao'
    END AS pressure_tier,
    inflation_percent_rank,
    volatility_percent_rank
FROM ranked
ORDER BY hierarchy_id
