from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.config import (
    BCB_SERIES,
    BRONZE_DIR,
    DEFAULT_START_DATE_BR,
    IBGE_ENDPOINTS,
)

EXPECTED_BRONZE_FILES = (
    "indicator_catalog.parquet",
    "bcb_series.parquet",
    "ibge_ufs.parquet",
    "ibge_populacao_uf.parquet",
    "ibge_ipca_rm.parquet",
    "ibge_ipca_br_grupos.parquet",
)


def create_http_session() -> requests.Session:
    """Cria sessão HTTP resiliente com retry exponencial para APIs públicas BR."""
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=0.8,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update(
        {
            "User-Agent": "analytics-macro-credito-br/0.1 (data-engineering-portfolio)",
            "Accept": "application/json",
        }
    )
    return session


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_sidra_rows(payload: list[dict[str, Any]], dataset_name: str) -> pd.DataFrame:
    """Remove o cabeçalho descritivo [0] retornado pela API SIDRA e normaliza registros."""
    if not payload or len(payload) < 2:
        return pd.DataFrame()

    data_rows = payload[1:]
    records: list[dict[str, Any]] = []
    for row in data_rows:
        raw_val = str(row.get("V", "")).strip()
        if raw_val in ("", "-", "..", "...", "X"):
            numeric_val: str | None = None
        else:
            numeric_val = raw_val

        records.append(
            {
                "dataset": dataset_name,
                "territorial_level_code": str(row.get("NC", "")).strip(),
                "territorial_level_name": str(row.get("NN", "")).strip(),
                "unit_code": str(row.get("MC", "")).strip(),
                "unit_name": str(row.get("MN", "")).strip(),
                "territory_code": str(row.get("D1C", "")).strip(),
                "territory_name": str(row.get("D1N", "")).strip(),
                "variable_code": str(row.get("D2C", "")).strip(),
                "variable_name": str(row.get("D2N", "")).strip(),
                "period_code": str(row.get("D3C", "")).strip(),
                "period_label": str(row.get("D3N", "")).strip(),
                "category_code": str(row.get("D4C", "")).strip(),
                "category_name": str(row.get("D4N", "")).strip(),
                "raw_value": numeric_val,
            }
        )
    return pd.DataFrame(records)


def normalize_ibge_ufs(payload: list[dict[str, Any]]) -> pd.DataFrame:
    """Normaliza resposta de localidades/estados do IBGE em tabela plana Bronze."""
    records: list[dict[str, Any]] = []
    for row in payload:
        regiao = row.get("regiao") or {}
        records.append(
            {
                "uf_code": str(row.get("id", "")).strip(),
                "uf_sigla": str(row.get("sigla", "")).strip(),
                "uf_name": str(row.get("nome", "")).strip(),
                "region_code": str(regiao.get("id", "")).strip(),
                "region_sigla": str(regiao.get("sigla", "")).strip(),
                "region_name": str(regiao.get("nome", "")).strip(),
            }
        )
    return pd.DataFrame(records)


def fetch_bcb_series(
    session: requests.Session,
    start_date_br: str = DEFAULT_START_DATE_BR,
) -> pd.DataFrame:
    """Coleta todas as séries configuradas no BCB SGS em formato longo Bronze."""
    frames: list[pd.DataFrame] = []
    extracted_at = datetime.now(timezone.utc).isoformat()

    for spec in BCB_SERIES:
        url = (
            f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{spec.series_id}/dados"
            f"?formato=json&dataInicial={start_date_br}"
        )
        resp = session.get(url, timeout=25)
        resp.raise_for_status()
        payload = resp.json()
        if not isinstance(payload, list):
            raise ValueError(f"Resposta inesperada do BCB para serie {spec.series_id}")

        df = pd.DataFrame(payload)
        if df.empty:
            continue
        df["series_id"] = spec.series_id
        df["series_code"] = spec.code
        df["source_url"] = url
        df["extracted_at_utc"] = extracted_at
        df = df.rename(columns={"data": "raw_date", "valor": "raw_value"})
        frames.append(df[["series_id", "series_code", "raw_date", "raw_value", "source_url", "extracted_at_utc"]])

    if not frames:
        return pd.DataFrame(
            columns=["series_id", "series_code", "raw_date", "raw_value", "source_url", "extracted_at_utc"]
        )
    return pd.concat(frames, ignore_index=True)


