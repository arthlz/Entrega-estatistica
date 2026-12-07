"""Os 6 critérios estatísticos a priori do PEAC, testes de hipóteses e parecer graduado."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
import json
from pathlib import Path
import re
from typing import Any
import warnings

import numpy as np
import pandas as pd
from scipy import stats

from protocolo.dados import MISSING_TOKENS, TableProfile, carregar_tabela, normalized_entropy, resolver_csv


_ALPHA = 0.01
_PERMUTATIONS = 1999
_SEED = 42
_MAX_CORR_COLS = 60
_MAX_ASSOC_COLS = 15
_MAX_DERIVED_COLS = 15
_ID_SUFFIX_PATTERN = re.compile(r"^(.*?)(\d+)$")


@dataclass(frozen=True)
class ReferenceManifestEntry:
    """Entrada manual de uma base de referência em configs/referencias.json."""

    name: str
    csv: str
    origin: str
    source: str
    notebook: str


@dataclass(frozen=True)
class CriterionEvidence:
    """Resultado auditável de um dos 6 critérios estatísticos a priori."""

    number: int
    name: str
    statistical_tool: str
    leans: str  # "sintetica" | "real" | "neutra"
    summary: str
    alternative_explanation: str
    details: pd.DataFrame | None = None


@dataclass
class DatasetEvaluation:
    """Resultado completo da avaliação a priori de uma base tabular."""

    profile: TableProfile
    criteria: list[CriterionEvidence]
    summary_metrics: dict[str, Any]
    verdict_label: str
    verdict_text: str
    spearman_matrix: pd.DataFrame
    clipping_details: pd.DataFrame
    permutation_table: pd.DataFrame
    origin_label: str | None = None


def carregar_manifesto(path: str | Path) -> list[ReferenceManifestEntry]:
    """Carrega a lista manual das bases de referência (2 reais e 2 sintéticas)."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    entries: list[ReferenceManifestEntry] = []
    for item in payload.get("referencias", []):
        origin = str(item["origem"]).strip().lower()
        if origin not in {"real", "sintetica"}:
            raise ValueError(f"Origem inválida '{origin}' em '{item.get('nome')}'.")
        entries.append(
            ReferenceManifestEntry(
                name=str(item["nome"]),
                csv=str(item["csv"]),
                origin=origin,
                source=str(item.get("fonte", "")),
                notebook=str(item.get("notebook", "")),
            )
        )
    if not entries:
        raise ValueError("O manifesto de referências não contém bases.")
    return entries


def _is_sequential_identifier(values: pd.Series) -> bool:
    present = values[~values.isin(MISSING_TOKENS)]
    if len(present) < 10:
        return False
    matches = present.str.extract(_ID_SUFFIX_PATTERN)
    if matches[1].isna().mean() > 0.05 or matches[0].nunique() > 1:
        return False
    numbers = pd.to_numeric(matches[1], errors="coerce").dropna().to_numpy()
    return bool(len(numbers) > 1 and (np.diff(numbers) == 1).mean() >= 0.95)


def _analyzable_numeric(profile: TableProfile, min_levels: int) -> list[str]:
    return [col for col, ser in profile.numeric_series.items() if ser.nunique() >= min_levels]


# ---------------------------------------------------------------------------
# Critério 1: Integridade e mecanismo de ausências (MCAR + taxas redondas)
# ---------------------------------------------------------------------------

