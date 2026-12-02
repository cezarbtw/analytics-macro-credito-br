SELECT
    CAST(STRPTIME(TRIM(period_code) || '01', '%Y%m%d') AS DATE) AS competence_month,
    TRIM(territory_code) AS rm_code,
    LEFT(TRIM(territory_code), 2) AS uf_code,
    TRIM(SPLIT_PART(territory_name, ' - ', 1)) AS rm_name,
    TRIM(territory_name) AS rm_full_label,
    TRIM(category_code) AS category_code,
    TRIM(REGEXP_REPLACE(category_name, '^[0-9]+\.', '')) AS category_name,
    TRY_CAST(TRIM(raw_value) AS DOUBLE) AS ipca_mensal_pct
FROM {{ source('bronze', 'ibge_ipca_rm') }}
WHERE TRY_CAST(TRIM(raw_value) AS DOUBLE) IS NOT NULL