def build_indicator_catalog() -> pd.DataFrame:
    """Gera tabela de metadados dos indicadores monitorados para enriquecer dim_indicator."""
    rows = [
        {
            "indicator_id": spec.series_id,
            "indicator_code": spec.code,
            "indicator_name": spec.name,
            "category": spec.category,
            "unit": spec.unit,
            "frequency": spec.frequency,
            "source_system": "BCB SGS",
            "description": spec.description,
        }
        for spec in BCB_SERIES
    ]
    rows.extend(
        [
            {
                "indicator_id": 65799324,
                "indicator_code": "ibge_populacao_uf",
                "indicator_name": "Populacao Residente Estimada por UF",
                "category": "Demografia",
                "unit": "Habitantes",
                "frequency": "Anual",
                "source_system": "IBGE SIDRA (Tabela 6579)",
                "description": "Estimativas anuais da populacao residente por Unidade da Federacao.",
            },
            {
                "indicator_id": 706063,
                "indicator_code": "ibge_ipca_rm",
                "indicator_name": "IPCA Regional por Grupo e Regiao Metropolitana",
                "category": "Inflacao Regional",
                "unit": "% a.m.",
                "frequency": "Mensal",
                "source_system": "IBGE SIDRA (Tabela 7060)",
                "description": "Variacao mensal do IPCA nas Regioes Metropolitanas (Geral, Alimentacao, Habitacao e Transportes).",
            },
        ]
    )
    return pd.DataFrame(rows)


def verify_offline_bronze(bronze_dir: Path = BRONZE_DIR) -> dict[str, Any]:
    """Valida existência e contagem de linhas da camada Bronze pré-existente."""
    missing = [name for name in EXPECTED_BRONZE_FILES if not (bronze_dir / name).exists()]
    if missing:
        raise FileNotFoundError(
            f"Arquivos Bronze ausentes no modo offline: {', '.join(missing)}"
        )

    summary: dict[str, Any] = {}
    for name in EXPECTED_BRONZE_FILES:
        path = bronze_dir / name
        df = pd.read_parquet(path)
        if df.empty:
            raise ValueError(f"Tabela Bronze vazia: {name}")
        summary[name] = {"rows": len(df), "sha256": sha256_file(path)}
    return summary


def run_extraction(
    bronze_dir: Path = BRONZE_DIR,
    start_date_br: str = DEFAULT_START_DATE_BR,
    offline: bool = False,
) -> dict[str, Any]:
    """Executa extração completa para Parquet na camada Bronze com manifesto de auditoria."""
    bronze_dir.mkdir(parents=True, exist_ok=True)
    if offline:
        return verify_offline_bronze(bronze_dir)

    session = create_http_session()
    extracted_at = datetime.now(timezone.utc).isoformat()

    catalog_df = build_indicator_catalog()
    bcb_df = fetch_bcb_series(session, start_date_br=start_date_br)

    ufs_resp = session.get(IBGE_ENDPOINTS["ufs"], timeout=20)
    ufs_resp.raise_for_status()
    ufs_df = normalize_ibge_ufs(ufs_resp.json())

    pop_resp = session.get(IBGE_ENDPOINTS["populacao_uf"], timeout=25)
    pop_resp.raise_for_status()
    pop_df = parse_sidra_rows(pop_resp.json(), "ibge_populacao_uf")

    ipca_rm_resp = session.get(IBGE_ENDPOINTS["ipca_rm"], timeout=25)
    ipca_rm_resp.raise_for_status()
    ipca_rm_df = parse_sidra_rows(ipca_rm_resp.json(), "ibge_ipca_rm")

    ipca_br_resp = session.get(IBGE_ENDPOINTS["ipca_br_grupos"], timeout=25)
    ipca_br_resp.raise_for_status()
    ipca_br_df = parse_sidra_rows(ipca_br_resp.json(), "ibge_ipca_br_grupos")

    outputs: dict[str, pd.DataFrame] = {
        "indicator_catalog.parquet": catalog_df,
        "bcb_series.parquet": bcb_df,
        "ibge_ufs.parquet": ufs_df,
        "ibge_populacao_uf.parquet": pop_df,
        "ibge_ipca_rm.parquet": ipca_rm_df,
        "ibge_ipca_br_grupos.parquet": ipca_br_df,
    }

    manifest_files: dict[str, Any] = {}
    for filename, df in outputs.items():
        if df.empty:
            raise ValueError(f"Extração retornou DataFrame vazio para {filename}")
        out_path = bronze_dir / filename
        df.to_parquet(out_path, index=False)
        manifest_files[filename] = {
            "rows": int(len(df)),
            "columns": list(df.columns),
            "sha256": sha256_file(out_path),
        }

    manifest = {
        "extracted_at_utc": extracted_at,
        "start_date_br": start_date_br,
        "files": manifest_files,
    }
    (bronze_dir / "extract_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return manifest_files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extrai séries oficiais BCB SGS e IBGE SIDRA para a camada Bronze."
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Valida e usa os arquivos Parquet Bronze já presentes no repositório.",
    )
    parser.add_argument(
        "--start-date",
        default=DEFAULT_START_DATE_BR,
        help="Data inicial no formato DD/MM/YYYY para séries do BCB SGS.",
    )
    args = parser.parse_args(argv)

    summary = run_extraction(start_date_br=args.start_date, offline=args.offline)
    for fname, meta in summary.items():
        print(f"[BRONZE OK] {fname}: {meta['rows']} linhas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
