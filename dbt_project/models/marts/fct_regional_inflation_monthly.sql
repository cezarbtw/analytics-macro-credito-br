SELECT
    c.calendar_key,
    r.competence_month,
    d.uf_code,
    d.uf_sigla,
    d.region_name,
    r.rm_code,
    r.rm_name,
    r.category_code,
    r.category_name,
    r.ipca_mensal_pct,
    r.ipca_rm_12m_pct,
    r.ipca_brasil_mensal_pct,
    r.ipca_brasil_12m_pct,
    r.spread_vs_brasil_mensal_pp,
    r.spread_vs_brasil_12m_pp,
    r.volatilidade_12m_pp,
    r.rank_mensal_rm,
    r.monthly_inflation_quartile,
    r.monthly_inflation_percent_rank
FROM {{ ref('int_regional_inflation_enriched') }} AS r
INNER JOIN {{ ref('dim_calendar') }} AS c
    ON r.competence_month = c.competence_month
INNER JOIN {{ ref('dim_region') }} AS d
    ON r.uf_code = d.uf_code
ORDER BY r.competence_month, r.category_code, r.rm_code
