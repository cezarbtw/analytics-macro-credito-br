# Brasil Macro & Crédito Lakehouse (`dbt Core + DuckDB`)

[![Analytics Lakehouse CI](https://github.com/cezarbtw/analytics-macro-credito-br/actions/workflows/ci.yml/badge.svg)](https://github.com/cezarbtw/analytics-macro-credito-br/actions/workflows/ci.yml)
![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white)
![dbt Core 1.8](https://img.shields.io/badge/dbt%20Core-1.8-FF694B?logo=dbt&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-1.2-FFF000?logo=duckdb&logoColor=black)
![Power BI DAX](https://img.shields.io/badge/Power%20BI-Star%20Schema%20%2B%20DAX-F2C811?logo=powerbi&logoColor=black)

Pipeline de **Analytics Engineering** e estudo estatístico **end-to-end** utilizando dados públicos oficiais do **Banco Central do Brasil (BCB SGS)** e do **IBGE (Localidades e SIDRA)** para responder como o ciclo da **Taxa Selic** e a inflação regional afetam o **endividamento das famílias**, o crescimento da carteira de crédito e a **inadimplência (>90 dias)**.

---

## Perguntas de Negócio Investigadas

1. **Canal de Transmissão e Defasagem Monetária:** Quantos meses após uma mudança na Taxa Selic a inadimplência Pessoa Física (`>90 dias`) atinge correlação máxima?
2. **Regimes Monetários e Risco:** O juro real ex-post e a inadimplência PF/PJ apresentam diferenças estatisticamente significativas entre fases de **Estímulo (`Selic <= 8%`)** e **Aperto (`Selic > 12%`)**?
3. **Pressão Regional e Grupos de Consumo:** Quais Regiões Metropolitanas e grupos do IPCA acumularam custo de vida acima da média brasileira nos últimos 5 anos?

---

## Arquitetura Lakehouse (Medallion + Star Schema)

```mermaid
flowchart LR
    BCB["API Banco Central\n(BCB SGS: 10 series 2018-2026)"] --> Ext["Extrator Python\n(src/extract_bronze.py)"]
    IBGE["APIs IBGE\n(Localidades + SIDRA 6579 e 7060)"] --> Ext
    Ext --> Bronze["Camada Bronze\n(data/bronze/*.parquet + SHA-256)"]
    Bronze --> Silver["dbt Silver Views\n(stg_bcb_monthly, stg_ibge_*)"]
    Silver --> Inter["dbt Intermediate\n(Lags, IPCA 12M, Juro Real Ex-Post)"]
    Inter --> Gold["dbt Gold Star Schema\n(DuckDB + data/gold/*.parquet)"]
    Gold --> QA["Qualidade Automatizada\n(102 dbt data_tests + pytest)"]
    Gold --> BI["Consumo Analitico\n(Notebook Jupyter, PNG/Plotly, Power BI DAX)"]
```

---

## Fontes de Dados Oficiais (APIs Públicas)

| Origem | Endpoints / Códigos | Conteúdo Extraído |
| :--- | :--- | :--- |
| **Banco Central (BCB SGS)** | `432`, `433`, `1`, `20539`–`20541`, `21082`–`21084`, `29037` | `10` séries (`2018-01` em diante): Selic Meta, IPCA Mensal, Dólar PTAX Venda, Saldos de Crédito Total/PJ/PF, Inadimplência >90d Total/PJ/PF e Endividamento das Famílias. |
| **IBGE Localidades & SIDRA** | `/estados`, `t/6579`, `t/7060` | `27` UFs/Macrorregiões, População Estimada por UF (`6` anos) e IPCA Mensal por `10` Regiões Metropolitanas + `10` grupos/geral Brasil (`60` meses). |

---

## Principais Achados Empíricos (`2018-01` a `2026-10`)

- **Pico de defasagem em 5 meses (`Selic(t - k)` → `Inadimplência PF(t)`):** a correlação cresce de `rho = 0,813` (`r = 0,703`) no mês corrente até atingir o ponto máximo em **5 meses (`Spearman rho = 0,8941`, `p = 2,55e-36`)**, mantendo patamar elevado até o 6º–9º mês (`r = 0,808` em `6m`).
- **Ruptura clara entre regimes monetários:** nos `42` meses sob **Aperto (`Selic > 12%`)**, o juro real ex-post médio foi **+8,14% a.a.** (frente a **-0,39% a.a.** no regime de Estímulo `<=8%`), e a inadimplência média PF subiu de **3,39%** para **4,54%** (`Mann-Whitney U = 1899,5`, `p = 3,29e-14`), alcançando **6,13%** em out/2026 com endividamento das famílias próximo de **50,02%** da renda anual em set/2026.
- **Assimetria PF vs PJ:** o segmento de Pessoas Físicas absorveu pressão substancialmente maior que Pessoas Jurídicas (`3,32%` em out/2026), ampliando o *spread* de risco PF–PJ.
- **Desigualdade regional de +7,42 p.p. em 5 anos (`nov/2021`–`out/2026`):** **São Paulo (`30,51%`)**, **Fortaleza (`28,98%`)**, **Salvador (`28,48%`)**, **Grande Vitória (`28,33%`)** e **Belo Horizonte (`28,32%`)** ficaram acima do índice nacional (**28,05%**), enquanto **Curitiba (`23,09%`, maior volatilidade mensal `0,55 p.p.`)** e **Porto Alegre (`24,35%`)** tiveram menor acumulado.
- **Grupos que mais pressionaram o orçamento:** **Saúde e cuidados pessoais (`+39,79%`)**, **Educação (`+39,75%`)**, **Vestuário (`+38,05%`)**, **Despesas pessoais (`+33,81%`)** e **Alimentação e bebidas (`+32,89%`)** superaram o Índice Geral, contrastando com **Comunicação (`+9,80%`)**.

---

## Visualizações Analíticas Geradas pelo Pipeline

### 1. Ciclo Monetário, Juro Real Ex-Post e Inadimplência PF vs PJ
![Ciclo Monetario e Inadimplencia](docs/charts/01_selic_juro_real_inadimplencia.png)

### 2. Curva de Defasagem (`Lag 0..18m`) e Dispersão no Pico (`5 meses`)
![Analise de Defasagem Monetaria](docs/charts/02_defasagem_monetaria_lags.png)

### 3. Inflação Regional Acumulada (10 RMs) e Grupos IBGE (5 Anos)
![Inflacao Regional e Grupos](docs/charts/03_inflacao_regional_rms.png)

### 4. Expansão de Crédito PF vs PJ (YoY) e Comparativo por Regime
![Crescimento de Credito e Regimes](docs/charts/04_pressao_grupos_credito.png)

- **Vitrine SQL avançada (executável no DuckDB):** [docs/sql/analises_avancadas.sql](docs/sql/analises_avancadas.sql) *(7 consultas cobrindo Gaps & Islands, OLS/Spearman, GROUPING SETS, Z-Score 24M, ASOF JOIN e `EXPLAIN ANALYZE`)*
- **Relatório interativo Plotly:** [docs/relatorio_interativo.html](docs/relatorio_interativo.html) *(baixe/abra localmente no navegador para interação completa)*
- **Notebook executado completo:** [notebooks/01_analise_macro_credito_br.ipynb](notebooks/01_analise_macro_credito_br.ipynb)
- **Modelagem Power BI & Medidas DAX:** [docs/powerbi/guia_dax_star_schema.md](docs/powerbi/guia_dax_star_schema.md)

---

## Modelo Dimensional Gold (`Star Schema`)

| Tabela Gold | Tipo | Grão / Chave | Descrição |
| :--- | :--- | :--- | :--- |
| `dim_calendar` | Dimensão | `calendar_key` (`YYYYMM`) | Calendário mensal (`2018-01` a `2026-10`) com ano, trimestre e mês PT-BR. |
| `dim_region` | Dimensão | `uf_code` (27 UFs) | UFs, Macrorregiões, população IBGE estimada e flag de monitoramento IPCA RM (`10` RMs). |
| `dim_indicator` | Dimensão | `indicator_key` (`12` séries) | Dicionário oficial de séries BCB SGS e IBGE SIDRA com unidades e periodicidade. |
| `fct_macro_credit_monthly` | Fato (*Incremental 3M*) | `calendar_key` (`106` meses) | Selic, IPCA 12M, juro real, dólar PTAX, saldo/YoY de crédito, inadimplência, endividamento e *lags* (`3/6/9/12m`), com *lookback* de 3 meses via `delete+insert`. |
| `fct_regional_inflation_monthly` | Fato | `(calendar_key, rm_code, category_code)` (`2.400` linhas) | IPCA mensal e 12M das 10 RMs, *spread* frente ao Brasil, volatilidade 12M, ranking mensal e quartis (`NTILE(4)` / `PERCENT_RANK()`). |
| `fct_ipca_grupos_brasil_monthly` | Fato | `(calendar_key, category_code)` (`600` linhas) | Decomposição nacional mensal e 12M pelos 10 grupos/geral do IPCA IBGE. |
| `mart_monetary_regime_cycles` | Mart (*Gaps & Islands*) | `cycle_id` (`5` ciclos) | Episódios contínuos de regime monetário (duração, Selic inicial/final/pico, IPCA acumulado e pico de inadimplência PF). |
| `mart_monetary_transmission_sql` | Mart (*OLS & Lags SQL*) | `lag_months` (`0..18`, `19` linhas) | Regressão OLS (`REGR_SLOPE`, `REGR_R2`), `CORR` Pearson/Spearman e pico via `QUALIFY` + `GENERATE_SERIES`. |
| `mart_macro_anomalies_sql` | Mart (*Z-Score 24M*) | `calendar_key` (`106` meses) | Detecção mensal de choques de IPCA e inadimplência PF via Z-score móvel de 24 meses (`|z| >= 2,0`). |
| `mart_inflation_hierarchy_rollup` | Mart (*GROUPING SETS*) | `hierarchy_id` (`61` linhas) | Rollup hierárquico (`RM` → `Macrorregiao` → `Brasil` → `Total Geral`) via `GROUPING SETS` + `GROUPING()` e quartis `NTILE(4)` / `PERCENT_RANK()`. |
| `mart_regime_scd2_asof_sql` | Mart (*SCD2 + ASOF JOIN*) | `(calendar_key, rm_code)` (`600` linhas) | Cruzamento *point-in-time* via DuckDB `ASOF JOIN` entre IPCA regional e janelas históricas SCD Tipo 2 dos regimes monetários. |
| `snap_indicator_catalog` | Snapshot (*SCD Tipo 2*) | `dbt_scd_id` (`12` séries) | Histórico SCD Tipo 2 (`dbt_valid_from`/`dbt_valid_to`) para metadados do catálogo oficial BCB/IBGE. |

---

## Evolução SQL Avançada (Issues Concluídas & Roadmap)

| Issue | Status | Entrega / Técnicas SQL Aplicadas |
| :--- | :--- | :--- |
| **[#1 — Gaps & Islands](https://github.com/cezarbtw/analytics-macro-credito-br/issues/1)** | Concluída ([PR #7](https://github.com/cezarbtw/analytics-macro-credito-br/pull/7)) | `mart_monetary_regime_cycles`: diferença de `ROW_NUMBER()`, `FIRST_VALUE`/`LAST_VALUE` com frame completo e IPCA composto nos `5` episódios contínuos (`106` meses). |
| **[#2 — OLS, Lags & Z-Score](https://github.com/cezarbtw/analytics-macro-credito-br/issues/2)** | Concluída ([PR #8](https://github.com/cezarbtw/analytics-macro-credito-br/pull/8)) | `mart_monetary_transmission_sql` (`GENERATE_SERIES(0, 18)`, `CORR`, `REGR_SLOPE`, `REGR_R2`, `QUALIFY`, Spearman por postos médios) e `mart_macro_anomalies_sql` (`18` choques via Z-score móvel 24M). |
| **[#3 — Rollup Hierárquico & Quartis](https://github.com/cezarbtw/analytics-macro-credito-br/issues/3)** | Concluída ([PR #9](https://github.com/cezarbtw/analytics-macro-credito-br/pull/9)) | `mart_inflation_hierarchy_rollup` (`GROUPING SETS` + `GROUPING()` em 4 níveis, destacando Sudeste `28,65%` vs Sul `23,72%` no Índice Geral) e quartis `NTILE(4)` / `PERCENT_RANK()` em RMs e meses. |
| **[#4 — Incremental & SCD Tipo 2](https://github.com/cezarbtw/analytics-macro-credito-br/issues/4)** | Concluída ([PR #10](https://github.com/cezarbtw/analytics-macro-credito-br/pull/10)) | `fct_macro_credit_monthly` incremental (`delete+insert` com *lookback* de 3 meses), `dbt snapshot` SCD Tipo 2 (`snap_indicator_catalog`) e DuckDB `ASOF JOIN` (`mart_regime_scd2_asof_sql`). |
| **[#5 — Macro Jinja SQL DRY](https://github.com/cezarbtw/analytics-macro-credito-br/issues/5)** | Concluída ([PR #11](https://github.com/cezarbtw/analytics-macro-credito-br/pull/11)) | Macro `compound_rolling_pct` em `dbt_project/macros/compound_rolling_pct.sql` consumida nos modelos `intermediate` com paridade numérica exata (`assert_frame_equal`). |
| **[#6 — Vitrine SQL & EXPLAIN ANALYZE](https://github.com/cezarbtw/analytics-macro-credito-br/issues/6)** | Concluída | Vitrine executável em [docs/sql/analises_avancadas.sql](docs/sql/analises_avancadas.sql) (`7` queries testadas em `pytest`) + comparativo `EXPLAIN ANALYZE` no DuckDB. |

---

## Performance SQL & Estudo `EXPLAIN ANALYZE` (DuckDB)

Estudo reproduzível em [docs/sql/analises_avancadas.sql](docs/sql/analises_avancadas.sql) sobre `gold.fct_regional_inflation_monthly` (`2.400` linhas / `20` colunas):

| Estratégia Avaliada | Plano Físico Observado (`EXPLAIN ANALYZE`) | Linhas Processadas no Scan / Join | Tempo Mediano (`5` exec.) |
| :--- | :--- | :--- | :---: |
| **Subconsulta Correlacionada** | `2× TABLE_SCAN` + `DELIM_JOIN` + `2× HASH_GROUP_BY` + `RIGHT HASH_JOIN` | `26.160` linhas intermediárias (`~10,9×`) | `20,16 ms` |
| **Window Function (`AVG OVER`)** | `1× TABLE_SCAN` + `1× WINDOW` (sem joins intermediários) | `2.400` linhas (`1×`, **~1,94× mais rápida**) | `10,37 ms` |
| **Parquet Direto (`read_parquet` + filtro)** | `1× READ_PARQUET` com *Column Pruning* (`3/20` cols) + *Predicate Pushdown* | `220` linhas (`9,2%` do arquivo) | `3,60 ms` (`0,0036s`) |

---

## Qualidade de Dados e Testes

- **102 `data_tests` no `dbt build` (0 erros, 0 warnings):**
  - Genéricos: `unique`, `not_null`, integridade referencial (`relationships`) entre fatos e dimensões, `accepted_values` em `regime_monetario`, `anomaly_classification`, `aggregation_level` e `inflation_quartile`.
  - Singulares SQL ([dbt_project/tests/](dbt_project/tests/)):
    - `assert_no_calendar_gaps.sql`: garante série mensal contínua sem lacunas.
    - `assert_credit_balance_reconciliation.sql`: reconcilia `Saldo Total == Saldo PJ + Saldo PF`.
    - `assert_delinquency_bounds.sql`: valida limites plausíveis de inadimplência e endividamento.
    - `assert_regional_ipca_10_rms.sql`: valida cobertura simultânea das 10 RMs em cada mês/categoria.
    - `assert_regime_cycles_reconcile.sql`: valida soma exata das durações (`106` meses), continuidade e não sobreposição dos ciclos.
    - `assert_monetary_transmission_bounds.sql`: valida grade `0..18`, unicidade dos picos e identidade `R² == r²`.
    - `assert_inflation_hierarchy_consistency.sql`: valida soma de séries (`40`) em todos os níveis do `GROUPING SETS` e limites de quartis/`PERCENT_RANK()`.
    - `assert_scd2_no_overlaps.sql`: garante ausência de sobreposição temporal nas janelas SCD2 (`snap_indicator_catalog` e `mart_regime_scd2_asof_sql`).
- **Suíte `pytest` (`13` testes) + `ruff`:** cobertura dos extratores SIDRA/BCB, idempotência incremental em cargas consecutivas, reconciliação OLS SQL vs `scipy.stats`, `GROUPING SETS`, execução das `7` queries SQL em [docs/sql/analises_avancadas.sql](docs/sql/analises_avancadas.sql) e geração dos gráficos/relatório.

---

## Como Reproduzir Localmente

```bash
# 1. Clonar repositorio e criar ambiente virtual
git clone https://github.com/cezarbtw/analytics-macro-credito-br.git
cd analytics-macro-credito-br
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt

# 2. Executar pipeline completo (coleta ao vivo das APIs BCB/IBGE -> dbt build -> Gold Parquet)
python -m src.run_pipeline

# Ou rodar 100% offline usando o snapshot Bronze versionado:
python -m src.run_pipeline --offline

# 3. Gerar graficos PNG + relatorio Plotly HTML
python -m src.generate_analytics

# 4. Rodar qualidade (lint Ruff + pytest) e reexecutar o notebook
ruff check src tests
pytest -v
jupyter nbconvert --to notebook --execute --inplace notebooks/01_analise_macro_credito_br.ipynb
```

---

## Estrutura do Projeto

```text
analytics-macro-credito-br/
├── .github/workflows/ci.yml              # CI offline: ruff, dbt build, pytest, charts e nbconvert
├── data/
│   ├── bronze/                           # Parquets brutos BCB/IBGE + extract_manifest.json (SHA-256)
│   ├── gold/                             # Tabelas Star Schema exportadas em Parquet para BI/Power BI
│   └── lakehouse.duckdb                  # Gerado localmente pelo dbt build (ignorado no Git)
├── dbt_project/
│   ├── dbt_project.yml
│   ├── profiles.yml                      # Configuracao duckdb portavel (env_var DBT_DATA_DIR)
│   ├── macros/
│   │   ├── compound_rolling_pct.sql      # Macro Jinja DRY para capitalizacao composta movel
│   │   └── generate_schema_name.sql
│   ├── models/
│   │   ├── staging/                      # Views Silver higienizadas + sources.yml + schema.yml
│   │   ├── intermediate/                 # Juro real, IPCA 12M multiplicativo e lags monetarios
│   │   └── marts/                        # Dimensoes, Fatos e Marts Gold (Star Schema)
│   ├── snapshots/                        # Snapshots SCD Tipo 2 (snap_indicator_catalog)
│   └── tests/                            # Testes singulares SQL de reconciliacao e completude
├── docs/
│   ├── charts/                           # 4 graficos PNG gerados automaticamente
│   ├── powerbi/guia_dax_star_schema.md   # Relacionamentos e 12 medidas DAX prontas
│   ├── sql/analises_avancadas.sql        # Vitrine executavel (7 queries SQL + EXPLAIN ANALYZE)
│   └── relatorio_interativo.html         # Dashboard Plotly interativo
├── notebooks/
│   └── 01_analise_macro_credito_br.ipynb # Notebook analitico executado com outputs inline
├── src/
│   ├── config.py
│   ├── extract_bronze.py
│   ├── run_pipeline.py
│   └── generate_analytics.py
└── tests/
    ├── test_extract.py
    └── test_lakehouse.py
```
