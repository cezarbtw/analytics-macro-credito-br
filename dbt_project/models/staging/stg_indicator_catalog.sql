SELECT
    CAST(indicator_id AS BIGINT) AS indicator_id,
    TRIM(indicator_code) AS indicator_code,
    TRIM(indicator_name) AS indicator_name,
    TRIM(category) AS category,
    TRIM(unit) AS unit,
    TRIM(frequency) AS frequency,
    TRIM(source_system) AS source_system,
    TRIM(description) AS description
FROM {{ source('bronze', 'indicator_catalog') }}