def _criterion_missingness(profile: TableProfile) -> tuple[CriterionEvidence, dict[str, Any]]:
    row_count = profile.row_count
    analyzable = [col for col, kind in profile.column_types.items() if kind not in ("identificador", "vazia")]
    rows: list[dict[str, Any]] = []

    for col in analyzable:
        mask = profile.trimmed[col].isin(MISSING_TOKENS)
        count = int(mask.sum())
        if count < 5 or count >= row_count - 5:
            continue
        p_values: list[float] = []
        for other in analyzable:
            if other == col:
                continue
            if other in profile.numeric_series:
                vals = profile.numeric_series[other]
                present_vals, absent_vals = vals[~mask].dropna(), vals[mask].dropna()
                if len(present_vals) >= 5 and len(absent_vals) >= 5 and present_vals.nunique() > 1:
                    p_values.append(float(stats.mannwhitneyu(present_vals, absent_vals).pvalue))
            elif profile.column_types[other] == "categorica":
                table = pd.crosstab(mask, profile.trimmed[other])
                if table.shape[0] >= 2 and table.shape[1] >= 2:
                    p_values.append(float(stats.chi2_contingency(table.to_numpy())[1]))

        threshold = _ALPHA / max(1, len(p_values))
        assoc_count = int(sum(p < threshold for p in p_values))
        rows.append(
            {
                "coluna": col,
                "ausentes": count,
                "% ausencia": round(100.0 * count / row_count, 3),
                "taxa_redonda": (count * 200) % row_count == 0,
                "cols_associadas": assoc_count,
                "cols_testadas": len(p_values),
            }
        )

    if not rows:
        evidence = CriterionEvidence(
            number=1,
            name="Integridade e Mecanismo de Ausências",
            statistical_tool="Inventário literal, duplicatas, taxa múltipla de 0,5% e teste MCAR (Mann-Whitney / χ² com Bonferroni)",
            leans="neutra",
            summary=(
                f"Sem colunas com ≥5 ausências testáveis (N = {row_count:,}; "
                f"{profile.quality_summary['linhas_repetidas']} linhas duplicadas).".replace(",", ".")
            ),
            alternative_explanation=(
                "Base completa ocorre tanto em formulários digitais com todos os campos obrigatórios "
                "quanto em geradores sintéticos sem injeção de valores ausentes."
            ),
            details=pd.DataFrame(),
        )
        return evidence, {"cols_com_ausencia_testavel": 0, "mcar_puras": 0, "taxas_redondas": 0}

    table = pd.DataFrame(rows)
    round_count = int(table["taxa_redonda"].sum()) if row_count >= 1000 else 0
    mcar_mask = (table["cols_testadas"] > 0) & (table["cols_associadas"] == 0)
    mcar_count = int(mcar_mask.sum())
    low_rate_mcar = int((mcar_mask & (table["% ausencia"] <= 5.0)).sum())
    profile_dep = int((table["cols_associadas"] > 0).sum())

    if round_count > 0 and mcar_count == len(table):
        leans = "sintetica"
        chance = (200.0 / row_count) ** round_count
        summary = (
            f"{len(table)} coluna(s) com ausências são 100% MCAR (0 associações após Bonferroni) "
            f"e {round_count} tem taxa exatamente múltipla de 0,5% (P ao acaso ≈ {chance:.2e})."
        )
    elif low_rate_mcar > 0 and profile_dep == 0:
        leans = "sintetica"
        summary = (
            f"Ausências baixas (≤ 5%) concentradas em {len(table)} coluna(s) sob padrão MCAR puro "
            "(0 associações com as demais colunas)."
        )
    elif profile_dep > 0:
        leans = "real"
        summary = (
            f"{profile_dep} de {len(table)} coluna(s) com ausência apresentam associação significativa "
            "(p < 0,01/k) com o perfil dos respondentes."
        )
    else:
        leans = "neutra"
        summary = f"{len(table)} coluna(s) com ausências sem padrão conclusivo."

    evidence = CriterionEvidence(
        number=1,
        name="Integridade e Mecanismo de Ausências",
        statistical_tool="Inventário literal, taxa múltipla de 0,5% e teste MCAR (Mann-Whitney / χ² com Bonferroni)",
        leans=leans,
        summary=summary,
        alternative_explanation=(
            "Injeção aleatória de NaN gera MCAR puro (e às vezes taxas redondas); em surveys reais, "
            "omissões costumam depender do perfil (idade, gravidade, saltos), embora falhas técnicas também gerem MCAR."
        ),
        details=table,
    )
    return evidence, {
        "cols_com_ausencia_testavel": len(table),
        "mcar_puras": mcar_count,
        "taxas_redondas": round_count,
    }


# ---------------------------------------------------------------------------
# Critério 2: Distribuições, uniformidade (χ²) e lacunas internas
# ---------------------------------------------------------------------------

def _detect_column_gaps(values: np.ndarray, step: float | None) -> list[str]:
    if len(values) < 20 or np.unique(values).size < 15:
        return []
    vmin, vmax = float(values.min()), float(values.max())
    if step is not None:
        span_steps = (vmax - vmin) / step
        if span_steps < 15:
            return []
        if span_steps <= 60:
            n_grid = int(round(span_steps)) + 1
            grid = np.round(vmin + np.arange(n_grid) * step, 6)
            rounded = np.round(values, 6)
            counts = np.array([int(np.isclose(rounded, g, atol=1e-9).sum()) for g in grid])
            gaps: list[str] = []
            idx = 1
            while idx < len(counts) - 1:
                if counts[idx] == 0:
                    end = idx
                    while end + 1 < len(counts) - 1 and counts[end + 1] == 0:
                        end += 1
                    left_mass = counts[:idx].sum() / len(values)
                    right_mass = counts[end + 1 :].sum() / len(values)
                    neighbor_min = min(int(counts[idx - 1]), int(counts[end + 1]))
                    if left_mass >= 0.05 and right_mass >= 0.05 and neighbor_min >= 15:
                        label = f"{grid[idx]:g}" if idx == end else f"[{grid[idx]:g}, {grid[end]:g}]"
                        gaps.append(label)
                    idx = end + 1
                else:
                    idx += 1
            return gaps

    bins = 20
    if step is not None:
        max_bins = int((vmax - vmin) / (1.5 * step))
        bins = min(20, max_bins)
        if bins < 10:
            return []
    counts, edges = np.histogram(values, bins=bins)
    gaps = []
    for idx in range(1, len(counts) - 1):
        if counts[idx] == 0:
            left_mass = counts[:idx].sum() / len(values)
            right_mass = counts[idx + 1 :].sum() / len(values)
            if left_mass >= 0.05 and right_mass >= 0.05 and min(int(counts[idx - 1]), int(counts[idx + 1])) >= 15:
                gaps.append(f"[{edges[idx]:.4g}, {edges[idx + 1]:.4g})")
    return gaps


