WITH cycles_checked AS (
    SELECT
        cycle_id,
        regime_monetario,
        start_month,
        end_month,
        duration_months,
        LAG(end_month) OVER (ORDER BY cycle_id) AS prev_end_month,
        LAG(regime_monetario) OVER (ORDER BY cycle_id) AS prev_regime
    FROM {{ ref('mart_monetary_regime_cycles') }}
),
totals AS (
    SELECT
        (SELECT SUM(duration_months) FROM {{ ref('mart_monetary_regime_cycles') }}) AS cycles_months_sum,
        (SELECT COUNT(*) FROM {{ ref('fct_macro_credit_monthly') }}) AS fact_months_count,
        (SELECT COUNT(*) FROM {{ ref('mart_monetary_regime_cycles') }} WHERE is_current_cycle) AS current_cycle_count
)
SELECT
    'cycle_integrity_violation' AS failure_type,
    CAST(cycle_id AS VARCHAR) AS detail
FROM cycles_checked
WHERE duration_months <> (DATE_DIFF('month', start_month, end_month) + 1)
   OR start_month > end_month
   OR (prev_end_month IS NOT NULL AND DATE_DIFF('month', prev_end_month, start_month) <> 1)
   OR (prev_regime IS NOT NULL AND prev_regime = regime_monetario)

UNION ALL

SELECT
    'total_months_or_current_flag_mismatch' AS failure_type,
    CONCAT(
        'cycles=', CAST(cycles_months_sum AS VARCHAR),
        ', fact=', CAST(fact_months_count AS VARCHAR),
        ', current_flags=', CAST(current_cycle_count AS VARCHAR)
    ) AS detail
FROM totals
WHERE cycles_months_sum <> fact_months_count
   OR current_cycle_count <> 1
