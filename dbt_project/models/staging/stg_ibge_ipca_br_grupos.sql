SELECT
    CAST(STRPTIME(TRIM(period_code) || '01', '%Y%m%d') AS DATE) AS competence_month,
    TRIM(category_code) AS category_code,
    TRIM(REGEXP_REPLACE(category_name, '^[0-9]+\.', '')) AS category_name,
    TRY_CAST(TRIM(raw_value) AS DOUBLE) AS ipca_brasil_mensal_pct
FROM {{ source('bronze', 'ibge_ipca_br_grupos') }}
WHERE TRY_CAST(TRIM(raw_value) AS DOUBLE) IS NOT NULL