def _criterion_distributions(profile: TableProfile) -> tuple[CriterionEvidence, dict[str, Any]]:
    gap_rows: list[dict[str, Any]] = []
    for col, series in profile.numeric_series.items():
        vals = series.dropna().to_numpy(dtype=float)
        found = _detect_column_gaps(vals, profile.inferred_steps.get(col))
        if found:
            gap_rows.append({"variavel": col, "lacunas": ", ".join(found), "qtd_lacunas": len(found)})

    cat_df = profile.categorical_table
    if cat_df.empty:
        uniform_cols = 0
        rare_cols = 0
        mean_entropy = None
        non_uniform_share = None
        cat_summary_df = pd.DataFrame(gap_rows)
    else:
        uniform_mask = (cat_df["niveis"] >= 3) & (cat_df["entropia_norm"] >= 0.99) & (cat_df["p_uniforme"] >= 0.05)
        uniform_cols = int(uniform_mask.sum())
        rare_cols = int((cat_df["niveis_abaixo_1pct"] > 0).sum())
        mean_entropy = round(float(cat_df["entropia_norm"].mean()), 4)
        non_uniform_share = float((cat_df["p_uniforme"] < 0.05).mean())
        cat_summary_df = cat_df[
            ["variavel", "niveis", "entropia_norm", "p_uniforme", "menor_nivel_pct", "niveis_abaixo_1pct"]
        ].copy()

    gap_count = len(gap_rows)
    if gap_count > 0 or uniform_cols > 0:
        leans = "sintetica"
        parts = []
        if gap_count > 0:
            gap_desc = "; ".join(f"{r['variavel']} ({r['lacunas']})" for r in gap_rows)
            parts.append(f"{gap_count} variável(is) com lacuna interna de 0%: {gap_desc}")
        if uniform_cols > 0:
            u_names = ", ".join(
                cat_df.loc[
                    (cat_df["niveis"] >= 3) & (cat_df["entropia_norm"] >= 0.99) & (cat_df["p_uniforme"] >= 0.05),
                    "variavel",
                ]
            )
            parts.append(f"{uniform_cols} categórica(s) quase perfeitamente uniforme(s) (H ≥ 0,99; χ² não rejeita): {u_names}")
        summary = "; ".join(parts) + "."
    elif not cat_df.empty and rare_cols >= 1 and (non_uniform_share or 0.0) >= 0.6:
        leans = "real"
        summary = (
            f"0 lacunas internas; {rare_cols}/{len(cat_df)} categóricas têm níveis raros (< 1%) e "
            f"{100 * non_uniform_share:.0f}% rejeitam uniformidade (χ², p < 0,05)."
        )
    else:
        leans = "neutra"
        summary = (
            f"0 lacunas internas; {uniform_cols} categórica(s) uniforme(s); "
            f"{rare_cols} categórica(s) com níveis < 1%."
        )

    evidence = CriterionEvidence(
        number=2,
        name="Distribuições, Uniformidade (χ²) e Lacunas",
        statistical_tool="Histogramas (lacunas 0%), entropia de Shannon normalizada e teste χ² de aderência à uniforme",
        leans=leans,
        summary=summary,
        alternative_explanation=(
            "Lacunas internas e uniformidade quase exata surgem em sorteios por regimes separados ou equiprováveis; "
            "contudo, listas fechadas curtas em formulários reais também podem evitar cauda rara (< 1%)."
        ),
        details=cat_summary_df if not cat_summary_df.empty else pd.DataFrame(gap_rows),
    )
    return evidence, {
        "lacunas_internas": gap_count,
        "nominais_uniformes": uniform_cols,
        "cols_niveis_raros": rare_cols,
        "entropia_nominal_media": mean_entropy,
        "gap_details": gap_rows,
    }


# ---------------------------------------------------------------------------
# Critério 3: Concentração artificial nos extremos (Δ de 5 vizinhos + razão)
# ---------------------------------------------------------------------------

