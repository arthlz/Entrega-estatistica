"""Síntese forense: extrai achados auditáveis sempre pareados com explicação alternativa."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from auditor.schema import AuditConfig, ForensicFinding


def extract_forensic_findings(
    config: AuditConfig,
    row_count: int,
    quality_artifacts: dict[str, Any],
    distribution_artifacts: dict[str, Any],
    limits_artifacts: dict[str, Any],
    association_artifacts: dict[str, Any],
    consistency_artifacts: dict[str, Any],
) -> tuple[list[ForensicFinding], dict[str, Any]]:
    """Consolida sinais estatísticos dos Blocos 1–6 sem inferências deterministas apressadas."""
    findings: list[ForensicFinding] = []
    dataset_name = config.dataset_name

    # 1. Ausência total de nulos + 0 inválidos em bases grandes
    if (
        row_count >= 1000
        and quality_artifacts["cols_with_empty"] == 0
        and quality_artifacts["cols_with_na"] == 0
        and quality_artifacts["total_invalid"] == 0
    ):
        findings.append(
            ForensicFinding(
                dataset_name=dataset_name,
                block="1. Qualidade",
                dimension="Qualidade/Ruído",
                severity="atencao",
                evidence=f"0 células vazias, 0 códigos N/A e 0 inválidos em {row_count:,} registros.",
                alternative_explanation=(
                    "Pode refletir geração sintética limpa, mas também ocorre em formulários digitais "
                    "com todos os campos obrigatórios e validação estrita na entrada ou pré-filtragem."
                ),
            )
        )

    # 2. Taxas exatas/redondas de ausência concentradas em poucas colunas
    quality_table: pd.DataFrame = quality_artifacts["quality_table"]
    if not quality_table.empty and "% ausências totais" in quality_table.columns:
        cols_with_missing = quality_table[quality_table["% ausências totais"].fillna(0) > 0]
        if 1 <= len(cols_with_missing) <= 2 and row_count >= 2000:
            pct_list = [
                f"{row['variável']}: {row['% ausências totais']:.2f}%"
                for _, row in cols_with_missing.iterrows()
            ]
            findings.append(
                ForensicFinding(
                    dataset_name=dataset_name,
                    block="1. Qualidade",
                    dimension="Qualidade/Ruído",
                    severity="atencao",
                    evidence=f"Ausências concentradas em apenas {len(cols_with_missing)} campo(s) ({', '.join(pct_list)}).",
                    alternative_explanation=(
                        "Compatível com injeção probabilística de NaN em base sintética, mas também pode "
                        "resultar de perguntas sensíveis opcionais em um questionário com demais campos obrigatórios."
                    ),
                )
            )

    # 3. Uniformidade quase perfeita em variáveis NOMINAIS (escalas Likert ordinais podem variar livremente)
    entropies: dict[str, float] = distribution_artifacts["entropies"]
    freq_tables: dict[str, pd.DataFrame] = distribution_artifacts["frequency_tables"]
    for variable_name, entropy_value in entropies.items():
        var_cfg = config.variables.get(variable_name)
        if var_cfg is None or var_cfg.variable_type != "nominal":
            continue
        distinct_count = (
            int((freq_tables[variable_name]["frequência"] > 0).sum())
            if variable_name in freq_tables
            else 0
        )
        if entropy_value >= 0.99 and distinct_count >= 3:
            findings.append(
                ForensicFinding(
                    dataset_name=dataset_name,
                    block="2. Distribuições",
                    dimension="Uniformidade",
                    severity="forte",
                    evidence=(
                        f"Variável nominal '{variable_name}' ({distinct_count} categorias) exibe entropia "
                        f"normalizada de {entropy_value:.4f} (quase perfeitamente uniforme)."
                    ),
                    alternative_explanation=(
                        "Forte indício de sorteio equiprovável em gerador sintético; alternativamente, "
                        "poderia ocorrer apenas em coleta estratificada por cotas rigidamente balanceadas."
                    ),
                )
            )

    # 4. Lacunas internas (gaps de 0%)
    detected_gaps = distribution_artifacts["detected_gaps"]
    if detected_gaps:
        gap_desc = "; ".join(f"{item['variável']}: {', '.join(item['lacunas'])}" for item in detected_gaps)
        findings.append(
            ForensicFinding(
                dataset_name=dataset_name,
                block="2. Distribuições",
                dimension="Lacunas (Gaps)",
                severity="forte",
                evidence=f"Lacuna(s) interna(s) com 0% de frequência em {len(detected_gaps)} variável(is): {gap_desc}.",
                alternative_explanation=(
                    "Assinatura típica de amostragem por regimes separados ou regra condicional em gerador; "
                    "em dados reais, exigiria um critério explícito de exclusão de faixa na seleção amostral."
                ),
            )
        )

    # 5. Clipping nos extremos (contraste >= +3 p.p. é forte)
    clipping_alerts = limits_artifacts["clipping_alerts"]
    strong_clips = [item for item in clipping_alerts if item["contraste_pp"] >= 3.0]
    if strong_clips:
        clip_summary = "; ".join(
            f"{item['variável']} ({item['extremo']}={item['valor']:g}): {item['percentual']:.2f}% ({item['contraste_pp']:+.2f} p.p.)"
            for item in strong_clips
        )
        findings.append(
            ForensicFinding(
                dataset_name=dataset_name,
                block="4. Limites",
                dimension="Clipping Extremos",
                severity="forte",
                evidence=f"Empilhamento acentuado nos extremos: {clip_summary}.",
                alternative_explanation=(
                    "Característico de truncamento algorítmico (clip) de distribuições simuladas; "
                    "em escalas reais, parte do pico pode refletir efeito piso/teto natural (ex.: GPA 4,0 ou 0 sintomas)."
                ),
            )
        )

    # 6. Associações (colinearidade quase determinística, cadeia artificialmente alta ou inversão de sinal)
    assoc_table: pd.DataFrame = association_artifacts["associations_table"]
    max_abs_spearman: float | None = None
    max_spearman_pair = "N/A"
    if not assoc_table.empty:
        abs_values = assoc_table["spearman"].abs()
        best_idx = int(abs_values.idxmax())
        max_abs_spearman = float(abs_values.iloc[best_idx])
        max_spearman_pair = str(assoc_table.loc[best_idx, "par"])

        deterministic_pairs = assoc_table[abs_values >= 0.95]
        if not deterministic_pairs.empty:
            pairs_text = "; ".join(
                f"{row['par']} (ρ={row['spearman']:.3f})" for _, row in deterministic_pairs.iterrows()
            )
            findings.append(
                ForensicFinding(
                    dataset_name=dataset_name,
                    block="5. Associação",
                    dimension="Fórmulas/Colinearidade",
                    severity="forte",
                    evidence=f"Colinearidade quase determinística (|ρ| ≥ 0,95): {pairs_text}.",
                    alternative_explanation=(
                        "Indica relação funcional direta entre variáveis geradas por equação com ruído mínimo; "
                        "em bases reais, só ocorreria se duas colunas medissem a mesma grandeza em unidades distintas."
                    ),
                )
            )
        elif (abs_values >= 0.65).sum() >= 3:
            high_count = int((abs_values >= 0.65).sum())
            findings.append(
                ForensicFinding(
                    dataset_name=dataset_name,
                    block="5. Associação",
                    dimension="Fórmulas/Colinearidade",
                    severity="forte",
                    evidence=(
                        f"{high_count} pares distintos atingem |Spearman| ≥ 0,65 "
                        f"(máximo: {max_spearman_pair}, |ρ|={max_abs_spearman:.3f})."
                    ),
                    alternative_explanation=(
                        "Padrão típico de gerador estrutural em cadeia com baixo ruído; "
                        "em estudos observacionais reais, correlações simultâneas tão altas exigiriam estratos extremos."
                    ),
                )
            )

        inverted_pairs = assoc_table[assoc_table["sinal_invertido"]]
        if not inverted_pairs.empty:
            inv_text = "; ".join(
                f"{row['par']} (ρ={row['spearman']:.3f}, esperado: {row['sinal_esperado']})"
                for _, row in inverted_pairs.iterrows()
            )
            findings.append(
                ForensicFinding(
                    dataset_name=dataset_name,
                    block="5. Associação",
                    dimension="Sinal/Alvo",
                    severity="forte",
                    evidence=f"Inversão de sinal em relação à direção esperada: {inv_text}.",
                    alternative_explanation=(
                        "Sugere erro de sinal na equação do gerador sintético ou codificação invertida "
                        "não documentada na variável de desfecho."
                    ),
                )
            )

    # 7. Consistência interna e plausibilidade (Bloco 6)
    cons_table: pd.DataFrame = consistency_artifacts["consistency_table"]
    if not cons_table.empty:
        for _, row in cons_table.iterrows():
            rule_type = str(row["tipo_regra"])
            div_pct = row["% divergências"]
            divergent_count = int(row["divergências"]) if pd.notna(row["divergências"]) else 0
            evaluable_count = int(row["n avaliável"]) if pd.notna(row["n avaliável"]) else 0
            if div_pct is None or evaluable_count == 0:
                continue

            if rule_type in {"linear_formula", "group_ratio"} and div_pct <= 1.0:
                findings.append(
                    ForensicFinding(
                        dataset_name=dataset_name,
                        block="6. Consistência",
                        dimension="Fórmulas/Colinearidade",
                        severity="forte",
                        evidence=(
                            f"Regra funcional exata confirmada: '{row['verificação']}' "
                            f"({divergent_count}/{evaluable_count} divergências; {div_pct:.2f}%)."
                        ),
                        alternative_explanation=(
                            "Comprova dependência determinística entre colunas (típico de dataset sintético "
                            "ou de colunas calculadas a partir de uma única fonte no pré-processamento)."
                        ),
                    )
                )
            elif rule_type == "linear_composite_cut" and div_pct <= 2.0:
                findings.append(
                    ForensicFinding(
                        dataset_name=dataset_name,
                        block="6. Consistência",
                        dimension="Sinal/Alvo",
                        severity="forte",
                        evidence=(
                            f"Alvo reconstruído em {100.0 - div_pct:.2f}% por fórmula linear composta: "
                            f"'{row['verificação']}' ({divergent_count}/{evaluable_count} bordas)."
                        ),
                        alternative_explanation=(
                            "Indica que o rótulo-alvo foi derivado diretamente das variáveis preditoras "
                            "(risco de vazamento de alvo em ML), seja no gerador sintético ou no pós-processamento."
                        ),
                    )
                )
            elif rule_type == "condition_violation":
                total_share_pct = 100.0 * divergent_count / max(1, row_count)
                if divergent_count >= 15 and total_share_pct >= 2.0:
                    findings.append(
                        ForensicFinding(
                            dataset_name=dataset_name,
                            block="6. Consistência",
                            dimension="Plausibilidade Demográfica",
                            severity="forte",
                            evidence=(
                                f"Violação sistemática de plausibilidade: '{row['verificação']}' "
                                f"em {divergent_count}/{evaluable_count} casos ({div_pct:.2f}% do escopo; {total_share_pct:.2f}% da base)."
                            ),
                            alternative_explanation=(
                                "Forte indício de amostragem independente de colunas demográficas em gerador; "
                                "em pesquisas humanas, erros de preenchimento costumam ser raros e dispersos."
                            ),
                        )
                    )
                elif divergent_count >= 15 and total_share_pct >= 1.0:
                    findings.append(
                        ForensicFinding(
                            dataset_name=dataset_name,
                            block="6. Consistência",
                            dimension="Plausibilidade Demográfica",
                            severity="atencao",
                            evidence=(
                                f"Inconsistência demográfica moderada: '{row['verificação']}' "
                                f"em {divergent_count}/{evaluable_count} casos ({total_share_pct:.2f}% da base)."
                            ),
                            alternative_explanation=(
                                "Pode refletir alunos com atraso escolar/educação de adultos ou cauda de distribuição "
                                "simulada sem truncamento por faixa etária."
                            ),
                        )
                    )

    # Construir linha resumo para matriz forense comparativa
    limits_table: pd.DataFrame = limits_artifacts["limits_table"]
    max_contrast_pp: float | None = None
    critical_extreme = "N/A"
    if not limits_table.empty and "contraste (p.p.)" in limits_table.columns:
        valid_contrasts = limits_table.dropna(subset=["contraste (p.p.)"])
        if not valid_contrasts.empty:
            best_limit_idx = int(valid_contrasts["contraste (p.p.)"].astype(float).idxmax())
            max_contrast_pp = float(valid_contrasts.loc[best_limit_idx, "contraste (p.p.)"])
            extreme_var = valid_contrasts.loc[best_limit_idx, "variável"]
            extreme_side = valid_contrasts.loc[best_limit_idx, "extremo"]
            extreme_val = valid_contrasts.loc[best_limit_idx, "valor do extremo"]
            critical_extreme = f"{extreme_var} ({extreme_side}={extreme_val:g})"

    primary_nom_var = config.primary_nominal_variable
    if primary_nom_var is None and entropies:
        primary_nom_var = next(iter(entropies.keys()))
    primary_entropy = entropies.get(primary_nom_var) if primary_nom_var else None

    strong_finding_count = sum(1 for item in findings if item.severity == "forte")
    attention_finding_count = sum(1 for item in findings if item.severity == "atencao")

    if strong_finding_count >= 3:
        verdict = "Indício forte de base sintética"
    elif strong_finding_count >= 1:
        verdict = "Indício moderado — revisar achados"
    else:
        verdict = "Sem indícios fortes — compatível com dados reais"

    forensic_summary = {
        "Base": dataset_name,
        "Arquivo": Path(config.csv_path).name,
        "N": row_count,
        "Colunas": len(quality_artifacts["literal_inventory"]),
        "Veredito (triagem)": verdict,
        "Cols c/ Vazios": quality_artifacts["cols_with_empty"],
        "Cols c/ N/A": quality_artifacts["cols_with_na"],
        "Máx % Ausência (variáveis auditadas)": round(float(quality_artifacts["max_missing_pct"]), 2),
        "Máx % Ausência (todas as colunas)": round(
            float(quality_artifacts["literal_max_missing_pct"]), 2
        ),
        "Inválidos": int(quality_artifacts["total_invalid"]),
        "% Repetição Perfil": (
            round(float(quality_artifacts["profile_repetition_pct"]), 2)
            if quality_artifacts["profile_repetition_pct"] is not None
            else None
        ),
        "Entropia Nominal Principal": round(float(primary_entropy), 4) if primary_entropy is not None else None,
        "Variável Nominal Principal": primary_nom_var or "N/A",
        "Lacunas (Gaps)": len(detected_gaps),
        "Máx Contraste (p.p.)": round(max_contrast_pp, 2) if max_contrast_pp is not None else None,
        "Extremo Crítico": critical_extreme,
        "Máx |Spearman|": round(max_abs_spearman, 3) if max_abs_spearman is not None else None,
        "Par Crítico": max_spearman_pair,
        "Alertas Fortes": strong_finding_count,
        "Alertas Atenção": attention_finding_count,
    }
    return findings, forensic_summary
