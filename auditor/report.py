"""Geração de artefatos padronizados: quadro v2 CSV, matriz forense, relatório MD e painel PNG."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
import numpy as np
import pandas as pd

from auditor.schema import DatasetAuditResult


def build_quadro_dataframe(results: Sequence[DatasetAuditResult]) -> pd.DataFrame:
    """Consolida todas as métricas do protocolo v2 em um único DataFrame."""
    rows = [record.to_dict() for result in results for record in result.metric_records]
    return pd.DataFrame(rows)


def build_forensic_matrix_dataframe(results: Sequence[DatasetAuditResult]) -> pd.DataFrame:
    """Gera a matriz forense executiva comparando todas as bases auditadas."""
    return pd.DataFrame([result.forensic_summary for result in results])


def build_findings_dataframe(results: Sequence[DatasetAuditResult]) -> pd.DataFrame:
    """Consolida todos os achados forenses e suas explicações alternativas."""
    rows = [finding.to_dict() for result in results for finding in result.findings]
    if not rows:
        return pd.DataFrame(
            columns=["base", "bloco", "dimensão", "severidade", "evidência", "explicação alternativa"]
        )
    return pd.DataFrame(rows)


def _format_markdown_table(frame: pd.DataFrame) -> str:
    """Formata um DataFrame como tabela Markdown sem depender da biblioteca tabulate."""
    if frame.empty:
        return "_Sem registros nesta tabela._"
    headers = [str(col).replace("|", "\\|") for col in frame.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in frame.iterrows():
        formatted_cells: list[str] = []
        for value in row:
            if pd.isna(value):
                formatted_cells.append("—")
            elif isinstance(value, float):
                formatted_cells.append(f"{value:.3f}".rstrip("0").rstrip("."))
            else:
                formatted_cells.append(str(value).replace("|", "\\|"))
        lines.append("| " + " | ".join(formatted_cells) + " |")
    return "\n".join(lines)


def generate_markdown_report(
    results: Sequence[DatasetAuditResult],
    output_path: str | Path,
) -> Path:
    """Escreve o relatório técnico completo em Markdown (individual ou comparativo)."""
    if not results:
        raise ValueError("Nenhum resultado de auditoria para gerar o relatório.")
    target_path = Path(output_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)

    forensic_df = build_forensic_matrix_dataframe(results)
    sections: list[str] = []
    title = (
        f"# Relatório de Auditoria Estatística — {results[0].config.dataset_name}"
        if len(results) == 1
        else f"# Relatório Comparativo de Auditoria Estatística ({len(results)} Bases)"
    )
    sections.append(title)
    sections.append(
        "Relatório gerado automaticamente pelo motor unificado do **Protocolo v2 (6 blocos + síntese forense)**."
    )

    sections.append("## 1. Matriz Forense Executiva")
    display_cols = [
        "Base",
        "Veredito (triagem)",
        "N",
        "Colunas",
        "Cols c/ Vazios",
        "Cols c/ N/A",
        "Inválidos",
        "% Repetição Perfil",
        "Lacunas (Gaps)",
        "Máx Contraste (p.p.)",
        "Máx |Spearman|",
        "Alertas Fortes",
    ]
    present_cols = [col for col in display_cols if col in forensic_df.columns]
    sections.append(_format_markdown_table(forensic_df[present_cols]))
    sections.append(
        "> **Como ler o veredito:** é uma triagem pela contagem de alertas fortes "
        "(≥ 3 fortes = indício forte; 1–2 = indício moderado; 0 = sem indícios fortes). "
        "Não é prova de geração sintética: confira a explicação alternativa de cada achado "
        "e priorize os Blocos 1–5, que não dependem de fórmulas específicas da base."
    )

    sections.append("## 2. Evidências Forenses e Explicações Alternativas por Base")
    for result in results:
        csv_filename = Path(result.config.csv_path).name
        sections.append(f"### {result.config.dataset_name} (`{csv_filename}` · N = {result.row_count:,})")
        if not result.findings:
            sections.append(
                "- Nenhum sinal forte de geração sintética ou defeito estrutural foi disparado pelos limiares automáticos "
                "(padrão compatível com coleta humana sob os critérios auditados)."
            )
        else:
            for finding in result.findings:
                badge = "FORTE" if finding.severity == "forte" else "ATENÇÃO"
                sections.append(
                    f"- **[{badge} · {finding.block} · {finding.dimension}]** {finding.evidence}\n"
                    f"  - *Explicação alternativa:* {finding.alternative_explanation}"
                )

        cons_table = result.tables["consistency_table"]
        if not cons_table.empty:
            sections.append("**Resumo do Bloco 6 — Consistência Interna:**")
            sections.append(
                _format_markdown_table(
                    cons_table[["verificação", "n avaliável", "divergências", "% divergências"]]
                )
            )

    target_path.write_text("\n\n".join(sections) + "\n", encoding="utf-8", newline="\n")
    return target_path


def _dimension_severity_level(result: DatasetAuditResult, dimension_keywords: tuple[str, ...]) -> int:
    """Retorna 0 (limpo), 1 (atenção) ou 2 (forte) para uma dimensão no mapa forense."""
    level = 0
    for finding in result.findings:
        dim_lower = finding.dimension.lower()
        if any(keyword in dim_lower for keyword in dimension_keywords):
            candidate = 2 if finding.severity == "forte" else 1
            level = max(level, candidate)
    return level


def generate_comparative_dashboard(
    results: Sequence[DatasetAuditResult],
    output_path: str | Path,
) -> Path:
    """Gera o painel forense comparativo em 4 quadrantes (PNG de alta resolução)."""
    if not results:
        raise ValueError("Nenhum resultado de auditoria para gerar o painel.")
    target_path = Path(output_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)

    forensic_df = build_forensic_matrix_dataframe(results)
    base_labels = [
        f"{row['Base']}\n(n={int(row['N']):,})".replace(",", ".") for _, row in forensic_df.iterrows()
    ]
    palette = ["#1d6f67", "#2a9d8f", "#c0392b", "#d97706", "#e07a5f", "#475569", "#2563eb"]
    bar_colors = [palette[idx % len(palette)] for idx in range(len(results))]
    y_positions = np.arange(len(results))

    fig, axes = plt.subplots(2, 2, figsize=(16.0, max(9.6, 1.85 * len(results) + 2.0)))
    fig.patch.set_facecolor("white")
    fig.suptitle(
        f"Auditoria Estatística — Painel Forense ({len(results)} Base{'s' if len(results) > 1 else ''})",
        fontsize=15,
        fontweight="bold",
        y=0.985,
        color="#1e293b",
    )

    # Quadrante A: Clipping nos extremos
    ax_clip = axes[0, 0]
    clip_vals = forensic_df["Máx Contraste (p.p.)"].fillna(0.0).to_numpy(dtype=float)
    clip_extremes = forensic_df["Extremo Crítico"].fillna("N/A").tolist()
    ax_clip.barh(y_positions, clip_vals, color=bar_colors, height=0.56)
    ax_clip.axvline(3.0, color="#64748b", linestyle="--", linewidth=1.2, label="Limiar de atenção (+3,0 p.p.)")
    ax_clip.set_yticks(y_positions)
    ax_clip.set_yticklabels(base_labels, fontsize=9)
    ax_clip.invert_yaxis()
    ax_clip.set_xlabel("Contraste vs média dos 5 vizinhos (p.p.)", fontsize=9.5)
    ax_clip.set_title("A. Maior Contraste nos Extremos (Clipping)", fontsize=11, fontweight="bold", pad=10)
    max_clip_axis = max(10.0, float(np.max(clip_vals)) * 1.65)
    ax_clip.set_xlim(0, max_clip_axis)
    for row_index, (val, extreme_lbl) in enumerate(zip(clip_vals, clip_extremes)):
        compact_lbl = extreme_lbl if len(extreme_lbl) <= 28 else extreme_lbl[:25] + "..."
        ax_clip.text(val + max_clip_axis * 0.015, row_index, f"{val:+.2f} p.p. ({compact_lbl})", va="center", fontsize=8)
    ax_clip.legend(loc="upper right", fontsize=8.2, frameon=True, facecolor="white")
    ax_clip.spines["top"].set_visible(False)
    ax_clip.spines["right"].set_visible(False)
    ax_clip.grid(axis="x", alpha=0.25)

    # Quadrante B: Maior |Spearman|
    ax_sp = axes[0, 1]
    sp_vals = forensic_df["Máx |Spearman|"].fillna(0.0).to_numpy(dtype=float)
    sp_pairs = forensic_df["Par Crítico"].fillna("N/A").tolist()
    ax_sp.axvspan(0.15, 0.45, color="#2a9d8f", alpha=0.14, label="Faixa típica em surveys humanos")
    ax_sp.axvline(0.95, color="#c0392b", linestyle="--", linewidth=1.2, label="Colinearidade quase determinística")
    ax_sp.barh(y_positions, sp_vals, color=bar_colors, height=0.56)
    ax_sp.set_yticks(y_positions)
    ax_sp.set_yticklabels(base_labels, fontsize=9)
    ax_sp.invert_yaxis()
    ax_sp.set_xlabel("Maior |Spearman| entre pares auditados", fontsize=9.5)
    ax_sp.set_title("B. Intensidade Máxima das Associações", fontsize=11, fontweight="bold", pad=10)
    ax_sp.set_xlim(0, 1.85)
    for row_index, (val, pair_lbl) in enumerate(zip(sp_vals, sp_pairs)):
        compact_pair = pair_lbl if len(pair_lbl) <= 30 else pair_lbl[:27] + "..."
        ax_sp.text(val + 0.025, row_index, f"{val:.3f} · {compact_pair}", va="center", fontsize=8)
    ax_sp.legend(loc="upper right", fontsize=8, frameon=True, facecolor="white")
    ax_sp.spines["top"].set_visible(False)
    ax_sp.spines["right"].set_visible(False)
    ax_sp.grid(axis="x", alpha=0.25)

    # Quadrante C: Uniformidade categórica
    ax_ent = axes[1, 0]
    ent_vals = forensic_df["Entropia Nominal Principal"].fillna(0.0).to_numpy(dtype=float)
    ent_vars = forensic_df["Variável Nominal Principal"].fillna("N/A").tolist()
    ax_ent.barh(y_positions, ent_vals, color=bar_colors, height=0.56)
    ax_ent.axvline(0.99, color="#c0392b", linestyle="--", linewidth=1.2, label="Uniformidade quase perfeita (≥ 0,99)")
    ax_ent.set_yticks(y_positions)
    ax_ent.set_yticklabels(base_labels, fontsize=9)
    ax_ent.invert_yaxis()
    ax_ent.set_xlabel("Entropia de Shannon normalizada (0–1)", fontsize=9.5)
    ax_ent.set_title("C. Uniformidade Categórica (Nominal Principal)", fontsize=11, fontweight="bold", pad=10)
    ax_ent.set_xlim(0, 1.55)
    for row_index, (val, var_lbl) in enumerate(zip(ent_vals, ent_vars)):
        ax_ent.text(val + 0.02, row_index, f"{val:.4f} ({var_lbl})", va="center", fontsize=8.3)
    ax_ent.legend(loc="upper right", fontsize=8.2, frameon=True, facecolor="white")
    ax_ent.spines["top"].set_visible(False)
    ax_ent.spines["right"].set_visible(False)
    ax_ent.grid(axis="x", alpha=0.25)

    # Quadrante D: Heatmap automático de severidade forense
    ax_map = axes[1, 1]
    dim_specs = [
        ("Qualidade/\nRuído", ("qualidade", "uniformidade")),
        ("Lacunas\n(Gaps)", ("lacuna",)),
        ("Clipping\nExtremos", ("clipping",)),
        ("Fórmulas/\nColinear.", ("fórmula", "colinear")),
        ("Sinal/\nAlvo", ("sinal", "alvo")),
        ("Plausib.\nDemogr.", ("plausibilidade", "demogr")),
    ]
    severity_matrix = np.zeros((len(results), len(dim_specs)), dtype=int)
    for row_index, result in enumerate(results):
        for col_index, (_, keywords) in enumerate(dim_specs):
            severity_matrix[row_index, col_index] = _dimension_severity_level(result, keywords)

    cmap = ListedColormap(["#d1fae5", "#fef3c7", "#fecaca"])
    ax_map.imshow(severity_matrix, cmap=cmap, aspect="auto", vmin=0, vmax=2)
    ax_map.set_xticks(np.arange(len(dim_specs)))
    ax_map.set_xticklabels([spec[0] for spec in dim_specs], fontsize=8.5, fontweight="bold")
    ax_map.set_yticks(y_positions)
    ax_map.set_yticklabels([res.config.dataset_name for res in results], fontsize=8.8)
    ax_map.set_title("D. Mapa Automático de Alertas (Verde=OK · Amarelo=Atenção · Vermelho=Forte)", fontsize=10, fontweight="bold", pad=10)

    labels_map = {0: "OK", 1: "Atenção", 2: "Forte"}
    text_colors = {0: "#065f46", 1: "#92400e", 2: "#991b1b"}
    for row_index in range(severity_matrix.shape[0]):
        for col_index in range(severity_matrix.shape[1]):
            level = int(severity_matrix[row_index, col_index])
            ax_map.text(
                col_index,
                row_index,
                labels_map[level],
                ha="center",
                va="center",
                fontsize=8.5,
                fontweight="bold",
                color=text_colors[level],
            )
    ax_map.set_xticks(np.arange(-0.5, len(dim_specs), 1), minor=True)
    ax_map.set_yticks(np.arange(-0.5, len(results), 1), minor=True)
    ax_map.grid(which="minor", color="white", linestyle="-", linewidth=2)
    ax_map.tick_params(which="minor", bottom=False, left=False)

    plt.tight_layout(rect=[0, 0.01, 1, 0.945], h_pad=2.4, w_pad=2.2)
    plt.savefig(target_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return target_path


def export_audit_bundle(
    results: Sequence[DatasetAuditResult],
    output_dir: str | Path,
    prefix: str = "auditoria",
) -> dict[str, Path]:
    """Exporta todos os artefatos (quadro CSV, matriz forense CSV, achados CSV, MD e PNG)."""
    if not results:
        raise ValueError("Nenhum resultado de auditoria para exportar.")
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    quadro_path = out_path / f"{prefix}_quadro_v2.csv"
    matrix_path = out_path / f"{prefix}_matriz_forense.csv"
    findings_path = out_path / f"{prefix}_achados_forenses.csv"
    markdown_path = out_path / f"{prefix}_relatorio.md"
    dashboard_path = out_path / f"{prefix}_painel_forense.png"

    build_quadro_dataframe(results).to_csv(
        quadro_path, index=False, encoding="utf-8-sig", lineterminator="\n"
    )
    build_forensic_matrix_dataframe(results).to_csv(
        matrix_path, index=False, encoding="utf-8-sig", lineterminator="\n"
    )
    build_findings_dataframe(results).to_csv(
        findings_path, index=False, encoding="utf-8-sig", lineterminator="\n"
    )
    generate_markdown_report(results, markdown_path)
    generate_comparative_dashboard(results, dashboard_path)

    return {
        "quadro_csv": quadro_path,
        "matriz_csv": matrix_path,
        "achados_csv": findings_path,
        "relatorio_md": markdown_path,
        "painel_png": dashboard_path,
    }