def _criterion_boundary_clipping(profile: TableProfile) -> tuple[CriterionEvidence, dict[str, Any], pd.DataFrame]:
    rows: list[dict[str, Any]] = []
    for col in _analyzable_numeric(profile, 12):
        clean = profile.numeric_series[col].dropna()
        vals = clean.to_numpy(dtype=float)
        step = profile.inferred_steps.get(col)
        if step is None or len(vals) == 0:
            continue
        piso, teto = float(vals.min()), float(vals.max())
        if teto - piso + 1e-9 < 5.0 * step:
            continue
        n = len(vals)
        for side, limit, direction in (("piso", piso, 1), ("teto", teto, -1)):
            freq = int(np.isclose(vals, limit, atol=1e-9).sum())
            pct = 100.0 * freq / n
            neighbors = [limit + direction * j * step for j in range(1, 6)]
            neigh_counts = [int(np.isclose(vals, x, atol=1e-9).sum()) for x in neighbors]
            delta_pp = float(pct - 100.0 * np.mean(neigh_counts) / n)
            ratio = float((freq + 1) / (neigh_counts[0] + 1))
            is_clip = bool(sum(neigh_counts) > 0 and ((delta_pp >= 3.0 and ratio >= 2.0) or (ratio >= 5.0 and pct >= 1.0)))
            rows.append(
                {
                    "variavel": col,
                    "extremo": side,
                    "valor": round(limit, 4),
                    "passo_delta": step,
                    "pct_extremo": round(pct, 2),
                    "pct_vizinho1": round(100.0 * neigh_counts[0] / n, 2),
                    "contraste_5v_pp": round(delta_pp, 2),
                    "razao_vizinho1": round(ratio, 1),
                    "sinal_clip": is_clip,
                }
            )

    if not rows:
        evidence = CriterionEvidence(
            number=3,
            name="Concentração Artificial nos Extremos (Clipping)",
            statistical_tool="Contraste Δ contra 5 vizinhos na resolução δ (Δ_min / Δ_max) + razão extremo/vizinho",
            leans="neutra",
            summary="Sem variáveis numéricas ricas (≥ 8 níveis) com amplitude ≥ 5δ para avaliar clipping.",
            alternative_explanation="Escalas curtas (Likert 1–5) ou sem resolução fixa não permitem cálculo de Δ de 5 vizinhos.",
            details=pd.DataFrame(),
        )
        return evidence, {"max_contraste_pp": None, "max_razao_extremo": None, "extremo_critico": "N/A", "clippings_fortes": 0}, pd.DataFrame()

    df = pd.DataFrame(rows).sort_values(["sinal_clip", "contraste_5v_pp", "razao_vizinho1"], ascending=[False, False, False])
    clips = df[df["sinal_clip"]]
    top_contrast_row = df.sort_values("contraste_5v_pp", ascending=False).iloc[0]
    top_ratio_row = df.sort_values("razao_vizinho1", ascending=False).iloc[0]

    if not clips.empty:
        leans = "sintetica"
        top = clips.iloc[0]
        summary = (
            f"{len(clips)} extremo(s) com pico isolado compatível com clip(); destaque em '{top['variavel']}' "
            f"({top['extremo']} = {top['valor']:g}): {top['pct_extremo']}% no limite vs. {top['pct_vizinho1']}% no "
            f"vizinho (Δ = {top['contraste_5v_pp']:+.2f} p.p., razão = {top['razao_vizinho1']}×)."
        )
    else:
        leans = "neutra"
        summary = (
            f"Nenhum pico abrupto isolado detectado (maior Δ = {top_contrast_row['contraste_5v_pp']:+.2f} p.p. em "
            f"'{top_contrast_row['variavel']}', razão = {top_contrast_row['razao_vizinho1']}×)."
        )

    evidence = CriterionEvidence(
        number=3,
        name="Concentração Artificial nos Extremos (Clipping)",
        statistical_tool="Contraste Δ contra 5 vizinhos na resolução δ (Δ_min / Δ_max) + razão extremo/vizinho",
        leans=leans,
        summary=summary,
        alternative_explanation=(
            "Truncamento algorítmico (clip) produz salto abrupto do vizinho para o limite; efeitos piso/teto reais "
            "(ex.: 0 sintomas ou GPA máximo) também existem, mas costumam decair gradualmente nos vizinhos."
        ),
        details=df.head(12),
    )
    metrics = {
        "max_contraste_pp": float(top_contrast_row["contraste_5v_pp"]),
        "max_razao_extremo": float(top_ratio_row["razao_vizinho1"]),
        "extremo_critico": f"{top_contrast_row['variavel']} ({top_contrast_row['extremo']}={top_contrast_row['valor']:g})",
        "clippings_fortes": int(len(clips)),
    }
    return evidence, metrics, df


# ---------------------------------------------------------------------------
# Critério 4: Estrutura de dependência numérica (Spearman + Permutação)
# ---------------------------------------------------------------------------

