from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import duckdb
import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy import stats

from src.config import CHARTS_DIR, DOCS_DIR, DUCKDB_PATH

PALETTE = {
    "brand": "#0f766e",
    "accent": "#0284c7",
    "alert": "#e11d48",
    "amber": "#d97706",
    "slate": "#475569",
    "grid": "#e2e8f0",
    "bg": "#ffffff",
}


def configure_matplotlib_style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": PALETTE["bg"],
            "axes.facecolor": PALETTE["bg"],
            "axes.edgecolor": "#cbd5e1",
            "axes.linewidth": 0.8,
            "axes.grid": True,
            "grid.color": PALETTE["grid"],
            "grid.linestyle": "--",
            "grid.alpha": 0.7,
            "font.family": "DejaVu Sans",
            "axes.titlesize": 13,
            "axes.titleweight": "bold",
            "axes.labelsize": 10,
            "xtick.labelsize": 9,
            "ytick.labelsize": 9,
            "legend.frameon": True,
            "legend.facecolor": "#f8fafc",
            "legend.edgecolor": "#e2e8f0",
        }
    )


def compute_cross_lag_table(macro: pd.DataFrame, max_lag: int = 18) -> pd.DataFrame:
    """Calcula correlacoes de Pearson e Spearman entre Selic(t - lag) e Inadimplencia PF(t)."""
    rows: list[dict[str, Any]] = []
    for lag in range(0, max_lag + 1):
        selic_shifted = macro["selic_meta_eom_pct"].shift(lag)
        mask = selic_shifted.notna() & macro["inadimplencia_pf_pct"].notna()
        x = selic_shifted[mask]
        y = macro.loc[mask, "inadimplencia_pf_pct"]
        pearson_r, pearson_p = stats.pearsonr(x, y)
        spearman_rho, spearman_p = stats.spearmanr(x, y)
        rows.append(
            {
                "lag_months": lag,
                "n_obs": int(mask.sum()),
                "pearson_r": float(pearson_r),
                "pearson_p": float(pearson_p),
                "spearman_rho": float(spearman_rho),
                "spearman_p": float(spearman_p),
            }
        )
    return pd.DataFrame(rows)


def _milestone_indices(dates: pd.Series, valid_mask: pd.Series | None = None) -> list[int]:
    """Seleciona fechamentos anuais (dezembro) e o ultimo ponto valido da serie."""
    dt = pd.to_datetime(dates)
    mask = pd.Series(True, index=dates.index) if valid_mask is None else valid_mask.fillna(False)
    valid_pos = [int(i) for i in dates.index[mask]]
    if not valid_pos:
        return []
    picks = [i for i in valid_pos if dt.loc[i].month == 12]
    if valid_pos[-1] not in picks:
        picks.append(valid_pos[-1])
    return picks


def _annotate_line_pair(
    ax: plt.Axes,
    x_vals: pd.Series,
    y_top: pd.Series,
    y_bot: pd.Series,
    color_top: str,
    color_bot: str,
    indices: list[int],
    fmt: str = "{:.2f}%",
    min_gap: float = 1.6,
) -> None:
    """Adiciona marcadores e rotulos % nos marcos evitando colisao entre duas series."""
    for idx in indices:
        xt = x_vals.iloc[idx]
        vt = y_top.iloc[idx]
        vb = y_bot.iloc[idx]
        t_valid = pd.notna(vt)
        b_valid = pd.notna(vb)
        if t_valid:
            ax.scatter([xt], [vt], color=color_top, s=22, zorder=5, edgecolors="white", lw=0.6)
        if b_valid:
            ax.scatter([xt], [vb], color=color_bot, s=22, zorder=5, edgecolors="white", lw=0.6)

        if t_valid and b_valid:
            if abs(float(vt) - float(vb)) < min_gap:
                top_first = float(vt) >= float(vb)
                dy_t, va_t = (7, "bottom") if top_first else (-9, "top")
                dy_b, va_b = (-9, "top") if top_first else (7, "bottom")
            else:
                dy_t, va_t = (6, "bottom")
                dy_b, va_b = (-8, "top")
        else:
            dy_t, va_t = (6, "bottom")
            dy_b, va_b = (-8, "top")

        pill = {"boxstyle": "round,pad=0.14", "fc": "white", "ec": "none", "alpha": 0.82}
        if t_valid:
            ax.annotate(
                fmt.format(float(vt)),
                xy=(xt, float(vt)),
                xytext=(0, dy_t),
                textcoords="offset points",
                ha="center",
                va=va_t,
                fontsize=7.3,
                fontweight="bold",
                color=color_top,
                bbox=pill,
                zorder=6,
            )
        if b_valid:
            ax.annotate(
                fmt.format(float(vb)),
                xy=(xt, float(vb)),
                xytext=(0, dy_b),
                textcoords="offset points",
                ha="center",
                va=va_b,
                fontsize=7.3,
                fontweight="bold",
                color=color_bot,
                bbox=pill,
                zorder=6,
            )


