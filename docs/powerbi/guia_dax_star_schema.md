# Guia Power BI — Star Schema Gold & Biblioteca de Medidas DAX

Este guia descreve como conectar o **Power BI Desktop** diretamente à camada **Gold** (`data/gold/*.parquet`) gerada pelo `dbt Core + DuckDB`, configurar os relacionamentos do modelo estrela e importar as medidas **DAX** prontas.

---

## 1. Modelo Estrela (`Star Schema`)

```mermaid
erDiagram
    dim_calendar ||--o{ fct_macro_credit_monthly : "calendar_key (1:1/1:N)"
    dim_calendar ||--o{ fct_regional_inflation_monthly : "calendar_key (1:N)"
    dim_calendar ||--o{ fct_ipca_grupos_brasil_monthly : "calendar_key (1:N)"
    dim_region ||--o{ fct_regional_inflation_monthly : "uf_code (1:N)"

    dim_calendar {
        int calendar_key PK
        date competence_month
        int year_num
        int quarter_num
        int month_num
        string year_month_label
        string month_name_pt
    }

    dim_region {
        string uf_code PK
        string uf_sigla
        string uf_name
        string region_name
        bigint latest_population
        string rm_code
        string rm_name
        bool is_ipca_rm_monitored
    }

    fct_macro_credit_monthly {
        int calendar_key FK
        double selic_meta_eom_pct
        double ipca_12m_pct
        double juro_real_ex_post_pct
        double credito_pf_yoy_pct
        double inadimplencia_pf_pct
        double endividamento_familias_pct
        string regime_monetario
    }

    fct_regional_inflation_monthly {
        int calendar_key FK
        string uf_code FK
        string rm_code
        string category_code
        double ipca_mensal_pct
        double ipca_rm_12m_pct
        double spread_vs_brasil_12m_pp
    }
```

### Como conectar no Power BI Desktop
1. No Power BI Desktop, clique em **Obter Dados → Mais → Parquet** (ou carregue via **Pasta** apontando para `data/gold/` e filtre apenas `*.parquet`).
2. Importe as 5 tabelas principais do modelo analítico (mais `dim_indicator` como dicionário de metadados):
   - Dimensões: `dim_calendar`, `dim_region`, `dim_indicator`
   - Fatos: `fct_macro_credit_monthly`, `fct_regional_inflation_monthly`, `fct_ipca_grupos_brasil_monthly`
3. Marque `dim_calendar` como **Tabela de Data** oficial usando a coluna `competence_month`.
4. Configure os relacionamentos (cardinalidade `Um para Muitos`, filtro único `Dimensão → Fato`):
   - `dim_calendar[calendar_key]` → `fct_macro_credit_monthly[calendar_key]`
   - `dim_calendar[calendar_key]` → `fct_regional_inflation_monthly[calendar_key]`
   - `dim_calendar[calendar_key]` → `fct_ipca_grupos_brasil_monthly[calendar_key]`
   - `dim_region[uf_code]` → `fct_regional_inflation_monthly[uf_code]`

---

## 2. Medidas DAX Prontas para Uso

Crie uma tabela dedicada `_Medidas` (`Inserir Dados`) e adicione as fórmulas abaixo:

### Política Monetária, Juro Real e Inflação Nacional

```dax
Selic Meta Atual (%) =
VAR UltimaData = MAX(dim_calendar[competence_month])
RETURN
CALCULATE(
    AVERAGE(fct_macro_credit_monthly[selic_meta_eom_pct]),
    dim_calendar[competence_month] = UltimaData
)
```

```dax
IPCA Acumulado 12M (%) =
VAR MesesComDados =
    FILTER(
        VALUES(dim_calendar[competence_month]),
        NOT ISBLANK(CALCULATE(AVERAGE(fct_macro_credit_monthly[ipca_mensal_pct])))
    )
RETURN
(
    PRODUCTX(
        TOPN(12, MesesComDados, dim_calendar[competence_month], DESC),
        1 + DIVIDE(CALCULATE(AVERAGE(fct_macro_credit_monthly[ipca_mensal_pct])), 100)
    ) - 1
) * 100
```