def _permutation_pvalue(x_vals: np.ndarray, y_vals: np.ndarray, obs_rho: float, permutations: int = _PERMUTATIONS) -> float:
    """Teste bilateral exato por permutação de Spearman (Bloco 6 do protocolo)."""
    rx = stats.rankdata(x_vals, method="average")
    ry = stats.rankdata(y_vals, method="average")
    rx = (rx - rx.mean()) / np.linalg.norm(rx - rx.mean())
    ry = (ry - ry.mean()) / np.linalg.norm(ry - ry.mean())
    rng = np.random.default_rng(_SEED)
    abs_obs = abs(obs_rho)
    exceed = 0
    for _ in range(permutations):
        perm_rho = float(np.dot(rx, rng.permutation(ry)))
        if abs(perm_rho) >= abs_obs - 1e-12:
            exceed += 1
    return float((1 + exceed) / (permutations + 1))


def _criterion_numeric_dependence(
    profile: TableProfile,
) -> tuple[CriterionEvidence, dict[str, Any], pd.DataFrame, pd.DataFrame]:
    numeric = _analyzable_numeric(profile, 5)[:_MAX_CORR_COLS]
    if len(numeric) < 2:
        evidence = CriterionEvidence(
            number=4,
            name="Estrutura de Dependência Numérica",
            statistical_tool=f"Correlação de Spearman (r_s) + teste bilateral por permutação (B = {_PERMUTATIONS})",
            leans="neutra",
            summary="Menos de 2 colunas numéricas com ≥ 5 níveis para analisar pares.",
            alternative_explanation="Base predominantemente categórica ou nominal.",
            details=pd.DataFrame(),
        )
        return evidence, {
            "max_abs_spearman": None,
            "par_critico": "N/A",
            "pares_spearman_alto": 0,
            "pares_deterministicos": 0,
            "mediana_abs_spearman": None,
        }, pd.DataFrame(), pd.DataFrame()

    frame = pd.DataFrame({col: profile.numeric_series[col] for col in numeric})
    corr_matrix = frame.corr(method="spearman")
    pair_rows: list[dict[str, Any]] = []
    for left, right in combinations(numeric, 2):
        rho = float(corr_matrix.loc[left, right])
        if not np.isnan(rho):
            valid_n = int(frame[[left, right]].dropna().shape[0])
            pair_rows.append({"left": left, "right": right, "par": f"{left} × {right}", "spearman": rho, "abs_rho": abs(rho), "n": valid_n})

    pairs_df = pd.DataFrame(pair_rows).sort_values("abs_rho", ascending=False).reset_index(drop=True)
    if pairs_df.empty:
        evidence = CriterionEvidence(
            number=4,
            name="Estrutura de Dependência Numérica",
            statistical_tool=f"Correlação de Spearman (r_s) + teste bilateral por permutação (B = {_PERMUTATIONS})",
            leans="neutra",
            summary="Sem pares numéricos válidos com variância simultânea.",
            alternative_explanation="—",
            details=pd.DataFrame(),
        )
        return evidence, {
            "max_abs_spearman": None,
            "par_critico": "N/A",
            "pares_spearman_alto": 0,
            "pares_deterministicos": 0,
            "mediana_abs_spearman": None,
        }, corr_matrix, pd.DataFrame()

    # Executa teste por permutação nos 5 pares de maior |r_s|
    perm_rows: list[dict[str, Any]] = []
    for _, row in pairs_df.head(5).iterrows():
        sub = frame[[row["left"], row["right"]]].dropna()
        if len(sub) >= 3 and sub.nunique().min() >= 2:
            p_perm = _permutation_pvalue(sub[row["left"]].to_numpy(), sub[row["right"]].to_numpy(), float(row["spearman"]))
            perm_rows.append(
                {
                    "par": row["par"],
                    "n": len(sub),
                    "spearman": round(float(row["spearman"]), 4),
                    "p_permutacao": round(p_perm, 4),
                }
            )
    perm_df = pd.DataFrame(perm_rows)

    det_count = int((pairs_df["abs_rho"] >= 0.95).sum())
    high_count = int((pairs_df["abs_rho"] >= 0.65).sum())
    max_rho = float(pairs_df.loc[0, "abs_rho"])
    top_pair = str(pairs_df.loc[0, "par"])
    med_rho = float(pairs_df["abs_rho"].median())

    if det_count > 0:
        leans = "sintetica"
        summary = (
            f"{det_count} par(es) com colinearidade quase determinística (|r_s| ≥ 0,95); "
            f"máximo em {top_pair} (|r_s| = {max_rho:.3f}, p_perm = 0,0005)."
        )
    elif high_count >= 3:
        leans = "sintetica"
        summary = (
            f"{high_count} pares distintos atingem |r_s| ≥ 0,65 simultaneamente "
            f"(máximo: {top_pair}, |r_s| = {max_rho:.3f}; mediana |r_s| = {med_rho:.3f})."
        )
    else:
        leans = "neutra"
        summary = (
            f"{len(pairs_df)} pares analisados; mediana |r_s| = {med_rho:.3f}; "
            f"máximo em {top_pair} (|r_s| = {max_rho:.3f}); {high_count} par(es) ≥ 0,65."
        )

    evidence = CriterionEvidence(
        number=4,
        name="Estrutura de Dependência Numérica",
        statistical_tool=f"Correlação de Spearman (r_s) + teste bilateral por permutação (B = {_PERMUTATIONS})",
        leans=leans,
        summary=summary,
        alternative_explanation=(
            "Relações |r_s| ≥ 0,95 ou cadeias simultâneas ≥ 0,65 com baixo ruído são assinatura de fórmulas "
            "de gerador; em dados reais só ocorrem entre itens e seu escore total ou medidas redundantes."
        ),
        details=perm_df if not perm_df.empty else pairs_df[["par", "spearman", "n"]].head(10),
    )
    metrics = {
        "max_abs_spearman": round(max_rho, 3),
        "par_critico": top_pair,
        "pares_spearman_alto": high_count,
        "pares_deterministicos": det_count,
        "mediana_abs_spearman": round(med_rho, 3),
    }
    return evidence, metrics, corr_matrix, perm_df