def plot_macro_and_delinquency(macro: pd.DataFrame, out_path: Path) -> None:
    """Grafico 1: Politica monetaria, juro real ex-post e inadimplencia PF/PJ."""
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12.6, 8.2), sharex=True)
    dates = pd.to_datetime(macro["competence_month"])

    # Destaque visual de aperto monetario (>12%)
    tightening = macro["selic_meta_eom_pct"] > 12.0
    ax1.fill_between(
        dates,
        0,
        17.5,
        where=tightening,
        color="#fef2f2",
        alpha=0.9,
        label="Regime de Aperto (Selic > 12%)",
    )
    ax1.plot(dates, macro["selic_meta_eom_pct"], color=PALETTE["brand"], lw=2.4, label="Selic Meta (% a.a.)")
    ax1.plot(dates, macro["ipca_12m_pct"], color=PALETTE["amber"], lw=2.0, label="IPCA Acum. 12M (%)")
    ax1.plot(
        dates,
        macro["juro_real_ex_post_pct"],
        color=PALETTE["accent"],
        lw=2.0,
        ls="--",
        label="Juro Real Ex-Post (% a.a.)",
    )
    ax1.axhline(0, color="#64748b", lw=0.8)

    picks_top = _milestone_indices(dates)
    pill = {"boxstyle": "round,pad=0.14", "fc": "white", "ec": "none", "alpha": 0.84}
    for idx in picks_top:
        dt_x = dates.iloc[idx]
        s_val = macro["selic_meta_eom_pct"].iloc[idx]
        i_val = macro["ipca_12m_pct"].iloc[idx]
        r_val = macro["juro_real_ex_post_pct"].iloc[idx]
        pts = [("selic", float(s_val), PALETTE["brand"])]
        if pd.notna(i_val):
            pts.append(("ipca", float(i_val), PALETTE["amber"]))
        if pd.notna(r_val):
            pts.append(("real", float(r_val), PALETTE["accent"]))
        pts.sort(key=lambda item: item[1])

        placed_y: list[float] = []
        for idx_pt, (_, val, col) in enumerate(pts):
            ax1.scatter([dt_x], [val], color=col, s=22, zorder=5, edgecolors="white", lw=0.6)
            if len(pts) == 3 and idx_pt == 1 and abs(pts[2][1] - val) < 1.5 and abs(val - pts[0][1]) > 2.0:
                dy, va = (-9, "top")
            else:
                dy = 6 if val >= 0 else -8
                va = "bottom" if val >= 0 else "top"
                if placed_y and abs(val - placed_y[-1]) < 1.8:
                    dy = 12 if va == "bottom" else -12
            ax1.annotate(
                f"{val:.2f}%",
                xy=(dt_x, val),
                xytext=(0, dy),
                textcoords="offset points",
                ha="center",
                va=va,
                fontsize=7.2,
                fontweight="bold",
                color=col,
                bbox=pill,
                zorder=6,
            )
            placed_y.append(val)

    ax1.set_title("Brasil (2018-2026): Ciclo Monetario, Inflacao 12M e Juro Real Ex-Post", loc="left")
    ax1.set_ylabel("Taxa (% a.a. / % 12M)")
    ax1.set_ylim(-6.2, 17.6)
    ax1.legend(loc="upper left", ncol=2, fontsize=8.5)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.plot(dates, macro["inadimplencia_pf_pct"], color=PALETTE["alert"], lw=2.4, label="Inadimplencia PF >90d (%)")
    ax2.plot(dates, macro["inadimplencia_pj_pct"], color=PALETTE["slate"], lw=2.0, label="Inadimplencia PJ >90d (%)")
    _annotate_line_pair(
        ax2,
        dates,
        macro["inadimplencia_pf_pct"],
        macro["inadimplencia_pj_pct"],
        PALETTE["alert"],
        PALETTE["slate"],
        picks_top,
        fmt="{:.2f}%",
        min_gap=0.7,
    )
    ax2.set_ylim(1.0, 7.0)

    ax2_r = ax2.twinx()
    ax2_r.plot(
        dates,
        macro["endividamento_familias_pct"],
        color="#7c3aed",
        lw=1.8,
        alpha=0.85,
        ls=":",
        label="Endividamento Familias (% Renda 12m)",
    )
    endiv_picks = _milestone_indices(dates, macro["endividamento_familias_pct"].notna())
    if endiv_picks:
        last_e = endiv_picks[-1]
        ev = float(macro["endividamento_familias_pct"].iloc[last_e])
        ax2_r.scatter([dates.iloc[last_e]], [ev], color="#7c3aed", s=26, zorder=5)
        ax2_r.annotate(
            f"{ev:.1f}%",
            xy=(dates.iloc[last_e], ev),
            xytext=(-6, 6),
            textcoords="offset points",
            ha="right",
            va="bottom",
            fontsize=7.5,
            fontweight="bold",
            color="#7c3aed",
            bbox=pill,
        )
    ax2_r.grid(False)
    ax2_r.set_ylabel("Endividamento Familias (% Renda)", color="#7c3aed")
    ax2_r.tick_params(axis="y", colors="#7c3aed")

    ax2.set_title("Transmissao no Credito: Inadimplencia PF vs PJ (>90 dias) e Endividamento", loc="left")
    ax2.set_ylabel("Inadimplencia (%)")
    ax2.xaxis.set_major_locator(mdates.YearLocator())
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    lines1, labels1 = ax2.get_legend_handles_labels()
    lines2, labels2 = ax2_r.get_legend_handles_labels()
    ax2.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=8.5)
    ax2.spines["top"].set_visible(False)
    ax2_r.spines["top"].set_visible(False)

    fig.text(0.01, 0.01, "Fonte: Banco Central do Brasil (SGS 432, 433, 21083, 21084, 29037) | Camada Gold DuckDB", fontsize=8, color="#64748b")
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    fig.savefig(out_path, dpi=220)
    plt.close(fig)


