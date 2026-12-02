WITH parsed AS (
    SELECT
        CAST(series_id AS BIGINT) AS series_id,
        TRIM(series_code) AS series_code,
        CAST(STRPTIME(TRIM(raw_date), '%d/%m/%Y') AS DATE) AS obs_date,
        DATE_TRUNC('month', CAST(STRPTIME(TRIM(raw_date), '%d/%m/%Y') AS DATE))::DATE AS competence_month,
        TRY_CAST(REPLACE(TRIM(raw_value), ',', '.') AS DOUBLE) AS metric_value
    FROM {{ source('bronze', 'bcb_series') }}
    WHERE raw_value IS NOT NULL
),
dedup_daily AS (
    SELECT
        series_id,
        series_code,
        obs_date,
        competence_month,
        metric_value,
        ROW_NUMBER() OVER (
            PARTITION BY series_id, obs_date
            ORDER BY obs_date DESC
        ) AS rn
    FROM parsed
    WHERE metric_value IS NOT NULL
),
clean_daily AS (
    SELECT
        series_id,
        series_code,
        obs_date,
        competence_month,
        metric_value
    FROM dedup_daily
    WHERE rn = 1
)
SELECT
    competence_month,
    series_id,
    series_code,
    ROUND(AVG(metric_value), 6) AS monthly_avg_value,
    ARG_MAX(metric_value, obs_date) AS monthly_eom_value,
    COUNT(*) AS observation_count,
    MAX(obs_date) AS last_obs_date
FROM clean_daily
GROUP BY competence_month, series_id, series_code