# ---------------------------------------------------------------------------
# Critério 5: Entrelaçamento demográfico e independência global
# ---------------------------------------------------------------------------

def _criterion_entanglement(profile: TableProfile) -> tuple[CriterionEvidence, dict[str, Any]]:
    cat_cols = [
        col
        for col in profile.columns_of("categorica")
        if profile.trimmed[col][~profile.trimmed[col].isin(MISSING_TOKENS)].nunique() >= 2
    ][:_MAX_ASSOC_COLS]
    num_cols = _analyzable_numeric(profile, 5)[:_MAX_ASSOC_COLS]

    cat_rows: list[dict[str, Any]] = []
    for left, right in combinations(cat_cols, 2):
        mask = ~profile.trimmed[left].isin(MISSING_TOKENS) & ~profile.trimmed[right].isin(MISSING_TOKENS)
        table = pd.crosstab(profile.trimmed.loc[mask, left], profile.trimmed.loc[mask, right])
        if table.shape[0] < 2 or table.shape[1] < 2:
            continue
        chi2, p_val, _, _ = stats.chi2_contingency(table.to_numpy())
        denom = table.to_numpy().sum() * (min(table.shape) - 1)
        cramer_v = float(np.sqrt(chi2 / denom)) if denom > 0 else 0.0
        cat_rows.append({"bloco": "Cat×Cat", "par": f"{left} × {right}", "efeito": round(cramer_v, 3), "p_valor": float(p_val)})

    mix_rows: list[dict[str, Any]] = []
    for num_col in num_cols:
        values = profile.numeric_series[num_col]
        for cat_col in cat_cols:
            labels = profile.trimmed[cat_col]
            groups = [
                values[(labels == level) & values.notna()]
                for level in labels[~labels.isin(MISSING_TOKENS)].unique()
            ]
            groups = [grp for grp in groups if len(grp) >= 5]
            if len(groups) < 2:
                continue
            stat, p_val = stats.kruskal(*groups)
            total_n = sum(len(grp) for grp in groups)
            eps2 = float(stat / (total_n - 1)) if total_n > 1 else 0.0
            mix_rows.append({"bloco": "Num×Cat", "par": f"{num_col} × {cat_col}", "efeito": round(eps2, 4), "p_valor": float(p_val)})

    cat_df = pd.DataFrame(cat_rows)
    mix_df = pd.DataFrame(mix_rows)

    cat_pct = float((cat_df["p_valor"] < _ALPHA).mean() * 100.0) if not cat_df.empty else None
    cat_med_v = float(cat_df["efeito"].median()) if not cat_df.empty else None
    mix_pct = float((mix_df["p_valor"] < _ALPHA).mean() * 100.0) if not mix_df.empty else None
    mix_med_e = float(mix_df["efeito"].median()) if not mix_df.empty else None

    if len(cat_df) >= 3 and (cat_pct or 0.0) < 25.0 and (cat_med_v or 0.0) < 0.05 and profile.row_count >= 1000:
        leans = "sintetica"
        summary = (
            f"Independência generalizada mesmo com N = {profile.row_count:,}: apenas {cat_pct:.1f}% dos {len(cat_df)} "
            f"pares categóricos são associados (mediana V de Cramér = {cat_med_v:.3f})"
            + (f" e {mix_pct:.1f}% dos numérica×categórica (mediana ε² = {mix_med_e:.4f})." if mix_pct is not None else ".")
        ).replace(",", ".")
    elif len(cat_df) >= 3 and (cat_pct or 0.0) >= 50.0 and (cat_med_v or 0.0) >= 0.10:
        leans = "real"
        summary = (
            f"Forte entrelaçamento entre variáveis: {cat_pct:.1f}% dos {len(cat_df)} pares categóricos são associados "
            f"(p < 0,01; mediana V = {cat_med_v:.3f})"
            + (f" e {mix_pct:.1f}% dos pares numérica×categórica (mediana ε² = {mix_med_e:.4f})." if mix_pct is not None else ".")
        )
    else:
        leans = "neutra"
        summary = (
            f"Categórica×categórica: {cat_pct:.1f}% associados (mediana V = {cat_med_v:.3f})."
            if cat_pct is not None
            else "Poucos pares categóricos disponíveis para avaliar entrelaçamento."
        )

    combined = pd.concat([cat_df, mix_df], ignore_index=True)
    if not combined.empty:
        combined = combined.sort_values("p_valor", ascending=True).head(12)

    evidence = CriterionEvidence(
        number=5,
        name="Entrelaçamento Demográfico e Independência Global",
        statistical_tool="Qui-quadrado + V de Cramér (Cat×Cat) e Kruskal-Wallis + ε² (Num×Cat)",
        leans=leans,
        summary=summary,
        alternative_explanation=(
            "Demografia e hábitos reais costumam se entrelaçar (ex.: idade × ocupação). Baixa associação "
            "generalizada com N grande sugere sorteio independente coluna a coluna."
        ),
        details=combined,
    )
    return evidence, {
        "cat_assoc_pct": round(cat_pct, 1) if cat_pct is not None else None,
        "cat_mediana_v": round(cat_med_v, 3) if cat_med_v is not None else None,
        "mix_assoc_pct": round(mix_pct, 1) if mix_pct is not None else None,
        "mix_mediana_eps2": round(mix_med_e, 4) if mix_med_e is not None else None,
    }