def plot_monetary_lag_analysis(macro: pd.DataFrame, lags_df: pd.DataFrame, out_path: Path) -> None:
    """Grafico 2: Analise de defasagem Selic -> Inadimplencia PF (curva de lags + scatter no pico)."""
    best_row = lags_df.loc[lags_df["spearman_rho"].idxmax()]
    best_lag = int(best_row["lag_months"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.3))

    ax1.plot(lags_df["lag_months"], lags_df["spearman_rho"], marker="o", color=PALETTE["brand"], lw=2.3, label="Spearman rho")
    ax1.plot(lags_df["lag_months"], lags_df["pearson_r"], marker="s", color=PALETTE["accent"], lw=2.0, ls="--", label="Pearson r")
    ax1.axvline(best_lag, color=PALETTE["alert"], ls=":", lw=1.6)
    pill = {"boxstyle": "round,pad=0.14", "fc": "white", "ec": "none", "alpha": 0.85}
    for k in (0, 3, 7, 12, 18):
        row_k = lags_df.loc[lags_df["lag_months"] == k].iloc[0]
        sp_v = float(row_k["spearman_rho"])
        pe_v = float(row_k["pearson_r"])
        sp_above = sp_v >= pe_v
        ax1.annotate(
            f"{sp_v:.2f}",
            xy=(k, sp_v),
            xytext=(0, 7 if sp_above else -9),
            textcoords="offset points",
            ha="center",
            va="bottom" if sp_above else "top",
            fontsize=7.3,
            fontweight="bold",
            color=PALETTE["brand"],
            bbox=pill,
        )
        ax1.annotate(
            f"{pe_v:.2f}",
            xy=(k, pe_v),
            xytext=(0, -9 if sp_above else 7),
            textcoords="offset points",
            ha="center",
            va="top" if sp_above else "bottom",
            fontsize=7.3,
            fontweight="bold",
            color=PALETTE["accent"],
            bbox=pill,
        )
    ax1.annotate(
        f"Pico em {best_lag} meses\nrho = {best_row['spearman_rho']:.3f}",
        xy=(best_lag, best_row["spearman_rho"]),
        xytext=(best_lag + 1.0, 0.56),
        arrowprops={"arrowstyle": "->", "color": PALETTE["alert"], "lw": 1.3},
        bbox={"boxstyle": "round,pad=0.32", "fc": "white", "ec": PALETTE["alert"], "alpha": 0.94},
        fontsize=8.5,
        fontweight="bold",
        color=PALETTE["alert"],
    )
    ax1.set_title("Correlacao Cruzada: Selic(t - k) vs Inadimplencia PF(t)", loc="left")
    ax1.set_xlabel("Defasagem k (meses)")
    ax1.set_ylabel("Coeficiente de Correlacao")
    ax1.set_xticks(range(0, 19, 3))
    ax1.set_ylim(0.42, 0.97)
    ax1.legend(loc="lower left", fontsize=8.5)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    shifted = macro["selic_meta_eom_pct"].shift(best_lag)
    valid = shifted.notna() & macro["inadimplencia_pf_pct"].notna()
    x = shifted[valid]
    y = macro.loc[valid, "inadimplencia_pf_pct"]
    regimes = macro.loc[valid, "regime_monetario"]

    regime_colors = {
        "Aperto (>12%)": PALETTE["alert"],
        "Moderado (8%-12%)": PALETTE["amber"],
        "Estimulo (<=8%)": PALETTE["brand"],
    }
    for reg_name, col in regime_colors.items():
        idx = regimes == reg_name
        ax2.scatter(x[idx], y[idx], color=col, alpha=0.82, s=46, edgecolors="white", lw=0.6, label=reg_name)

    slope, intercept, r_val, _, _ = stats.linregress(x, y)
    x_line = np.linspace(float(x.min()), float(x.max()), 100)
    ax2.plot(x_line, intercept + slope * x_line, color="#0f172a", lw=1.8, ls="--", label="Tendencia Linear")
    ax2.text(
        0.97,
        0.06,
        f"OLS: y = {intercept:.2f} + {slope:.3f}x\nR2 = {r_val ** 2:.3f}",
        transform=ax2.transAxes,
        ha="right",
        va="bottom",
        fontsize=8.2,
        fontweight="bold",
        color="#0f172a",
        bbox={"boxstyle": "round,pad=0.3", "fc": "#f8fafc", "ec": "#cbd5e1", "alpha": 0.94},
    )

    ax2.set_title(f"Dispersao no Pico da Defasagem (Selic t-{best_lag}m vs PF t)", loc="left")
    ax2.set_xlabel(f"Selic Meta {best_lag} meses antes (% a.a.)")
    ax2.set_ylabel("Inadimplencia PF Atual (%)")
    ax2.legend(loc="upper left", fontsize=8.5)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.text(0.01, 0.01, "Nota: Correlacao nao implica causalidade isolada, mas quantifica a janela de transmicao empirica.", fontsize=8, color="#64748b")
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    fig.savefig(out_path, dpi=220)
    plt.close(fig)


