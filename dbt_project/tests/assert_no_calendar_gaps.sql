WITH ordered AS (
    SELECT
        competence_month,
        LAG(competence_month) OVER (ORDER BY competence_month) AS prev_month
    FROM {{ ref('fct_macro_credit_monthly') }}
)
SELECT
    competence_month,
    prev_month,
    DATE_DIFF('month', prev_month, competence_month) AS month_gap
FROM ordered
WHERE prev_month IS NOT NULL
  AND DATE_DIFF('month', prev_month, competence_month) <> 1
