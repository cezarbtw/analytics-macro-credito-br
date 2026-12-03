WITH br_accum AS (
    SELECT
        competence_month,
        category_code,
        category_name,
        ipca_brasil_mensal_pct,
        CASE
            WHEN ROW_NUMBER() OVER (PARTITION BY category_code ORDER BY competence_month) >= 12 THEN
                ROUND(
                    (
                        EXP(
                            SUM(LN(1.0 + ipca_brasil_mensal_pct / 100.0)) OVER (
                                PARTITION BY category_code
                                ORDER BY competence_month
                                ROWS BETWEEN 11 PRECEDING AND CURRENT ROW
                            )
                        ) - 1.0
                    ) * 100.0,
                    2
                )
        END AS ipca_brasil_12m_pct
    FROM {{ ref('stg_ibge_ipca_br_grupos') }}
),
rm_accum AS (
    SELECT
        rm.competence_month,
        rm.rm_code,
        rm.uf_code,
        rm.rm_name,
        rm.rm_full_label,
        rm.category_code,
        rm.category_name,
        rm.ipca_mensal_pct,
        CASE
            WHEN ROW_NUMBER() OVER (PARTITION BY rm.rm_code, rm.category_code ORDER BY rm.competence_month) >= 12 THEN
                ROUND(
                    (
                        EXP(
                            SUM(LN(1.0 + rm.ipca_mensal_pct / 100.0)) OVER (
                                PARTITION BY rm.rm_code, rm.category_code
                                ORDER BY rm.competence_month
                                ROWS BETWEEN 11 PRECEDING AND CURRENT ROW
                            )
                        ) - 1.0
                    ) * 100.0,
                    2
                )
        END AS ipca_rm_12m_pct,
        CASE
            WHEN ROW_NUMBER() OVER (PARTITION BY rm.rm_code, rm.category_code ORDER BY rm.competence_month) >= 12 THEN
                ROUND(
                    STDDEV_SAMP(rm.ipca_mensal_pct) OVER (
                        PARTITION BY rm.rm_code, rm.category_code
                        ORDER BY rm.competence_month
                        ROWS BETWEEN 11 PRECEDING AND CURRENT ROW
                    ),
                    3
                )
        END AS volatilidade_12m_pp
    FROM {{ ref('stg_ibge_ipca_rm') }} AS rm
)
SELECT
    rm.competence_month,
    rm.rm_code,
    rm.uf_code,
    rm.rm_name,
    rm.rm_full_label,
    rm.category_code,
    rm.category_name,
    rm.ipca_mensal_pct,
    rm.ipca_rm_12m_pct,
    br.ipca_brasil_mensal_pct,
    br.ipca_brasil_12m_pct,
    ROUND(rm.ipca_mensal_pct - br.ipca_brasil_mensal_pct, 2) AS spread_vs_brasil_mensal_pp,
    ROUND(rm.ipca_rm_12m_pct - br.ipca_brasil_12m_pct, 2) AS spread_vs_brasil_12m_pp,
    rm.volatilidade_12m_pp,
    DENSE_RANK() OVER (
        PARTITION BY rm.competence_month, rm.category_code
        ORDER BY rm.ipca_mensal_pct DESC
    ) AS rank_mensal_rm,
    CAST(
        NTILE(4) OVER (
            PARTITION BY rm.rm_code, rm.category_code
            ORDER BY rm.ipca_mensal_pct DESC, rm.competence_month DESC
        ) AS INTEGER
    ) AS monthly_inflation_quartile,
    ROUND(
        PERCENT_RANK() OVER (
            PARTITION BY rm.rm_code, rm.category_code
            ORDER BY rm.ipca_mensal_pct ASC
        ),
        4
    ) AS monthly_inflation_percent_rank
FROM rm_accum AS rm
INNER JOIN br_accum AS br
    ON rm.competence_month = br.competence_month
    AND rm.category_code = br.category_code
