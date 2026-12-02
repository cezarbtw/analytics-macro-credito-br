SELECT
    CAST(TRIM(period_code) AS INTEGER) AS reference_year,
    TRIM(territory_code) AS uf_code,
    TRIM(territory_name) AS uf_name,
    TRY_CAST(TRIM(raw_value) AS BIGINT) AS population_estimated
FROM {{ source('bronze', 'ibge_populacao_uf') }}
WHERE TRY_CAST(TRIM(raw_value) AS BIGINT) IS NOT NULL
