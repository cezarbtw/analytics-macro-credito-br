WITH all_months AS (
    SELECT competence_month FROM {{ ref('int_macro_credit_enriched') }}
    UNION
    SELECT DISTINCT competence_month FROM {{ ref('int_regional_inflation_enriched') }}
)
SELECT
    CAST(STRFTIME(competence_month, '%Y%m') AS INTEGER) AS calendar_key,
    competence_month,
    EXTRACT(YEAR FROM competence_month)::INTEGER AS year_num,
    EXTRACT(QUARTER FROM competence_month)::INTEGER AS quarter_num,
    EXTRACT(MONTH FROM competence_month)::INTEGER AS month_num,
    STRFTIME(competence_month, '%Y-%m') AS year_month_label,
    CASE EXTRACT(MONTH FROM competence_month)::INTEGER
        WHEN 1 THEN 'Jan'
        WHEN 2 THEN 'Fev'
        WHEN 3 THEN 'Mar'
        WHEN 4 THEN 'Abr'
        WHEN 5 THEN 'Mai'
        WHEN 6 THEN 'Jun'
        WHEN 7 THEN 'Jul'
        WHEN 8 THEN 'Ago'
        WHEN 9 THEN 'Set'
        WHEN 10 THEN 'Out'
        WHEN 11 THEN 'Nov'
        WHEN 12 THEN 'Dez'
    END AS month_name_pt
FROM all_months
ORDER BY competence_month
