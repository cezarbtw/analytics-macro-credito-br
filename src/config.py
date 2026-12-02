from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
BRONZE_DIR = DATA_DIR / "bronze"
SILVER_DIR = DATA_DIR / "silver"
GOLD_DIR = DATA_DIR / "gold"
DBT_DIR = PROJECT_ROOT / "dbt_project"
DOCS_DIR = PROJECT_ROOT / "docs"
CHARTS_DIR = DOCS_DIR / "charts"
POWERBI_DIR = DOCS_DIR / "powerbi"
NOTEBOOKS_DIR = PROJECT_ROOT / "notebooks"
DUCKDB_PATH = DATA_DIR / "lakehouse.duckdb"


@dataclass(frozen=True)
class BcbSeriesSpec:
    series_id: int
    code: str
    name: str
    category: str
    unit: str
    frequency: str
    description: str


BCB_SERIES: tuple[BcbSeriesSpec, ...] = (
    BcbSeriesSpec(
        series_id=432,
        code="selic_meta",
        name="Taxa Selic Meta (% a.a.)",
        category="Politica Monetaria",
        unit="% a.a.",
        frequency="Diaria",
        description="Meta definida pelo Copom para a taxa basica de juros (BCB SGS 432).",
    ),
    BcbSeriesSpec(
        series_id=433,
        code="ipca_mensal",
        name="IPCA Variacao Mensal (%)",
        category="Inflacao",
        unit="% a.m.",
        frequency="Mensal",
        description="Indice Nacional de Precos ao Consumidor Amplo - variacao mensal (BCB SGS 433).",
    ),
    BcbSeriesSpec(
        series_id=1,
        code="usd_ptax_venda",
        name="Cambio Dolar PTAX Venda (R$/US$)",
        category="Cambio",
        unit="BRL/USD",
        frequency="Diaria",
        description="Taxa de cambio livre dolar americano venda (BCB SGS 1).",
    ),
    BcbSeriesSpec(
        series_id=20539,
        code="credito_saldo_total",
        name="Saldo Carteira de Credito Total SFN (R$ mi)",
        category="Credito",
        unit="R$ milhoes",
        frequency="Mensal",
        description="Saldo em final de periodo da carteira de credito do SFN total (BCB SGS 20539).",
    ),
    BcbSeriesSpec(
        series_id=20540,
        code="credito_saldo_pj",
        name="Saldo Carteira de Credito PJ (R$ mi)",
        category="Credito",
        unit="R$ milhoes",
        frequency="Mensal",
        description="Saldo da carteira de credito Pessoas Juridicas total (BCB SGS 20540).",
    ),
    BcbSeriesSpec(
        series_id=20541,
        code="credito_saldo_pf",
        name="Saldo Carteira de Credito PF (R$ mi)",
        category="Credito",
        unit="R$ milhoes",
        frequency="Mensal",
        description="Saldo da carteira de credito Pessoas Fisicas total (BCB SGS 20541).",
    ),
    BcbSeriesSpec(
        series_id=21082,
        code="inadimplencia_total",
        name="Inadimplencia Credito Total (% >90d)",
        category="Risco de Credito",
        unit="%",
        frequency="Mensal",
        description="Percentual da carteira de credito total com atraso superior a 90 dias (BCB SGS 21082).",
    ),
    BcbSeriesSpec(
        series_id=21083,
        code="inadimplencia_pj",
        name="Inadimplencia Credito PJ (% >90d)",
        category="Risco de Credito",
        unit="%",
        frequency="Mensal",
        description="Percentual da carteira de credito PJ com atraso superior a 90 dias (BCB SGS 21083).",
    ),
    BcbSeriesSpec(
        series_id=21084,
        code="inadimplencia_pf",
        name="Inadimplencia Credito PF (% >90d)",
        category="Risco de Credito",
        unit="%",
        frequency="Mensal",
        description="Percentual da carteira de credito PF com atraso superior a 90 dias (BCB SGS 21084).",
    ),
    BcbSeriesSpec(
        series_id=29037,
        code="endividamento_familias",
        name="Endividamento das Familias (% Renda 12m)",
        category="Risco de Credito",
        unit="% renda",
        frequency="Mensal",
        description="Endividamento das familias com o SFN em relacao a renda acumulada de 12 meses (BCB SGS 29037).",
    ),
)

DEFAULT_START_DATE_BR = "01/01/2018"

IBGE_ENDPOINTS: dict[str, str] = {
    "ufs": "https://servicodados.ibge.gov.br/api/v1/localidades/estados",
    "populacao_uf": "https://apisidra.ibge.gov.br/values/t/6579/n3/all/v/9324/p/last%206",
    "ipca_rm": "https://apisidra.ibge.gov.br/values/t/7060/n7/all/v/63/p/last%2060/c315/7169,7170,7445,7625",
    "ipca_br_grupos": "https://apisidra.ibge.gov.br/values/t/7060/n1/all/v/63/p/last%2060/c315/7169,7170,7445,7486,7558,7625,7660,7712,7766,7786",
}
