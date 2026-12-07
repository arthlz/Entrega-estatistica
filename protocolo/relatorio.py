"""Geração dos relatórios Markdown, tabelas CSV e painéis visuais PNG do protocolo."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
import numpy as np
import pandas as pd

from protocolo.criterios import DatasetEvaluation
from protocolo.dados import infer_resolution_step
from protocolo.posthoc import PostHocFinding


_LEANS_PT = {"sintetica": "Sintética", "real": "Real", "neutra": "Neutra"}
_ORIGIN_PT = {"real": "Real (comprovada)", "sintetica": "Sintética (comprovada)"}
_COLOR_MAP = {"real": "#1f77b4", "sintetica": "#c0392b", "alvo": "#111827"}


def _format_markdown_table(frame: pd.DataFrame) -> str:
    """Formata um DataFrame em Markdown sem depender da biblioteca tabulate."""
    if frame.empty:
        return "_Sem registros nesta tabela._"
    headers = [str(col).replace("|", "\\|") for col in frame.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in frame.iterrows():
        cells: list[str] = []
        for value in row:
            if pd.isna(value):
                cells.append("—")
            elif isinstance(value, (float, np.floating)):
                cells.append(f"{float(value):.4g}")
            else:
                cells.append(str(value).replace("|", "\\|"))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _reference_comparison_frame(evaluations: Sequence[DatasetEvaluation]) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for ev in evaluations:
        m = ev.summary_metrics
        rows.append(
            {
                "Base": m["nome"],
                "Origem": _ORIGIN_PT.get(str(ev.origin_label), str(m["origem_documentada"])),
                "N": m["n_registros"],
                "Cols": m["n_colunas"],
                "Cols c/ Ausência": m["cols_com_ausencia_testavel"],
                "MCAR Puras": m["mcar_puras"],
                "Lacunas 0%": m["lacunas_internas"],
                "Nominais Unif.": m["nominais_uniformes"],
                "Máx Δ Limite (p.p.)": m["max_contraste_pp"],
                "Clippings Fortes": m["clippings_fortes"],
                "Máx |Spearman|": m["max_abs_spearman"],
                "% Cat×Cat Assoc.": m["cat_assoc_pct"],
                "Mediana V Cramér": m["cat_mediana_v"],
                "ID Seq.": m["id_sequencial"],
                "Critérios (Sint/Real)": f"{m['criterios_sintetica']} / {m['criterios_real']}",
                "Parecer a Priori": m["parecer_apriori"],
            }
        )
    return pd.DataFrame(rows)


def _plot_criteria_heatmap(ax: plt.Axes, evaluations: Sequence[DatasetEvaluation], title: str) -> None:
    """Desenha matriz visual dos 6 critérios a priori (Verde=Real, Cinza=Neutro, Vermelho=Sintética)."""
    short_names = [
        "1. Ausências\n& MCAR",
        "2. Distrib. &\nLacunas/χ²",
        "3. Clipping\nExtremos",
        "4. Spearman &\nPermutação",
        "5. Entrelaç.\nDemográfico",
        "6. ID Seq. &\nDerivação",
    ]
    code_map = {"real": 0, "neutra": 1, "sintetica": 2}
    label_map = {0: "Real", 1: "Neutro", 2: "Sintética"}
    text_colors = {0: "#065f46", 1: "#334155", 2: "#991b1b"}

    matrix = np.zeros((len(evaluations), 6), dtype=int)
    for row_idx, ev in enumerate(evaluations):
        for col_idx, crit in enumerate(ev.criteria):
            matrix[row_idx, col_idx] = code_map[crit.leans]

    cmap = ListedColormap(["#bbf7d0", "#e2e8f0", "#fecaca"])
    ax.imshow(matrix, cmap=cmap, aspect="auto", vmin=0, vmax=2)
    ax.set_xticks(np.arange(6))
    ax.set_xticklabels(short_names, fontsize=8.5, fontweight="bold")
    ax.set_yticks(np.arange(len(evaluations)))
    ax.set_yticklabels([ev.profile.name for ev in evaluations], fontsize=9)
    ax.set_title(title, fontsize=10.5, fontweight="bold", pad=10)

    for r in range(matrix.shape[0]):
        for c in range(matrix.shape[1]):
            val = int(matrix[r, c])
            ax.text(c, r, label_map[val], ha="center", va="center", fontsize=8.5, fontweight="bold", color=text_colors[val])

    ax.set_xticks(np.arange(-0.5, 6, 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(evaluations), 1), minor=True)
    ax.grid(which="minor", color="white", linestyle="-", linewidth=2.2)
    ax.tick_params(which="minor", bottom=False, left=False)


def _plot_references_dashboard(evaluations: Sequence[DatasetEvaluation], output_path: Path) -> Path:
    """Painel comparativo das 4 bases de referência (2 reais × 2 sintéticas)."""
    fig, axes = plt.subplots(2, 2, figsize=(16, 9.6))
    fig.patch.set_facecolor("white")
    fig.suptitle(
        "Protocolo Estatístico (PEAC) — Assinaturas nas 4 Bases de Referência Comprovadas",
        fontsize=14,
        fontweight="bold",
        y=0.98,
        color="#0f172a",
    )

    names = [ev.profile.name for ev in evaluations]
    colors = [_COLOR_MAP.get(ev.origin_label or "alvo", "#475569") for ev in evaluations]
    y_pos = np.arange(len(evaluations))

    # A. Clipping nos extremos
    ax_a = axes[0, 0]
    deltas = [ev.summary_metrics.get("max_contraste_pp") or 0.0 for ev in evaluations]
    ext_labels = [ev.summary_metrics.get("extremo_critico", "N/A") for ev in evaluations]
    ax_a.barh(y_pos, deltas, color=colors, height=0.55)
    ax_a.axvline(3.0, color="#64748b", linestyle="--", linewidth=1.2, label="Limiar clipping (+3,0 p.p.)")
    ax_a.set_yticks(y_pos, names, fontsize=9)
    ax_a.invert_yaxis()
    ax_a.set_xlabel("Maior contraste Δ contra 5 vizinhos (p.p.)", fontsize=9.5)
    ax_a.set_title("A. Critério 3 — Concentração nos Extremos (Δ)", fontsize=10.5, fontweight="bold", pad=10)
    max_x = max(10.0, max(deltas) * 1.65)
    ax_a.set_xlim(0, max_x)
    for idx, (val, lbl) in enumerate(zip(deltas, ext_labels)):
        short_lbl = lbl if len(lbl) <= 26 else lbl[:23] + "..."
        ax_a.text(val + max_x * 0.015, idx, f"{val:+.2f} p.p. ({short_lbl})", va="center", fontsize=8)
    ax_a.legend(loc="upper right", fontsize=8, frameon=True, facecolor="white")
    ax_a.spines[["top", "right"]].set_visible(False)
    ax_a.grid(axis="x", alpha=0.25)

    # B. Estrutura de dependência numérica
    ax_b = axes[0, 1]
    rhos = [ev.summary_metrics.get("max_abs_spearman") or 0.0 for ev in evaluations]
    pairs = [ev.summary_metrics.get("par_critico", "N/A") for ev in evaluations]
    ax_b.axvspan(0.20, 0.55, color="#93c5fd", alpha=0.22, label="Faixa típica observacional")
    ax_b.axvline(0.95, color="#c0392b", linestyle="--", linewidth=1.2, label="Colinearidade determinística (0,95)")
    ax_b.barh(y_pos, rhos, color=colors, height=0.55)
    ax_b.set_yticks(y_pos, names, fontsize=9)
    ax_b.invert_yaxis()
    ax_b.set_xlabel("Maior |r_s| de Spearman entre colunas numéricas", fontsize=9.5)
    ax_b.set_title("B. Critério 4 — Dependência Numérica Máxima", fontsize=10.5, fontweight="bold", pad=26)
    ax_b.set_xlim(0, 1.75)
    for idx, (val, lbl) in enumerate(zip(rhos, pairs)):
        short_lbl = lbl if len(lbl) <= 28 else lbl[:25] + "..."
        ax_b.text(val + 0.02, idx, f"{val:.3f} ({short_lbl})", va="center", fontsize=8)
    ax_b.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, fontsize=8, frameon=True, facecolor="white")
    ax_b.spines[["top", "right"]].set_visible(False)
    ax_b.grid(axis="x", alpha=0.25)

    # C. Entrelaçamento categórico
    ax_c = axes[1, 0]
    cat_pcts = [ev.summary_metrics.get("cat_assoc_pct") or 0.0 for ev in evaluations]
    med_vs = [ev.summary_metrics.get("cat_mediana_v") or 0.0 for ev in evaluations]
    ax_c.barh(y_pos, cat_pcts, color=colors, height=0.55)
    ax_c.axvline(25.0, color="#c0392b", linestyle="--", linewidth=1.2, label="Independência (< 25%)")
    ax_c.axvline(50.0, color="#1f77b4", linestyle=":", linewidth=1.3, label="Entrelaçamento real (≥ 50%)")
    ax_c.set_yticks(y_pos, names, fontsize=9)
    ax_c.invert_yaxis()
    ax_c.set_xlabel("% pares categóricos associados (χ², p < 0,01)", fontsize=9.5)
    ax_c.set_title("C. Critério 5 — Entrelaçamento Demográfico", fontsize=10.5, fontweight="bold", pad=10)
    ax_c.set_xlim(0, 100)
    for idx, (pct_val, v_val) in enumerate(zip(cat_pcts, med_vs)):
        ax_c.text(pct_val + 1.5, idx, f"{pct_val:.1f}% (V med = {v_val:.3f})", va="center", fontsize=8.3)
    ax_c.legend(loc="lower right", fontsize=8)
    ax_c.spines[["top", "right"]].set_visible(False)
    ax_c.grid(axis="x", alpha=0.25)

    # D. Heatmap dos 6 critérios
    _plot_criteria_heatmap(axes[1, 1], evaluations, "D. Convergência nos 6 Critérios A Priori")

    fig.tight_layout(rect=[0, 0.01, 1, 0.94], h_pad=2.5, w_pad=2.4)
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return output_path


def gerar_relatorio_referencias(
    evaluations: Sequence[DatasetEvaluation],
    output_dir: str | Path = "outputs",
) -> dict[str, Path]:
    """Exporta Markdown, CSV e painel PNG das 4 bases de referência comprovadas."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    comp_df = _reference_comparison_frame(evaluations)

    csv_path = out / "referencias_4_bases_metricas.csv"
    comp_df.to_csv(csv_path, index=False, encoding="utf-8-sig", lineterminator="\n")

    md_path = out / "referencias_4_bases.md"
    sections = [
        "# Matriz Comparativa das 4 Bases de Referência (PEAC)",
        "Este documento consolida a execução das **6 regras heurísticas padronizadas** (pré-fixadas em relação à base "
        "alvo) sobre as quatro bases de origem comprovada do nicho de redes sociais e saúde mental (duas reais e duas "
        "sintéticas). O conjunto atua como linha de base comparativa para testar empiricamente as hipóteses iniciais "
        "do template (`notebooks/Avaliações estatísticas - Projeto.md`) e contextualizar a auditoria da base alvo.",
        "## 1. Quadro Comparativo Geral",
        _format_markdown_table(comp_df),
        "## 2. Das Hipóteses Iniciais do Template à Operacionalização nos Notebooks",
        "- **Critério 1 (Ausências e MCAR):** Partindo da hipótese geral de que padrões de preenchimento revelam o processo de coleta, "
        "os levantamentos em `smmh.csv` e na base UMD mostraram omissões ligadas ao perfil (ex.: organização ou serviços de saúde), "
        "enquanto `Screentime 2026` exibiu injeção aleatória pura (MCAR) com taxas redondas — motivando a inclusão do teste MCAR com Bonferroni.\n"
        "- **Critério 2 (Distribuições, Uniformidade χ² e Lacunas):** A hipótese prévia de que distribuições evidenciam picos e lacunas "
        "foi testada na `SMMH Real` (teste χ² de aderência à uniforme: 12/13 ordinais rejeitaram uniformidade) e na `Sintética Ref.` "
        "(lacunas internas de 0% e uniformidade quase exata em `platform`, H = 0,9999).\n"
        "- **Critério 3 (Concentração nos Extremos):** O contraste Δ contra 5 vizinhos na resolução δ, formalizado no template inicial, "
        "diferenciou na prática o decaimento gradual (UMD PHQ-9/GAD-7) de truncamento algorítmico (`clip` em `Screentime 2026`, Δ = +17,76 p.p.).\n"
        "- **Critério 4 (Dependência Numérica e Permutação):** Spearman e o teste bilateral por permutação (B = 1.999), previstos no template, "
        "evidenciaram fórmulas quase determinísticas na `Sintética Ref.` (|r_s| = 0,999) frente a associações moderadas nas bases reais.\n"
        "- **Critério 5 (Entrelaçamento Demográfico):** Como extensão operacional para pesquisas com pessoas, verificou-se que as bases reais "
        "apresentam variáveis demográficas e comportamentais entrelaçadas (> 50% dos pares associados, V ≈ 0,20), enquanto geradores coluna a coluna mantêm independência mesmo com N elevado.\n"
        "- **Critério 6 (IDs Sequenciais e Derivações):** O notebook da UMD demonstrou que **bases reais também têm colunas derivadas deterministicamente** "
        "(soma PHQ-9 → gravidade), levando o protocolo a registrar derivações por faixa como achado neutro para evitar falsos positivos.",
        "## 3. Detalhamento por Base de Referência",
    ]
    for ev in evaluations:
        m = ev.summary_metrics
        sections.append(f"### {ev.profile.name} (`{m['arquivo']}` · {m['origem_documentada']} · N = {m['n_registros']:,})".replace(",", "."))
        sections.append(f"**Parecer *a priori*:** {ev.verdict_label} — {ev.verdict_text}")
        crit_rows = [
            {
                "Critério": f"{c.number}. {c.name}",
                "Direção": _LEANS_PT[c.leans],
                "Achado": c.summary,
            }
            for c in ev.criteria
        ]
        sections.append(_format_markdown_table(pd.DataFrame(crit_rows)))

    sections.append("## 4. Desafios e Limitações Comparativas")
    sections.append(
        "- **Consistência interna (*in-sample*), não validação externa:** As 4 referências ajudaram a refinar os limiares "
        "operacionais do pacote `protocolo/`; portanto, o acerto sobre elas verifica consistência interna, não desempenho fora da amostra.\n"
        "- **Fator de confusão de tamanho amostral ($N$):** As referências reais têm $N = 481$ e $579$, enquanto as sintéticas têm "
        "$N = 5.000$ e $7.000$. Como os gatilhos sintéticos de taxa redonda (Critério 1) e independência global (Critério 5) exigem "
        "$N \\ge 1.000$, eles nem poderiam disparar nas duas referências reais.\n"
        "- **Heterogeneidade de instrumentos e escopo de nicho:** As bases variam de 15 a 118 colunas e misturam escalas Likert, "
        "instrumentos clínicos (PHQ-9/GAD-7) e variáveis contínuas simuladas. Aplicar a metodologia a outro domínio exige auditar "
        "previamente bases consolidadas daquele nicho (mínimo 2 reais + 2 sintéticas)."
    )

    md_path.write_text("\n\n".join(sections) + "\n", encoding="utf-8", newline="\n")
    png_path = _plot_references_dashboard(evaluations, out / "referencias_4_bases_painel.png")
    return {"relatorio_md": md_path, "metricas_csv": csv_path, "painel_png": png_path}


