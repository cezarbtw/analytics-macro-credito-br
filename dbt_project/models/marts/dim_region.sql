WITH latest_pop AS (
    SELECT
        uf_code,
        ARG_MAX(population_estimated, reference_year) AS latest_population,
        MAX(reference_year) AS population_reference_year
    FROM {{ ref('stg_ibge_populacao_uf') }}
    GROUP BY uf_code
),
rm_lookup AS (
    SELECT DISTINCT
        uf_code,
        rm_code,
        rm_name,
        rm_full_label
    FROM {{ ref('stg_ibge_ipca_rm') }}
)
SELECT
    u.uf_code,
    u.uf_sigla,
    u.uf_name,
    u.region_code,
    u.region_sigla,
    u.region_name,
    p.latest_population,
    p.population_reference_year,
    r.rm_code,
    r.rm_name,
    (r.rm_code IS NOT NULL) AS is_ipca_rm_monitored
FROM {{ ref('stg_ibge_ufs') }} AS u
LEFT JOIN latest_pop AS p
    ON u.uf_code = p.uf_code
LEFT JOIN rm_lookup AS r
    ON u.uf_code = r.uf_code
ORDER BY u.uf_code