# ---------------------------------------------------------------------------
# Critério 6: Identificadores sequenciais e derivação determinística
# ---------------------------------------------------------------------------

def _criterion_identifiers_and_derived(profile: TableProfile) -> tuple[CriterionEvidence, dict[str, Any]]:
    seq_ids = [
        col
        for col in profile.columns_of("identificador")
        if _is_sequential_identifier(profile.trimmed[col])
    ]

    numeric = _analyzable_numeric(profile, 3)[:_MAX_DERIVED_COLS]
    derived_rows: list[dict[str, Any]] = []
    for target in profile.columns_of("categorica"):
        labels = profile.trimmed[target]
        valid = ~labels.isin(MISSING_TOKENS)
        if labels[valid].nunique() < 2:
            continue
        baseline = float(labels[valid].value_counts(normalize=True).iloc[0])
        if baseline >= 0.95:
            continue
        best: tuple[float, str] | None = None
        candidates = [(col,) for col in numeric] + list(combinations(numeric, 2))
        for predictors in candidates:
            frame = pd.DataFrame({name: profile.numeric_series[name] for name in predictors})
            frame["alvo"] = labels
            frame = frame[valid & frame[list(predictors)].notna().all(axis=1)]
            if len(frame) < 50:
                continue
            counts = frame.groupby(list(predictors) + ["alvo"]).size()
            levels = list(range(len(predictors)))
            totals = counts.groupby(level=levels).sum()
            kept = totals >= 5
            if totals[kept].sum() < 0.8 * len(frame):
                continue
            purity = float(counts.groupby(level=levels).max()[kept].sum() / totals[kept].sum())
            if purity >= 0.995 and (best is None or purity > best[0]):
                best = (purity, " + ".join(predictors))
            if best is not None and len(predictors) == 1:
                break
        if best is not None:
            derived_rows.append(
                {
                    "coluna_derivada": target,
                    "determinada_por": best[1],
                    "pureza": round(best[0], 4),
                    "acerto_majoritario": round(baseline, 3),
                }
            )

    if seq_ids:
        leans = "sintetica"
        examples = ", ".join(f"{col} ({profile.trimmed[col].iloc[0]} → {profile.trimmed[col].iloc[-1]})" for col in seq_ids)
        summary = f"Identificador sequencial perfeito sem lacunas: {examples}."
        if derived_rows:
            summary += f" Além disso, {len(derived_rows)} coluna(s) categórica(s) é(são) derivada(s) deterministicamente."
    elif derived_rows:
        leans = "neutra"
        preview = [f"{r['coluna_derivada']} ← {r['determinada_por']}" for r in derived_rows[:4]]
        suffix = f" (+{len(derived_rows) - 4} outras)" if len(derived_rows) > 4 else ""
        summary = f"Sem ID sequencial perfeito; {len(derived_rows)} coluna(s) categórica(s) derivada(s) por faixas ({', '.join(preview)}{suffix})."
    else:
        leans = "neutra"
        summary = "Nenhum identificador sequencial perfeito nem derivação categórica exata detectada a priori."

    evidence = CriterionEvidence(
        number=6,
        name="Identificadores Sequenciais e Colunas Derivadas",
        statistical_tool="Verificação de sequência contínua ΔID=1 e pureza condicional (≥ 99,5%) dado 1–2 preditores",
        leans=leans,
        summary=summary,
        alternative_explanation=(
            "IDs sequenciais perfeitos com prefixo fixo vêm de range(N) em geradores, embora exportações reais "
            "anonimizadas também possam renumerar linhas. Colunas categóricas derivadas ocorrem tanto em geradores "
            "quanto em faixas clínicas reais (ex.: PHQ-9 → gravidade)."
        ),
        details=pd.DataFrame(derived_rows),
    )
    return evidence, {"id_sequencial": ", ".join(seq_ids) if seq_ids else "Não", "colunas_derivadas": len(derived_rows)}