def plot_regional_inflation(reg_df: pd.DataFrame, grupos_df: pd.DataFrame, out_path: Path) -> None:
    """Grafico 3: Inflacao acumulada 5 anos nas 10 RMs vs Media Brasil e volatilidade."""
    geral = reg_df[reg_df["category_code"] == "7169"].copy()
    rm_summary = (
        geral.groupby(["rm_name", "uf_sigla", "region_name"])
        .agg(
            ipca_acum_5a=("ipca_mensal_pct", lambda s: (np.prod(1.0 + s / 100.0) - 1.0) * 100.0),
            vol_mensal=("ipca_mensal_pct", "std"),
        )
        .reset_index()
        .sort_values("ipca_acum_5a", ascending=True)
    )
    br_geral = grupos_df[grupos_df["category_code"] == "7169"]
    br_acum = (np.prod(1.0 + br_geral["ipca_brasil_mensal_pct"] / 100.0) - 1.0) * 100.0

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.0, 5.5), gridspec_kw={"width_ratios": [1.3, 1.0]})

    colors = [PALETTE["alert"] if v > br_acum else PALETTE["brand"] for v in rm_summary["ipca_acum_5a"]]
    labels = [f"{r.rm_name} ({r.uf_sigla})" for r in rm_summary.itertuples()]
    bars = ax1.barh(labels, rm_summary["ipca_acum_5a"], color=colors, height=0.66)
    ax1.axvline(br_acum, color="#0f172a", ls="--", lw=1.6, zorder=2, label=f"Media Brasil: {br_acum:.2f}%")
    bar_pill = {"boxstyle": "round,pad=0.12", "fc": "white", "ec": "none", "alpha": 0.88}
    for bar, val in zip(bars, rm_summary["ipca_acum_5a"]):
        ax1.text(
            val + 0.4,
            bar.get_y() + bar.get_height() / 2,
            f"{val:.2f}%",
            va="center",
            fontsize=8.3,
            fontweight="bold",
            bbox=bar_pill,
            zorder=5,
        )

    ax1.set_title("IPCA Acumulado em 5 Anos por Regiao Metropolitana", loc="left")
    ax1.set_xlabel("Inflacao Acumulada (%)")
    ax1.set_xlim(0, float(rm_summary["ipca_acum_5a"].max()) * 1.19)
    ax1.legend(loc="lower right", fontsize=8.5)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Top 10 grupos no Brasil
    grp_summary = (
        grupos_df.groupby(["category_code", "category_name"])
        .agg(acum_5a=("ipca_brasil_mensal_pct", lambda s: (np.prod(1.0 + s / 100.0) - 1.0) * 100.0))
        .reset_index()
        .sort_values("acum_5a", ascending=True)
    )
    grp_colors = [
        "#0f172a" if r.category_code == "7169" else (PALETTE["amber"] if r.acum_5a > br_acum else PALETTE["accent"])
        for r in grp_summary.itertuples()
    ]
    bars2 = ax2.barh(grp_summary["category_name"], grp_summary["acum_5a"], color=grp_colors, height=0.66)
    for bar, val in zip(bars2, grp_summary["acum_5a"]):
        ax2.text(val + 0.45, bar.get_y() + bar.get_height() / 2, f"{val:.2f}%", va="center", fontsize=8.2, fontweight="bold")

    ax2.set_title("IPCA 5 Anos por Grupo (Brasil)", loc="left")
    ax2.set_xlabel("Inflacao Acumulada 5 Anos (%)")
    ax2.set_xlim(0, float(grp_summary["acum_5a"].max()) * 1.22)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.text(0.01, 0.01, "Fonte: IBGE SIDRA Tabela 7060 (nov/2021 a out/2026 - 60 meses) | Camada Gold DuckDB", fontsize=8, color="#64748b")
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    fig.savefig(out_path, dpi=220)
    plt.close(fig)


