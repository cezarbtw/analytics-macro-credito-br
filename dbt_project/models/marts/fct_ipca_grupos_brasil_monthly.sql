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
)
SELECT
    c.calendar_key,
    b.competence_month,
    b.category_code,
    b.category_name,
    b.ipca_brasil_mensal_pct,
    b.ipca_brasil_12m_pct,
    (b.category_code = '7169') AS is_headline_ipca,
    DENSE_RANK() OVER (
        PARTITION BY b.competence_month
        ORDER BY b.ipca_brasil_mensal_pct DESC
    ) AS rank_pressao_mensal
FROM br_accum AS b
INNER JOIN {{ ref('dim_calendar') }} AS c
    ON b.competence_month = c.competence_month
ORDER BY b.competence_month, b.category_code
