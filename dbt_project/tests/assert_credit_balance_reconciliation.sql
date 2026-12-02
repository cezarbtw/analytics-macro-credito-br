SELECT
    competence_month,
    credito_saldo_total_mi,
    credito_saldo_pj_mi,
    credito_saldo_pf_mi,
    ABS(credito_saldo_total_mi - (credito_saldo_pj_mi + credito_saldo_pf_mi)) AS diff_mi
FROM {{ ref('fct_macro_credit_monthly') }}
WHERE credito_saldo_total_mi IS NOT NULL
  AND credito_saldo_pj_mi IS NOT NULL
  AND credito_saldo_pf_mi IS NOT NULL
  AND ABS(credito_saldo_total_mi - (credito_saldo_pj_mi + credito_saldo_pf_mi)) > 5.0
