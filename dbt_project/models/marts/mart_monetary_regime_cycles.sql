-- Padrao Gaps and Islands sobre a serie mensal para consolidar cada episodio
-- continuo de regime monetario (Estimulo, Moderado, Aperto).
WITH tagged AS (
    SELECT
        competence_month,
        selic_meta_eom_pct,
        ipca_mensal_pct,
        juro_real_ex_post_pct,
        credito_pf_yoy_pct,
        inadimplencia_pf_pct,
        inadimplencia_pj_pct,
        endividamento_familias_pct,
        regime_monetario,
        ROW_NUMBER() OVER (ORDER BY competence_month) AS global_rn,
        ROW_NUMBER() OVER (
            PARTITION BY regime_monetario
            ORDER BY competence_month
        ) AS regime_rn
    FROM {{ ref('fct_macro_credit_monthly') }}
),
islands AS (
    SELECT
        *,
        (global_rn - regime_rn) AS island_grp
    FROM tagged
),
windowed AS (
    SELECT
        *,
        FIRST_VALUE(selic_meta_eom_pct) OVER (
            PARTITION BY regime_monetario, island_grp
            ORDER BY competence_month
            ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
        ) AS selic_start_pct,
        LAST_VALUE(selic_meta_eom_pct) OVER (
            PARTITION BY regime_monetario, island_grp
            ORDER BY competence_month
            ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
        ) AS selic_end_pct,
        FIRST_VALUE(inadimplencia_pf_pct) OVER (
            PARTITION BY regime_monetario, island_grp
            ORDER BY competence_month
            ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
        ) AS inadimplencia_pf_start_pct,
        LAST_VALUE(inadimplencia_pf_pct) OVER (
            PARTITION BY regime_monetario, island_grp
            ORDER BY competence_month
            ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
        ) AS inadimplencia_pf_end_pct,
        MAX(competence_month) OVER () AS dataset_max_month
    FROM islands
),
aggregated AS (
    SELECT
        regime_monetario,
        island_grp,
        MIN(competence_month) AS start_month,
        MAX(competence_month) AS end_month,
        CAST(COUNT(*) AS INTEGER) AS duration_months,
        MAX(selic_start_pct) AS selic_start_pct,
        MAX(selic_end_pct) AS selic_end_pct,
        ROUND(MAX(selic_end_pct) - MAX(selic_start_pct), 2) AS selic_delta_pp,
        MAX(selic_meta_eom_pct) AS selic_peak_pct,
        MIN(selic_meta_eom_pct) AS selic_trough_pct,
        ROUND(
            (EXP(SUM(LN(1.0 + ipca_mensal_pct / 100.0))) - 1.0) * 100.0,
            2
        ) AS ipca_cycle_accum_pct,
        ROUND(AVG(juro_real_ex_post_pct), 2) AS juro_real_avg_pct,
        MAX(inadimplencia_pf_start_pct) AS inadimplencia_pf_start_pct,
        MAX(inadimplencia_pf_end_pct) AS inadimplencia_pf_end_pct,
        ROUND(MAX(inadimplencia_pf_end_pct) - MAX(inadimplencia_pf_start_pct), 2) AS inadimplencia_pf_delta_pp,
        MAX(inadimplencia_pf_pct) AS inadimplencia_pf_peak_pct,
        ROUND(AVG(inadimplencia_pf_pct), 2) AS inadimplencia_pf_avg_pct,
        ROUND(AVG(inadimplencia_pj_pct), 2) AS inadimplencia_pj_avg_pct,
        MAX(endividamento_familias_pct) AS endividamento_familias_peak_pct,
        ROUND(AVG(credito_pf_yoy_pct), 2) AS credito_pf_yoy_avg_pct,
        (MAX(competence_month) = MAX(dataset_max_month)) AS is_current_cycle
    FROM windowed
    GROUP BY regime_monetario, island_grp
)
SELECT
    CAST(ROW_NUMBER() OVER (ORDER BY start_month) AS INTEGER) AS cycle_id,
    regime_monetario,
    start_month,
    end_month,
    duration_months,
    selic_start_pct,
    selic_end_pct,
    selic_delta_pp,
    selic_peak_pct,
    selic_trough_pct,
    ipca_cycle_accum_pct,
    juro_real_avg_pct,
    inadimplencia_pf_start_pct,
    inadimplencia_pf_end_pct,
    inadimplencia_pf_delta_pp,
    inadimplencia_pf_peak_pct,
    inadimplencia_pf_avg_pct,
    inadimplencia_pj_avg_pct,
    endividamento_familias_peak_pct,
    credito_pf_yoy_avg_pct,
    is_current_cycle
FROM aggregated
ORDER BY cycle_id
