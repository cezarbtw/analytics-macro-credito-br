SELECT
    TRIM(uf_code) AS uf_code,
    UPPER(TRIM(uf_sigla)) AS uf_sigla,
    TRIM(uf_name) AS uf_name,
    TRIM(region_code) AS region_code,
    UPPER(TRIM(region_sigla)) AS region_sigla,
    TRIM(region_name) AS region_name
FROM {{ source('bronze', 'ibge_ufs') }}
WHERE uf_code IS NOT NULL
