SELECT
    competence_month,
    inadimplencia_total_pct,
    inadimplencia_pj_pct,
    inadimplencia_pf_pct,
    endividamento_familias_pct
FROM {{ ref('fct_macro_credit_monthly') }}
WHERE inadimplencia_total_pct <= 0 OR inadimplencia_total_pct >= 30
   OR inadimplencia_pj_pct <= 0 OR inadimplencia_pj_pct >= 30
   OR inadimplencia_pf_pct <= 0 OR inadimplencia_pf_pct >= 30
   OR (endividamento_familias_pct IS NOT NULL AND (endividamento_familias_pct < 10 OR endividamento_familias_pct > 100))
