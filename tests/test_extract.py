from pathlib import Path

import pytest

from src.extract_bronze import (
    EXPECTED_BRONZE_FILES,
    build_indicator_catalog,
    normalize_ibge_ufs,
    parse_sidra_rows,
    run_extraction,
)


def test_parse_sidra_rows_drops_header_and_maps_missing_values() -> None:
    payload = [
        {"NC": "Nível Territorial", "V": "Valor"},
        {
            "NC": "7",
            "NN": "Região Metropolitana",
            "MC": "2",
            "MN": "%",
            "V": "0.70",
            "D1C": "1501",
            "D1N": "Belém - PA",
            "D2C": "63",
            "D2N": "IPCA - Variação mensal",
            "D3C": "202610",
            "D3N": "outubro 2026",
            "D4C": "7169",
            "D4N": "Índice geral",
        },
        {
            "NC": "7",
            "NN": "Região Metropolitana",
            "MC": "2",
            "MN": "%",
            "V": "...",
            "D1C": "3501",
            "D1N": "São Paulo - SP",
            "D2C": "63",
            "D2N": "IPCA - Variação mensal",
            "D3C": "202610",
            "D3N": "outubro 2026",
            "D4C": "7169",
            "D4N": "Índice geral",
        },
    ]

    df = parse_sidra_rows(payload, "ibge_ipca_rm")
    assert len(df) == 2
    assert df.loc[0, "territory_code"] == "1501"
    assert df.loc[0, "raw_value"] == "0.70"
    assert df.loc[1, "raw_value"] is None


def test_normalize_ibge_ufs_flattens_region_fields() -> None:
    payload = [
        {
            "id": 52,
            "sigla": "GO",
            "nome": "Goiás",
            "regiao": {"id": 5, "sigla": "CO", "nome": "Centro-Oeste"},
        }
    ]
    df = normalize_ibge_ufs(payload)
    assert list(df.columns) == [
        "uf_code",
        "uf_sigla",
        "uf_name",
        "region_code",
        "region_sigla",
        "region_name",
    ]
    assert df.loc[0, "uf_sigla"] == "GO"
    assert df.loc[0, "region_name"] == "Centro-Oeste"


def test_indicator_catalog_contains_expected_sources() -> None:
    catalog = build_indicator_catalog()
    assert len(catalog) == 12
    assert set(catalog["source_system"]) == {
        "BCB SGS",
        "IBGE SIDRA (Tabela 6579)",
        "IBGE SIDRA (Tabela 7060)",
    }


def test_offline_verification_raises_when_files_missing(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        run_extraction(bronze_dir=tmp_path, offline=True)


def test_offline_verification_passes_with_complete_bronze(tmp_path: Path) -> None:
    import pandas as pd

    sample = pd.DataFrame({"col": [1, 2]})
    for name in EXPECTED_BRONZE_FILES:
        sample.to_parquet(tmp_path / name, index=False)

    summary = run_extraction(bronze_dir=tmp_path, offline=True)
    assert len(summary) == len(EXPECTED_BRONZE_FILES)
    assert all(meta["rows"] == 2 for meta in summary.values())
