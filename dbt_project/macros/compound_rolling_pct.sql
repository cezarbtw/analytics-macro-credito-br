{#
  Macro: compound_rolling_pct
  Calcula a capitalizacao composta acumulada em janela movel de N meses
  a partir de variacoes percentuais mensais:
      ((Prod_{i=1..N} (1 + r_i / 100)) - 1) * 100
  implementada numericamente via EXP(SUM(LN(1.0 + col / 100.0)) OVER (...)).
  Retorna NULL enquanto a particao tiver menos que `window_months` observacoes.

  Parametros:
    - value_col (str): nome/expressao da coluna com a taxa percentual mensal.
    - order_by_col (str, padrao 'competence_month'): coluna de ordenacao temporal.
    - partition_by_cols (list[str] | str | none, padrao none): colunas de particao opcionais.
    - window_months (int, padrao 12): tamanho da janela movel em meses (>= 1).
    - scale (int, padrao 2): numero de casas decimais do ROUND().

  Exemplo de uso:
    {{ compound_rolling_pct('rm.ipca_mensal_pct', 'rm.competence_month', ['rm.rm_code', 'rm.category_code'], 12, 2) }} AS ipca_rm_12m_pct
#}
{% macro compound_rolling_pct(value_col, order_by_col='competence_month', partition_by_cols=none, window_months=12, scale=2) -%}
    {%- if window_months < 1 -%}
        {{ exceptions.raise_compiler_error("compound_rolling_pct requer window_months >= 1, recebido: " ~ window_months) }}
    {%- endif -%}

    {%- if partition_by_cols is string -%}
        {%- set partition_list = [partition_by_cols] -%}
    {%- elif partition_by_cols is iterable -%}
        {%- set partition_list = partition_by_cols | list -%}
    {%- else -%}
        {%- set partition_list = [] -%}
    {%- endif -%}

    {%- set partition_clause = 'PARTITION BY ' ~ (partition_list | join(', ')) ~ ' ' if (partition_list | length) > 0 else '' -%}
    {%- set preceding_rows = window_months - 1 -%}

    CASE
        WHEN ROW_NUMBER() OVER ({{ partition_clause }}ORDER BY {{ order_by_col }}) >= {{ window_months }} THEN
            ROUND(
                (
                    EXP(
                        SUM(LN(1.0 + {{ value_col }} / 100.0)) OVER (
                            {{ partition_clause }}ORDER BY {{ order_by_col }}
                            ROWS BETWEEN {{ preceding_rows }} PRECEDING AND CURRENT ROW
                        )
                    ) - 1.0
                ) * 100.0,
                {{ scale }}
            )
    END
{%- endmacro %}