def plot_credit_growth_and_regimes(macro: pd.DataFrame, out_path: Path) -> None:
    """Grafico 4: Expansao YoY do credito PF vs PJ e resumo estatistico por regime monetario."""
    dates = pd.to_datetime(macro["competence_month"])
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.0, 5.2), gridspec_kw={"width_ratios": [1.35, 1.05]})

    ax1.plot(dates, macro["credito_pf_yoy_pct"], color=PALETTE["brand"], lw=2.3, label="Credito PF YoY (%)")
    ax1.plot(dates, macro["credito_pj_yoy_pct"], color=PALETTE["accent"], lw=2.0, label="Credito PJ YoY (%)")
    ax1.axhline(0, color="#64748b", lw=0.8)

    yoy_picks = _milestone_indices(dates, macro["credito_pf_yoy_pct"].notna())
    _annotate_line_pair(
        ax1,
        dates,
        macro["credito_pf_yoy_pct"],
        macro["credito_pj_yoy_pct"],
        PALETTE["brand"],
        PALETTE["accent"],
        yoy_picks,
        fmt="{:.1f}%",
        min_gap=2.2,
    )

    ax1.set_title("Crescimento Anual (YoY) da Carteira de Credito SFN", loc="left")
    ax1.set_ylabel("Variacao 12 Meses (%)")
    ax1.set_ylim(-3.5, 25.8)
    ax1.xaxis.set_major_locator(mdates.YearLocator())
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax1.legend(loc="upper right", fontsize=8.5)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    order = ["Estimulo (<=8%)", "Moderado (8%-12%)", "Aperto (>12%)"]
    summary = (
        macro.groupby("regime_monetario")[["juro_real_ex_post_pct", "inadimplencia_pf_pct", "inadimplencia_pj_pct"]]
        .mean()
        .reindex(order)
    )
    x = np.arange(len(order))
    width = 0.27
    b1 = ax2.bar(x - width, summary["juro_real_ex_post_pct"], width, label="Juro Real Medio (%)", color=PALETTE["accent"])
    b2 = ax2.bar(x, summary["inadimplencia_pf_pct"], width, label="Inadimpl. PF Media (%)", color=PALETTE["alert"])
    b3 = ax2.bar(x + width, summary["inadimplencia_pj_pct"], width, label="Inadimpl. PJ Media (%)", color=PALETTE["slate"])

    for bars in (b1, b2, b3):
        for bar in bars:
            val = float(bar.get_height())
            ax2.annotate(
                f"{val:.2f}%",
                xy=(bar.get_x() + bar.get_width() / 2, val),
                xytext=(0, 4 if val >= 0 else -5),
                textcoords="offset points",
                ha="center",
                va="bottom" if val >= 0 else "top",
                fontsize=7.3,
                fontweight="bold",
                color="#0f172a",
            )

    ax2.axhline(0, color="#64748b", lw=0.8)
    ax2.set_xticks(x)
    ax2.set_xticklabels(["Estimulo\n(<=8%)", "Moderado\n(8-12%)", "Aperto\n(>12%)"])
    ax2.set_ylim(-1.6, 9.6)
    ax2.set_title("Medias por Regime Monetario", loc="left")
    ax2.set_ylabel("Taxa Media (%)")
    ax2.legend(loc="upper left", fontsize=8)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.text(0.01, 0.01, "Fonte: BCB SGS (20540, 20541, 21083, 21084) | Camada Gold DuckDB", fontsize=8, color="#64748b")
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    fig.savefig(out_path, dpi=220)
    plt.close(fig)