def _plot_target_dashboard(
    target_eval: DatasetEvaluation,
    reference_evals: Sequence[DatasetEvaluation],
    output_path: Path,
) -> Path:
    """Painel visual em 4 quadrantes pronto para apresentação do grupo."""
    fig, axes = plt.subplots(2, 2, figsize=(16.5, 10.2))
    fig.patch.set_facecolor("white")
    fig.suptitle(
        f"Auditoria Estatística — {target_eval.profile.name}: {target_eval.verdict_label}",
        fontsize=14,
        fontweight="bold",
        y=0.985,
        color="#0f172a",
    )

    all_evals = [*reference_evals, target_eval]

    # A. Mapa de posicionamento frente às 4 referências (Entrelaçamento vs Maior |Spearman|)
    ax_a = axes[0, 0]
    seen_legend: set[str] = set()
    legend_labels = {"real": "Referência real", "sintetica": "Referência sintética", "alvo": "Base alvo"}
    for ev in all_evals:
        is_target = ev is target_eval
        origin = "alvo" if is_target else (ev.origin_label or "alvo")
        x_val = ev.summary_metrics.get("cat_assoc_pct") or 0.0
        y_val = ev.summary_metrics.get("max_abs_spearman") or 0.0
        marker = "*" if is_target else ("o" if origin == "real" else "s")
        size = 260 if is_target else 120
        lbl = legend_labels[origin] if origin not in seen_legend else None
        seen_legend.add(origin)
        ax_a.scatter(
            x_val,
            y_val,
            s=size,
            color=_COLOR_MAP[origin],
            marker=marker,
            edgecolor="white",
            linewidth=1.2,
            label=lbl,
            zorder=4 if is_target else 3,
        )
        ax_a.annotate(
            ev.profile.name,
            (x_val, y_val),
            xytext=(6, 6),
            textcoords="offset points",
            fontsize=8.5,
            fontweight="bold" if is_target else "normal",
        )
    ax_a.axvline(25.0, color="#94a3b8", linestyle="--", linewidth=1)
    ax_a.axhline(0.65, color="#94a3b8", linestyle="--", linewidth=1)
    ax_a.set_xlim(-5, 95)
    ax_a.set_ylim(0.35, 1.08)
    ax_a.set_xlabel("% pares categóricos associados (χ², p < 0,01)", fontsize=9.5)
    ax_a.set_ylabel("Maior |r_s| de Spearman entre numéricas", fontsize=9.5)
    ax_a.set_title("A. Posicionamento do Alvo frente às 4 Referências", fontsize=10.5, fontweight="bold", pad=10)
    ax_a.legend(loc="upper right", fontsize=8, frameon=True, facecolor="white")
    ax_a.spines[["top", "right"]].set_visible(False)
    ax_a.grid(alpha=0.25)

    # B. Heatmap dos 6 critérios (4 referências + alvo)
    _plot_criteria_heatmap(axes[0, 1], all_evals, "B. Convergência nos 6 Critérios A Priori (Referências + Alvo)")

    # C. Evidência visual do maior clipping no alvo (ou distribuição da numérica principal)
    ax_c = axes[1, 0]
    clip_df = target_eval.clipping_details
    if not clip_df.empty:
        top_row = clip_df.iloc[0]
        col_name = str(top_row["variavel"])
        side = str(top_row["extremo"])
        limit_val = float(top_row["valor"])
        series = target_eval.profile.numeric_series[col_name].dropna().to_numpy(dtype=float)
        step = infer_resolution_step(series) or 1.0
        direction = 1 if side == "piso" else -1
        window_vals = [round(limit_val + direction * j * step, 6) for j in range(0, 10)]
        if side == "teto":
            window_vals = list(reversed(window_vals))
        pcts = [100.0 * float(np.isclose(series, v, atol=1e-9).sum()) / len(series) for v in window_vals]
        bar_colors = ["#c0392b" if np.isclose(v, limit_val, atol=1e-9) else "#94a3b8" for v in window_vals]
        labels = [f"{v:g}" for v in window_vals]
        ax_c.bar(labels, pcts, color=bar_colors, width=0.72)
        ax_c.set_xlabel(f"Valores próximos ao {side} de '{col_name}' (passo δ = {step:g})", fontsize=9.5)
        ax_c.set_ylabel("% dos registros válidos", fontsize=9.5)
        ax_c.set_title(
            f"C. Cauda de '{col_name}' ({side}={limit_val:g}: Δ = {top_row['contraste_5v_pp']:+.2f} p.p., {top_row['razao_vizinho1']}×)",
            fontsize=10.2,
            fontweight="bold",
            pad=10,
        )
        ax_c.tick_params(axis="x", labelsize=8.5)
        ax_c.spines[["top", "right"]].set_visible(False)
        ax_c.grid(axis="y", alpha=0.25)
    else:
        ax_c.text(0.5, 0.5, "Sem variáveis elegíveis para inspeção de extremos.", ha="center", va="center")
        ax_c.set_axis_off()

    # D. Mapa de calor das correlações de Spearman no alvo
    ax_d = axes[1, 1]
    corr = target_eval.spearman_matrix
    if not corr.empty and corr.shape[0] >= 2:
        im = ax_d.imshow(corr.to_numpy(dtype=float), vmin=-1.0, vmax=1.0, cmap="RdBu_r")
        short_cols = [c if len(c) <= 18 else c[:16] + "…" for c in corr.columns]
        ax_d.set_xticks(range(len(short_cols)), short_cols, rotation=40, ha="right", fontsize=8)
        ax_d.set_yticks(range(len(short_cols)), short_cols, fontsize=8)
        for r in range(corr.shape[0]):
            for c in range(corr.shape[1]):
                val = corr.iloc[r, c]
                if not pd.isna(val):
                    txt_color = "white" if abs(val) >= 0.55 else "#0f172a"
                    ax_d.text(c, r, f"{val:.2f}", ha="center", va="center", fontsize=7.5, color=txt_color)
        fig.colorbar(im, ax=ax_d, fraction=0.046, pad=0.04, label="Spearman (r_s)")
        ax_d.set_title("D. Matriz de Correlação de Spearman no Alvo", fontsize=10.5, fontweight="bold", pad=10)
    else:
        ax_d.text(0.5, 0.5, "Menos de 2 colunas numéricas para matriz de Spearman.", ha="center", va="center")
        ax_d.set_axis_off()

    fig.tight_layout(rect=[0, 0.01, 1, 0.945], h_pad=2.6, w_pad=2.2)
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return output_path


