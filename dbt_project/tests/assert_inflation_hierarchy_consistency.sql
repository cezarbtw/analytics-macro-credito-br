WITH level_totals AS (
    SELECT
        aggregation_level,
        SUM(series_count) AS total_series
    FROM {{ ref('mart_inflation_hierarchy_rollup') }}
    GROUP BY aggregation_level
)
SELECT
    'series_count_mismatch' AS failure_type,
    CONCAT(aggregation_level, '=', CAST(total_series AS VARCHAR)) AS detail
FROM level_totals
WHERE total_series <> 40

UNION ALL

SELECT
    'percent_rank_out_of_bounds' AS failure_type,
    CONCAT(CAST(hierarchy_id AS VARCHAR), ':', aggregation_level) AS detail
FROM {{ ref('mart_inflation_hierarchy_rollup') }}
WHERE inflation_percent_rank < 0.0
   OR inflation_percent_rank > 1.0
   OR volatility_percent_rank < 0.0
   OR volatility_percent_rank > 1.0

UNION ALL

SELECT
    'monthly_quartile_out_of_bounds' AS failure_type,
    CONCAT(CAST(calendar_key AS VARCHAR), ':', rm_code, ':', category_code) AS detail
FROM {{ ref('fct_regional_inflation_monthly') }}
WHERE monthly_inflation_quartile NOT IN (1, 2, 3, 4)
   OR monthly_inflation_percent_rank < 0.0
   OR monthly_inflation_percent_rank > 1.0
