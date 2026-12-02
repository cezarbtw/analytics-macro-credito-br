SELECT
    competence_month,
    category_code,
    COUNT(DISTINCT rm_code) AS rm_count
FROM {{ ref('fct_regional_inflation_monthly') }}
GROUP BY competence_month, category_code
HAVING COUNT(DISTINCT rm_code) <> 10