def gerar_laudo_alvo(
    target_eval: DatasetEvaluation,
    reference_evals: Sequence[DatasetEvaluation],
    posthoc_findings: Sequence[PostHocFinding] = (),
    output_dir: str | Path = "outputs",
    prefix: str | None = None,
) -> dict[str, Path]:
    """Exporta laudo completo .md, tabela .csv e painel .png da base alvo."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    slug = prefix or f"avaliacao_{target_eval.profile.path.stem}"
    profile = target_eval.profile
    q = profile.quality_summary

    # Exporta CSV consolidado (métricas de posição/dispersão + resumo comparativo)
    csv_path = out / f"{slug}_metricas.csv"
    position_df = profile.position_table.copy()
    if not position_df.empty:
        position_df.to_csv(csv_path, index=False, encoding="utf-8-sig", lineterminator="\n")
    else:
        pd.DataFrame([target_eval.summary_metrics]).to_csv(csv_path, index=False, encoding="utf-8-sig", lineterminator="\n")

    md_path = out / f"{slug}_laudo.md"
    comp_df = _reference_comparison_frame([*reference_evals, target_eval])

    n_reg_fmt = f"{profile.row_count:,}".replace(",", ".")
    n_id = len(profile.columns_of("identificador"))
    n_txt = len(profile.columns_of("texto"))
    parts_col = [f"{q['n_numericas']} numéricas", f"{q['n_categoricas']} categóricas"]
    if n_id:
        parts_col.append(f"{n_id} identificador")
    if n_txt:
        parts_col.append(f"{n_txt} texto")

    sections: list[str] = [
        f"# Laudo do Protocolo Estatístico (PEAC) — {profile.name}",
        f"Arquivo analisado: `{profile.path.name}` · **N = {n_reg_fmt} registros** · "
        f"{profile.col_count} colunas ({', '.join(parts_col)}) · "
        f"separador `{profile.separator}` · encoding `{profile.encoding}`.",
        "## 1. Parecer Graduado (*A Priori*)",
        f"**Parecer:** {target_eval.verdict_label}\n\n{target_eval.verdict_text}\n\n"
        "> *Nota metodológica:* Este parecer resulta **exclusivamente** da aplicação automática dos 6 critérios "
        "pré-fixados antes da auditoria formal da base alvo (*a priori* em relação ao alvo — originados das hipóteses "
        "do template inicial e refinados operacionalmente nas 4 referências do mesmo nicho), sem regras específicas "
        "escritas após inspeção da base alvo.",
        "### Ficha Síntese dos 6 Critérios *A Priori*",
        _format_markdown_table(
            pd.DataFrame(
                [
                    {
                        "Critério": f"{c.number}. {c.name}",
                        "Ferramenta Estatística": c.statistical_tool,
                        "Indício": _LEANS_PT[c.leans],
                        "Evidência Observada": c.summary,
                    }
                    for c in target_eval.criteria
                ]
            )
        ),
        "## 2. Comparação com as 4 Bases de Referência (Notebooks)",
        _format_markdown_table(comp_df),
        "## 3. Medidas de Posição, Variabilidade e Frequências",
        "### 3.1 Variáveis Numéricas (Posição, Dispersão e Formato)",
        _format_markdown_table(profile.position_table),
        "### 3.2 Variáveis Categóricas (Frequências, Entropia e Aderência χ² à Uniforme)",
        _format_markdown_table(profile.categorical_table),
        "## 4. Detalhamento dos 6 Critérios e Explicações Alternativas",
    ]

    for crit in target_eval.criteria:
        sections.append(f"### 4.{crit.number} {crit.name} — Indício: **{_LEANS_PT[crit.leans]}**")
        sections.append(f"- **Ferramenta:** {crit.statistical_tool}")
        sections.append(f"- **Evidência:** {crit.summary}")
        sections.append(f"- **Explicação alternativa (limitação/medição):** {crit.alternative_explanation}")
        if crit.details is not None and not crit.details.empty:
            sections.append(_format_markdown_table(crit.details.head(12)))

    if not target_eval.permutation_table.empty:
        sections.append("### 4.7 Teste Bilateral por Permutação (Spearman, B = 1.999)")
        sections.append(_format_markdown_table(target_eval.permutation_table))

    sections.append("## 5. Verificações Exploratórias (*Post-Hoc*) — Seção Separada")
    if posthoc_findings:
        sections.append(
            "As verificações abaixo foram documentadas manualmente em `configs/posthoc_impact_on_life.json` **após** "
            "a exploração inicial do arquivo alvo. Elas complementam o diagnóstico estrutural, mas **não integram** "
            "o parecer *a priori* da Seção 1."
        )
        posthoc_rows = [
            {
                "Regra Exploratória": f.rule_name,
                "Severidade": f.severity.upper(),
                "n avaliável": f.n_evaluable,
                "Divergências": f.divergences,
                "Resultado": f.summary,
            }
            for f in posthoc_findings
        ]
        sections.append(_format_markdown_table(pd.DataFrame(posthoc_rows)))
        for f in posthoc_findings:
            sections.append(f"- **{f.rule_name}** — {f.summary} *Explicação alternativa:* {f.alternative_explanation}")
    else:
        sections.append("Nenhuma regra exploratória *post-hoc* foi aplicada nesta execução.")

    sections.append("## 6. Desafios e Limitações Metodológicas")
    sections.append(
        "- **Escopo de nicho e exigência de referências:** Embora o CLI processe qualquer CSV, os limiares fixos do pacote "
        "`protocolo/` foram operacionalizados para pesquisas/questionários no nicho de redes sociais e saúde mental. "
        "Aplicar a metodologia com validade em outro domínio exige primeiro auditar um conjunto de referência consolidado "
        "daquele nicho (mínimo 2 bases reais + 2 sintéticas) para verificar se as hipóteses e limiares se sustentam.\n"
        "- **Papel das 4 referências e consistência *in-sample*:** As 4 bases de referência não treinam modelo nem calibram "
        "limiares dinamicamente; elas passam pelas mesmas regras fixas que a base alvo como linha de base comparativa. "
        "Com apenas $n = 4$ bases independentes usadas no refinamento operacional, o acerto nas referências é checagem de "
        "consistência interna, não validação estatística externa.\n"
        "- **Fator de confusão de tamanho amostral ($N$) e instrumentos:** As referências reais ($N = 481$ e $579$) são bem "
        "menores que as sintéticas ($N = 5.000$ e $7.000$) e os gatilhos sintéticos de taxa redonda (Critério 1) e "
        "independência global (Critério 5) exigem $N \\ge 1.000$. Além disso, a heterogeneidade de colunas (15 a 118) e "
        "escalas (Likert, PHQ-9/GAD-7, contínuas) impede comparações mecânicas sem leitura de domínio.\n"
        "- **Assimetria dos critérios e explicações alternativas:** Apenas os Critérios 1, 2 e 5 podem votar `Real`; os "
        "Critérios 3, 4 e 6 atuam como detectores assimétricos de anomalia (`Sintética` ou `Neutra`). Nenhum sinal isolado "
        "comprova síntese ou autenticidade — picos de extremo podem ocorrer em notas máximas reais (GPA 4,0), campos "
        "obrigatórios geram 0% de vazios e exportações anonimizadas podem usar IDs sequenciais.\n"
        "- **Geradores sofisticados:** Modelos baseados em cópulas, GANs ou LLMs podem preservar correlações demográficas e "
        "evitar picos artificiais; portanto, ausência de sinais sintéticos não comprova coleta humana."
    )

    md_path.write_text("\n\n".join(sections) + "\n", encoding="utf-8", newline="\n")
    png_path = _plot_target_dashboard(target_eval, reference_evals, out / f"{slug}_painel.png")
    return {"laudo_md": md_path, "metricas_csv": csv_path, "painel_png": png_path}
