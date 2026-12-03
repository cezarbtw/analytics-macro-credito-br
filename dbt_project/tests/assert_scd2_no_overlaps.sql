WITH snap_ordered AS (
    SELECT
        indicator_id,
        dbt_scd_id,
        dbt_valid_from,
        dbt_valid_to,
        LEAD(dbt_valid_from) OVER (
            PARTITION BY indicator_id
            ORDER BY dbt_valid_from
        ) AS next_valid_from
    FROM {{ ref('snap_indicator_catalog') }}
),
snap_active_counts AS (
    SELECT
        indicator_id,
        SUM(CASE WHEN dbt_valid_to IS NULL THEN 1 ELSE 0 END) AS active_count
    FROM {{ ref('snap_indicator_catalog') }}
    GROUP BY indicator_id
),
asof_bounds AS (
    SELECT
        competence_month,
        rm_code,
        regime_version_id,
        valid_from,
        valid_to
    FROM {{ ref('mart_regime_scd2_asof_sql') }}
)
SELECT
    'snapshot_overlap_or_bad_range' AS failure_type,
    CONCAT(CAST(indicator_id AS VARCHAR), ':', dbt_scd_id) AS detail
FROM snap_ordered
WHERE (dbt_valid_to IS NOT NULL AND dbt_valid_to < dbt_valid_from)
   OR (next_valid_from IS NOT NULL AND COALESCE(dbt_valid_to, TIMESTAMP '9999-12-31') > next_valid_from)

UNION ALL

SELECT
    'snapshot_multiple_or_zero_active_rows' AS failure_type,
    CONCAT(CAST(indicator_id AS VARCHAR), ':active=', CAST(active_count AS VARCHAR)) AS detail
FROM snap_active_counts
WHERE active_count <> 1

UNION ALL

SELECT
    'asof_temporal_window_mismatch' AS failure_type,
    CONCAT(CAST(competence_month AS VARCHAR), ':', rm_code) AS detail
FROM asof_bounds
WHERE regime_version_id IS NULL
   OR competence_month < valid_from
   OR competence_month > valid_to
