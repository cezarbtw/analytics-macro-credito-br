WITH bounds AS (
    SELECT
        COUNT(*) AS total_rows,
        MIN(lag_months) AS min_lag,
        MAX(lag_months) AS max_lag,
        SUM(CASE WHEN is_peak_pearson_lag THEN 1 ELSE 0 END) AS peak_pearson_count,
        SUM(CASE WHEN is_peak_spearman_lag THEN 1 ELSE 0 END) AS peak_spearman_count
    FROM {{ ref('mart_monetary_transmission_sql') }}
)
SELECT
    'transmission_summary_violation' AS failure_type,
    CONCAT(
        'rows=', CAST(total_rows AS VARCHAR),
        ', peak_pearson=', CAST(peak_pearson_count AS VARCHAR),
        ', peak_spearman=', CAST(peak_spearman_count AS VARCHAR)
    ) AS detail
FROM bounds
WHERE total_rows <> 19
   OR min_lag <> 0
   OR max_lag <> 18
   OR peak_pearson_count <> 1
   OR peak_spearman_count <> 1

UNION ALL

SELECT
    'ols_math_violation' AS failure_type,
    CAST(lag_months AS VARCHAR) AS detail
FROM {{ ref('mart_monetary_transmission_sql') }}
WHERE corr_pearson < -1.0
   OR corr_pearson > 1.0
   OR corr_spearman < -1.0
   OR corr_spearman > 1.0
   OR regr_r2 < 0.0
   OR regr_r2 > 1.0
   OR ABS(regr_r2 - POWER(corr_pearson, 2)) > 0.0001
