SELECT
    ROW_NUMBER() OVER (ORDER BY indicator_id) AS indicator_key,
    indicator_id,
    indicator_code,
    indicator_name,
    category,
    unit,
    frequency,
    source_system,
    description
FROM {{ ref('stg_indicator_catalog') }}
ORDER BY indicator_id