def _plotly_milestone_texts(dates: pd.Series, values: pd.Series, fmt: str = "{:.2f}%") -> list[str | None]:
    picks = set(_milestone_indices(dates, values.notna()))
    return [fmt.format(float(v)) if (i in picks and pd.notna(v)) else None for i, v in enumerate(values)]


def generate_interactive_plotly_report(
    macro: pd.DataFrame,
    lags_df: pd.DataFrame,
    reg_df: pd.DataFrame,
    out_path: Path,
) -> None:
    """Gera dashboard HTML interativo standalone com Plotly conectado aos dados Gold."""
    geral_rm = reg_df[reg_df["category_code"] == "7169"]
    rm_acum = (
        geral_rm.groupby("rm_name")["ipca_mensal_pct"]
        .apply(lambda s: (np.prod(1.0 + s / 100.0) - 1.0) * 100.0)
        .sort_values(ascending=True)
    )

    fig = make_subplots(
        rows=2,
        cols=2,
        subplot_titles=(
            "Selic Meta, IPCA 12M e Juro Real Ex-Post (%)",
            "Inadimplencia PF vs PJ (>90 dias)",
            "Defasagem Monetaria: Correlacao Selic(t-k) -> Inadimpl. PF",
            "IPCA Acumulado 5 Anos por Regiao Metropolitana (%)",
        ),
        vertical_spacing=0.14,
        horizontal_spacing=0.1,
    )

    dates = pd.Series(macro["competence_month"])
    fig.add_trace(
        go.Scatter(
            x=macro["competence_month"],
            y=macro["selic_meta_eom_pct"],
            name="Selic Meta",
            mode="lines+text",
            text=_plotly_milestone_texts(dates, macro["selic_meta_eom_pct"]),
            textposition="top center",
            textfont={"size": 10},
            line={"color": "#0f766e", "width": 2.5},
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(x=macro["competence_month"], y=macro["ipca_12m_pct"], name="IPCA 12M", line={"color": "#d97706", "width": 2}),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(x=macro["competence_month"], y=macro["juro_real_ex_post_pct"], name="Juro Real Ex-Post", line={"color": "#0284c7", "dash": "dash"}),
        row=1,
        col=1,
    )

    fig.add_trace(
        go.Scatter(
            x=macro["competence_month"],
            y=macro["inadimplencia_pf_pct"],
            name="Inadimplencia PF",
            mode="lines+text",
            text=_plotly_milestone_texts(dates, macro["inadimplencia_pf_pct"]),
            textposition="top center",
            textfont={"size": 10},
            line={"color": "#e11d48", "width": 2.5},
        ),
        row=1,
        col=2,
    )
    fig.add_trace(
        go.Scatter(
            x=macro["competence_month"],
            y=macro["inadimplencia_pj_pct"],
            name="Inadimplencia PJ",
            mode="lines+text",
            text=_plotly_milestone_texts(dates, macro["inadimplencia_pj_pct"]),
            textposition="bottom center",
            textfont={"size": 10},
            line={"color": "#475569", "width": 2},
        ),
        row=1,
        col=2,
    )

    fig.add_trace(
        go.Bar(
            x=lags_df["lag_months"],
            y=lags_df["spearman_rho"],
            name="Spearman rho",
            marker_color="#0f766e",
            text=[f"{v:.2f}" for v in lags_df["spearman_rho"]],
            textposition="outside",
            textfont={"size": 9},
        ),
        row=2,
        col=1,
    )

    fig.add_trace(
        go.Bar(
            x=rm_acum.values,
            y=rm_acum.index,
            orientation="h",
            name="IPCA 5A (%)",
            marker_color="#0284c7",
            text=[f"{v:.2f}%" for v in rm_acum.values],
            textposition="outside",
        ),
        row=2,
        col=2,
    )
    fig.update_xaxes(range=[0, float(rm_acum.max()) * 1.2], row=2, col=2)
    fig.update_yaxes(range=[0, 1.05], row=2, col=1)

    fig.update_layout(
        title="Brasil Macro & Credito Lakehouse - Painel Analitico Interativo (Gold Layer)",
        template="plotly_white",
        height=820,
        hovermode="x unified",
        legend={"orientation": "h", "y": -0.08},
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(str(out_path), include_plotlyjs="cdn")


def run_charts(duckdb_path: Path = DUCKDB_PATH, charts_dir: Path = CHARTS_DIR, docs_dir: Path = DOCS_DIR) -> dict[str, Path]:
    configure_matplotlib_style()
    charts_dir.mkdir(parents=True, exist_ok=True)
    docs_dir.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(duckdb_path), read_only=True)
    try:
        macro = con.execute("SELECT * FROM gold.fct_macro_credit_monthly ORDER BY competence_month").fetchdf()
        reg_df = con.execute("SELECT * FROM gold.fct_regional_inflation_monthly ORDER BY competence_month").fetchdf()
        grupos_df = con.execute("SELECT * FROM gold.fct_ipca_grupos_brasil_monthly ORDER BY competence_month").fetchdf()
    finally:
        con.close()

    lags_df = compute_cross_lag_table(macro, max_lag=18)

    outputs = {
        "macro_inadimplencia": charts_dir / "01_selic_juro_real_inadimplencia.png",
        "defasagem_lags": charts_dir / "02_defasagem_monetaria_lags.png",
        "inflacao_regional": charts_dir / "03_inflacao_regional_rms.png",
        "credito_regimes": charts_dir / "04_pressao_grupos_credito.png",
        "plotly_html": docs_dir / "relatorio_interativo.html",
    }

    plot_macro_and_delinquency(macro, outputs["macro_inadimplencia"])
    plot_monetary_lag_analysis(macro, lags_df, outputs["defasagem_lags"])
    plot_regional_inflation(reg_df, grupos_df, outputs["inflacao_regional"])
    plot_credit_growth_and_regimes(macro, outputs["credito_regimes"])
    generate_interactive_plotly_report(macro, lags_df, reg_df, outputs["plotly_html"])
    return outputs


def main() -> int:
    outputs = run_charts()
    for name, path in outputs.items():
        print(f"[CHART OK] {name}: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