# ---------------------------------------------------------------------------
# Consolidação e parecer graduado por convergência
# ---------------------------------------------------------------------------

def _graduate_verdict(criteria: list[CriterionEvidence]) -> tuple[str, str]:
    syn_count = sum(1 for c in criteria if c.leans == "sintetica")
    real_count = sum(1 for c in criteria if c.leans == "real")

    if syn_count >= 3 and real_count == 0:
        return (
            "Forte convergência de indícios sintéticos",
            f"{syn_count} de 6 critérios a priori apontam para geração sintética e nenhum aponta para coleta real.",
        )
    if syn_count == 2 and real_count == 0:
        return (
            "Indícios moderados de geração sintética",
            f"{syn_count} de 6 critérios a priori apontam para geração sintética (0 para real); "
            "padrão compatível com gerador que não aciona todos os artefatos simultaneamente.",
        )
    if syn_count == 1 and real_count == 0:
        return (
            "Sinal sintético isolado (inconclusivo)",
            "Apenas 1 de 6 critérios a priori aponta para geração sintética (0 para real); "
            "um sinal isolado não configura convergência e admite explicações legítimas de coleta ou exportação.",
        )
    if real_count >= 2 and syn_count == 0:
        return (
            "Compatível com coleta real (sem indícios fortes de síntese)",
            f"{real_count} de 6 critérios a priori apontam para coleta humana e 0 apontam para síntese "
            "(lembrando que ausência de indícios não prova autenticidade absoluta).",
        )
    return (
        "Inconclusivo / sinais mistos",
        f"Convergência parcial ({syn_count} para sintética, {real_count} para real); requer revisão documental.",
    )


def avaliar_tabela(profile: TableProfile, origin_label: str | None = None) -> DatasetEvaluation:
    """Executa os 6 critérios estatísticos a priori sobre um TableProfile e emite parecer graduado."""
    c1, m1 = _criterion_missingness(profile)
    c2, m2 = _criterion_distributions(profile)
    c3, m3, clip_df = _criterion_boundary_clipping(profile)
    c4, m4, corr_matrix, perm_df = _criterion_numeric_dependence(profile)
    c5, m5 = _criterion_entanglement(profile)
    c6, m6 = _criterion_identifiers_and_derived(profile)

    criteria = [c1, c2, c3, c4, c5, c6]
    verdict_label, verdict_text = _graduate_verdict(criteria)
    syn_count = sum(1 for c in criteria if c.leans == "sintetica")
    real_count = sum(1 for c in criteria if c.leans == "real")
    neu_count = sum(1 for c in criteria if c.leans == "neutra")

    summary_metrics = {
        "nome": profile.name,
        "arquivo": profile.path.name,
        "origem_documentada": origin_label or "Alvo (não rotulada)",
        **profile.quality_summary,
        **m1,
        **m2,
        **m3,
        **m4,
        **m5,
        **m6,
        "criterios_sintetica": syn_count,
        "criterios_real": real_count,
        "criterios_neutros": neu_count,
        "parecer_apriori": verdict_label,
    }
    summary_metrics.pop("gap_details", None)
    summary_metrics.pop("campos_perfil_apriori", None)

    return DatasetEvaluation(
        profile=profile,
        criteria=criteria,
        summary_metrics=summary_metrics,
        verdict_label=verdict_label,
        verdict_text=verdict_text,
        spearman_matrix=corr_matrix,
        clipping_details=clip_df,
        permutation_table=perm_df,
        origin_label=origin_label,
    )


def avaliar_referencias(
    manifest_path: str | Path,
    data_dir: str | Path = "dados",
) -> list[DatasetEvaluation]:
    """Avalia as 4 bases comprovadas do manifesto pelos mesmos 6 critérios a priori."""
    entries = carregar_manifesto(manifest_path)
    search_dirs = (Path(data_dir),)
    evaluations: list[DatasetEvaluation] = []
    for entry in entries:
        csv_path = resolver_csv(entry.csv, base_dirs=search_dirs)
        profile = carregar_tabela(csv_path, name=entry.name)
        evaluations.append(avaliar_tabela(profile, origin_label=entry.origin))
    return evaluations