```dax
Juro Real Ex-Post (%) =
VAR Selic = [Selic Meta Atual (%)]
VAR IPCA12M = [IPCA Acumulado 12M (%)]
RETURN
DIVIDE(1 + DIVIDE(Selic, 100), 1 + DIVIDE(IPCA12M, 100)) - 1
```

*(Formate `Juro Real Ex-Post (%)` como Percentual com 2 casas decimais; se preferir valor em pontos percentuais diretos sobre coluna materializada pelo dbt, use `AVERAGE(fct_macro_credit_monthly[juro_real_ex_post_pct])`).*

```dax
Selic Defasada 6M (% a.a.) =
CALCULATE(
    AVERAGE(fct_macro_credit_monthly[selic_meta_eom_pct]),
    DATEADD(dim_calendar[competence_month], -6, MONTH)
)
```

---

### Risco de Crédito, Inadimplência e Endividamento

```dax
Inadimplencia PF Atual (%) =
VAR UltimoMes = MAX(dim_calendar[competence_month])
RETURN
CALCULATE(
    AVERAGE(fct_macro_credit_monthly[inadimplencia_pf_pct]),
    dim_calendar[competence_month] = UltimoMes
)
```

```dax
Inadimplencia PF YoY (p.p.) =
VAR Atual = [Inadimplencia PF Atual (%)]
VAR AnoAnterior =
    CALCULATE(
        AVERAGE(fct_macro_credit_monthly[inadimplencia_pf_pct]),
        SAMEPERIODLASTYEAR(dim_calendar[competence_month])
    )
RETURN
Atual - AnoAnterior
```

```dax
Spread Risco PF vs PJ (p.p.) =
AVERAGE(fct_macro_credit_monthly[inadimplencia_pf_pct]) -
AVERAGE(fct_macro_credit_monthly[inadimplencia_pj_pct])
```

```dax
Participacao Credito PF (%) =
DIVIDE(
    SUM(fct_macro_credit_monthly[credito_saldo_pf_mi]),
    SUM(fct_macro_credit_monthly[credito_saldo_total_mi])
)
```

```dax
Endividamento Familias (% Renda) =
VAR UltimoMesComDado =
    CALCULATE(
        MAX(fct_macro_credit_monthly[competence_month]),
        NOT ISBLANK(fct_macro_credit_monthly[endividamento_familias_pct])
    )
RETURN
CALCULATE(
    AVERAGE(fct_macro_credit_monthly[endividamento_familias_pct]),
    fct_macro_credit_monthly[competence_month] = UltimoMesComDado
)
```

---

### Inflação Regional por Região Metropolitana (`IBGE SIDRA 7060`)

```dax
IPCA RM Acumulado Periodo (%) =
(
    PRODUCTX(
        VALUES(dim_calendar[competence_month]),
        1 + DIVIDE(CALCULATE(AVERAGE(fct_regional_inflation_monthly[ipca_mensal_pct])), 100)
    ) - 1
) * 100
```

```dax
Spread Regional vs Brasil (p.p.) =
AVERAGE(fct_regional_inflation_monthly[spread_vs_brasil_mensal_pp])
```

```dax
Rank Pressao Inflacionaria RM =
RANKX(
    ALLSELECTED(dim_region[rm_name]),
    [IPCA RM Acumulado Periodo (%)],
    ,
    DESC,
    DENSE
)
```

---

## 3. Sugestão de Páginas do Dashboard no Power BI
1. **Página 1 — Visão Executiva (Política Monetária & Crédito):** cartões de `Selic Meta`, `IPCA 12M`, `Juro Real Ex-Post`, `Inadimplência PF` e `Endividamento`, gráfico de linha dupla (`Selic Defasada 6M` vs `Inadimplência PF`) e matriz por `regime_monetario`.
2. **Página 2 — Custo de Vida Regional & Grupos IBGE:** mapa/barras por `rm_name` com `[IPCA RM Acumulado Periodo (%)]`, tooltip com `Spread Regional vs Brasil (p.p.)` e segmentação por `category_name` (`Alimentação e bebidas`, `Habitação`, `Transportes`).
