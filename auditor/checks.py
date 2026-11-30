"""Blocos estatísticos puros (Blocos 1 a 5) do protocolo de auditoria v2."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency

from auditor.loader import PreparedDataset, build_missing_mask
from auditor.schema import (
    AuditConfig,
    AuditMetricRecord,
    NUMERIC_TYPES,
    ORDERED_TYPES,
)


def _record(
    dataset_name: str,
    block: str,
    item: str,
    metric: str,
    value: Any = None,
    reference_count: int | None = None,
    note: str = "",
) -> AuditMetricRecord:
    return AuditMetricRecord(
        dataset_name=dataset_name,
        block=block,
        item=item,
        metric=metric,
        value=value,
        reference_count=reference_count,
        status="indisponível" if note else "calculado",
        note=note,
    )


def get_valid_series(
    prepared: PreparedDataset,
    variable_name: str,
) -> tuple[pd.Series | None, str]:
    """Retorna a série válida sem ausentes ou o motivo da indisponibilidade."""
    if variable_name not in prepared.availability_reasons:
        return None, "Variável não configurada."
    if variable_name not in prepared.validated_series:
        return None, prepared.availability_reasons[variable_name]
    non_null_series = prepared.validated_series[variable_name].dropna()
    if len(non_null_series) == 0:
        return None, "Sem observações válidas."
    return non_null_series, ""


def compute_normalized_entropy(series: pd.Series) -> float:
    """Entropia de Shannon normalizada em [0, 1] (1 = distribuição perfeitamente uniforme)."""
    clean_series = series.dropna()
    probabilities = clean_series.value_counts(normalize=True).to_numpy(dtype=float)
    if len(probabilities) <= 1:
        return 0.0
    entropy_value = float(-np.sum(probabilities * np.log(probabilities)))
    return entropy_value / float(np.log(len(probabilities)))


def detect_internal_gaps(
    series: pd.Series,
    bins: int = 20,
    min_side_share: float = 0.02,
) -> list[str]:
    """Detecta classes internas vazias (0%) cercadas por massa relevante dos dois lados."""
    values = series.dropna().to_numpy(dtype=float)
    if len(values) < 20 or np.unique(values).size < 10:
        return []
    counts, bin_edges = np.histogram(values, bins=bins)
    detected_gaps: list[str] = []
    total_count = len(values)
    for bin_index in range(1, len(counts) - 1):
        if counts[bin_index] == 0:
            left_share = counts[:bin_index].sum() / total_count
            right_share = counts[bin_index + 1 :].sum() / total_count
            if left_share >= min_side_share and right_share >= min_side_share:
                detected_gaps.append(f"[{bin_edges[bin_index]:.4g}, {bin_edges[bin_index + 1]:.4g})")
    return detected_gaps


def run_quality_block(
    config: AuditConfig,
    prepared: PreparedDataset,
) -> tuple[list[AuditMetricRecord], dict[str, Any]]:
    """Bloco 1: inventário literal, taxas de ausência/validade, duplicatas, perfil e viés de nulos."""
    block_name = "1. Qualidade"
    records: list[AuditMetricRecord] = []
    row_count = prepared.row_count

    literal_inventory = pd.DataFrame(
        {
            "coluna": prepared.trimmed_frame.columns,
            "N": row_count,
            "vazios": prepared.trimmed_frame.eq("").sum().to_numpy(),
            "códigos N/A": prepared.trimmed_frame.eq("N/A").sum().to_numpy(),
        }
    )

    quality_table_rows: list[dict[str, Any]] = []
    literal_missing_counts = literal_inventory["vazios"] + literal_inventory["códigos N/A"]
    literal_max_missing_pct = (
        100.0 * float(literal_missing_counts.max()) / row_count
        if not literal_inventory.empty and row_count
        else 0.0
    )
    max_missing_pct = 0.0
    total_invalid_count = 0

    for quality_row in prepared.quality_rows:
        variable_name = quality_row["variável"]
        if variable_name not in prepared.validated_series:
            records.append(
                _record(
                    config.dataset_name,
                    block_name,
                    variable_name,
                    "Auditoria de valores",
                    note=quality_row["situação"],
                )
            )
            quality_table_rows.append(quality_row)
            continue

        missing_pct = 100.0 * quality_row["ausências totais"] / row_count
        present_count = quality_row["presentes"]
        invalid_pct = (100.0 * quality_row["inválidos"] / present_count) if present_count else None
        max_missing_pct = max(max_missing_pct, missing_pct)
        total_invalid_count += int(quality_row["inválidos"])

        enriched_row = {
            **quality_row,
            "% ausências totais": missing_pct,
            "% inválidos entre presentes": invalid_pct,
        }
        quality_table_rows.append(enriched_row)

        records.append(
            _record(config.dataset_name, block_name, variable_name, "% ausências totais", missing_pct, row_count)
        )
        records.append(
            _record(
                config.dataset_name,
                block_name,
                variable_name,
                "% inválidos entre presentes",
                invalid_pct,
                present_count,
                note="" if invalid_pct is not None else "Sem valores presentes.",
            )
        )

    integral_duplicates = int(prepared.raw_frame.duplicated().sum())
    records.append(
        _record(
            config.dataset_name,
            block_name,
            "CSV integral",
            "Linhas repetidas além da primeira",
            integral_duplicates,
            row_count,
        )
    )
    records.append(
        _record(
            config.dataset_name,
            block_name,
            "CSV integral",
            "% linhas inteiras repetidas",
            100.0 * integral_duplicates / row_count,
            row_count,
        )
    )

    identifier_duplicates = None
    if config.identifier_column and config.identifier_column in prepared.trimmed_frame.columns:
        identifier_duplicates = int(prepared.trimmed_frame[config.identifier_column].duplicated().sum())
        records.append(
            _record(
                config.dataset_name,
                block_name,
                f"Identificador ({config.identifier_column})",
                "IDs repetidos além do primeiro",
                identifier_duplicates,
                row_count,
            )
        )

    # Perfil substantivo
    profile_repetition_pct: float | None = None
    distinct_columns = {
        config.variables[field_name].column
        for field_name in config.profile_fields
        if field_name in prepared.validated_series
    }
    if len(distinct_columns) >= 2 and len(distinct_columns) == len(config.profile_fields):
        profile_frame = pd.DataFrame(
            {field_name: prepared.validated_series[field_name] for field_name in config.profile_fields}
        ).dropna()
        if not profile_frame.empty:
            complete_profiles = len(profile_frame)
            unique_profiles = len(profile_frame.drop_duplicates())
            profile_repetition_pct = 100.0 * (1.0 - unique_profiles / complete_profiles)
            records.append(
                _record(
                    config.dataset_name,
                    block_name,
                    "Perfil substantivo",
                    "Perfis distintos",
                    unique_profiles,
                    complete_profiles,
                )
            )
            records.append(
                _record(
                    config.dataset_name,
                    block_name,
                    "Perfil substantivo",
                    "% perfis repetidos",
                    profile_repetition_pct,
                    complete_profiles,
                )
            )
        else:
            records.append(
                _record(
                    config.dataset_name,
                    block_name,
                    "Perfil substantivo",
                    "% perfis repetidos",
                    note="Sem perfis completos nos campos selecionados.",
                )
            )
    else:
        records.append(
            _record(
                config.dataset_name,
                block_name,
                "Perfil substantivo",
                "% perfis repetidos",
                note="Selecione ao menos dois campos substantivos distintos e disponíveis.",
            )
        )

    # Teste de viés de ausência vs desfecho (MCAR check)
    missingness_bias_rows: list[dict[str, Any]] = []
    if config.target_variable and config.target_variable in prepared.validated_series:
        target_series = prepared.validated_series[config.target_variable]
        for variable_name, var_config in config.variables.items():
            if variable_name == config.target_variable or not var_config.column:
                continue
            if var_config.column not in prepared.trimmed_frame.columns:
                continue
            missing_indicator = build_missing_mask(
                prepared.trimmed_frame[var_config.column].fillna(""), var_config
            )
            missing_count = int(missing_indicator.sum())
            if missing_count == 0 or missing_count == row_count:
                continue
            contingency = pd.crosstab(missing_indicator, target_series.dropna())
            if contingency.shape[0] >= 2 and contingency.shape[1] >= 2:
                chi2_stat, p_value, _, _ = chi2_contingency(contingency)
                missingness_bias_rows.append(
                    {
                        "variável": variable_name,
                        "desfecho": config.target_variable,
                        "ausentes": missing_count,
                        "chi2": float(chi2_stat),
                        "p_valor": float(p_value),
                    }
                )
                records.append(
                    _record(
                        config.dataset_name,
                        block_name,
                        f"Ausência em {variable_name} × {config.target_variable}",
                        "p-valor qui-quadrado (viés de ausência)",
                        float(p_value),
                        int(contingency.to_numpy().sum()),
                    )
                )

    artifacts = {
        "literal_inventory": literal_inventory,
        "quality_table": pd.DataFrame(quality_table_rows),
        "missingness_bias": pd.DataFrame(missingness_bias_rows),
        "cols_with_empty": int(literal_inventory["vazios"].gt(0).sum()),
        "cols_with_na": int(literal_inventory["códigos N/A"].gt(0).sum()),
        "max_missing_pct": max_missing_pct,
        "literal_max_missing_pct": literal_max_missing_pct,
        "total_invalid": total_invalid_count,
        "integral_duplicates": integral_duplicates,
        "identifier_duplicates": identifier_duplicates,
        "profile_repetition_pct": profile_repetition_pct,
    }
    return records, artifacts


def run_distribution_block(
    config: AuditConfig,
    prepared: PreparedDataset,
) -> tuple[list[AuditMetricRecord], dict[str, Any]]:
    """Bloco 2: frequências, entropia normalizada e detecção de lacunas internas."""
    block_name = "2. Distribuições"
    records: list[AuditMetricRecord] = []
    frequency_tables: dict[str, pd.DataFrame] = {}
    entropies: dict[str, float] = {}
    detected_gaps: list[dict[str, Any]] = []

    for variable_name, var_config in config.variables.items():
        valid_series, reason = get_valid_series(prepared, variable_name)
        if reason or valid_series is None:
            records.append(_record(config.dataset_name, block_name, variable_name, "Frequências", note=reason))
            continue

        sample_size = len(valid_series)
        variable_type = var_config.variable_type
        is_categorical = variable_type in {"nominal", "ordinal"}
        use_exact_bins = is_categorical or (variable_type == "discreta" and valid_series.nunique() <= 30)

        if use_exact_bins:
            value_counts = valid_series.value_counts()
            if var_config.categories:
                value_counts = value_counts.reindex(list(var_config.categories), fill_value=0)
            elif variable_type == "discreta":
                value_counts = value_counts.sort_index()
            labels = list(value_counts.index)
            counts = value_counts.to_numpy()
        else:
            counts, bin_edges = np.histogram(valid_series, bins=var_config.histogram_bins)
            labels = [
                f"[{left_edge:.6g}, {right_edge:.6g}{']' if edge_index == len(counts) - 1 else ')'}"
                for edge_index, (left_edge, right_edge) in enumerate(zip(bin_edges[:-1], bin_edges[1:]))
            ]
            gaps = detect_internal_gaps(valid_series, bins=var_config.histogram_bins)
            if gaps:
                detected_gaps.append({"variável": variable_name, "lacunas": gaps})
                records.append(
                    _record(
                        config.dataset_name,
                        block_name,
                        variable_name,
                        "Lacunas internas (0% com ≥2% por lado)",
                        ", ".join(gaps),
                        sample_size,
                    )
                )

        freq_table = pd.DataFrame(
            {
                "valor ou classe": labels,
                "frequência": counts,
                "% válidos": 100.0 * counts / sample_size,
            }
        )
        if variable_type == "ordinal":
            freq_table["% acumulado"] = 100.0 * counts.cumsum() / sample_size
        frequency_tables[variable_name] = freq_table

        modal_row = freq_table.iloc[int(np.argmax(counts))]
        records.append(
            _record(
                config.dataset_name,
                block_name,
                variable_name,
                "Categoria, valor ou classe mais frequente",
                modal_row["valor ou classe"],
                sample_size,
            )
        )
        records.append(
            _record(
                config.dataset_name,
                block_name,
                variable_name,
                "% na categoria, valor ou classe modal",
                float(modal_row["% válidos"]),
                sample_size,
            )
        )
        records.append(
            _record(
                config.dataset_name,
                block_name,
                variable_name,
                "Valores distintos observados",
                int(valid_series.nunique()),
                sample_size,
            )
        )

        if is_categorical:
            entropy_val = compute_normalized_entropy(valid_series)
            entropies[variable_name] = entropy_val
            records.append(
                _record(
                    config.dataset_name,
                    block_name,
                    variable_name,
                    "Entropia normalizada (0–1)",
                    entropy_val,
                    sample_size,
                )
            )

    return records, {
        "frequency_tables": frequency_tables,
        "entropies": entropies,
        "detected_gaps": detected_gaps,
    }


def run_position_block(
    config: AuditConfig,
    prepared: PreparedDataset,
) -> tuple[list[AuditMetricRecord], dict[str, Any]]:
    """Bloco 3: posição, dispersão e taxa de outliers IQR."""
    block_name = "3. Posição e dispersão"
    records: list[AuditMetricRecord] = []
    summary_rows: list[dict[str, Any]] = []

    for variable_name, var_config in config.variables.items():
        valid_series, reason = get_valid_series(prepared, variable_name)
        variable_type = var_config.variable_type
        if reason or valid_series is None or variable_type == "nominal":
            records.append(
                _record(
                    config.dataset_name,
                    block_name,
                    variable_name,
                    "Resumo de posição e dispersão",
                    note=reason or "Escala nominal sem ordem.",
                )
            )
            continue

        sample_size = len(valid_series)
        if variable_type == "ordinal":
            order_list = list(var_config.categories)
            cumulative = (
                valid_series.value_counts().reindex(order_list, fill_value=0).cumsum().to_numpy() / sample_size
            )
            stats_map: dict[str, Any] = {
                quartile_label: order_list[
                    min(int(np.searchsorted(cumulative, prob, side="left")), len(order_list) - 1)
                ]
                for quartile_label, prob in (("Q1", 0.25), ("Mediana", 0.50), ("Q3", 0.75))
            }
        else:
            q1_val, median_val, q3_val = valid_series.quantile([0.25, 0.50, 0.75], interpolation="linear")
            iqr_val = float(q3_val - q1_val)
            outlier_count = (
                int(((valid_series < q1_val - 1.5 * iqr_val) | (valid_series > q3_val + 1.5 * iqr_val)).sum())
                if iqr_val > 0
                else 0
            )
            stats_map = {
                "Mínimo": float(valid_series.min()),
                "Q1": float(q1_val),
                "Mediana": float(median_val),
                "Q3": float(q3_val),
                "Máximo": float(valid_series.max()),
                "Média": float(valid_series.mean()),
                "Desvio padrão amostral": float(valid_series.std(ddof=1)) if sample_size > 1 else None,
                "Intervalo interquartil": iqr_val,
                "% outliers IQR (1,5×IQR)": 100.0 * outlier_count / sample_size,
            }

        summary_rows.append({"variável": variable_name, "n": sample_size, **stats_map})
        for metric_name, metric_value in stats_map.items():
            records.append(
                _record(
                    config.dataset_name,
                    block_name,
                    variable_name,
                    metric_name,
                    metric_value,
                    sample_size,
                    note="Desvio padrão requer n ≥ 2." if metric_value is None else "",
                )
            )

    return records, {"position_table": pd.DataFrame(summary_rows)}


def run_limits_block(
    config: AuditConfig,
    prepared: PreparedDataset,
) -> tuple[list[AuditMetricRecord], dict[str, Any]]:
    """Bloco 4: concentração nos limites declarados/observados e contraste com 5 vizinhos."""
    block_name = "4. Limites"
    records: list[AuditMetricRecord] = []
    limit_rows: list[dict[str, Any]] = []
    clipping_alerts: list[dict[str, Any]] = []

    for variable_name, var_config in config.variables.items():
        valid_series, reason = get_valid_series(prepared, variable_name)
        variable_type = var_config.variable_type
        if reason or valid_series is None or variable_type == "nominal":
            records.append(
                _record(
                    config.dataset_name,
                    block_name,
                    variable_name,
                    "Concentração nos limites",
                    note=reason or "Escala nominal sem extremos.",
                )
            )
            continue

        sample_size = len(valid_series)
        if variable_type == "ordinal":
            floor_value, ceiling_value = var_config.categories[0], var_config.categories[-1]
            origins = (var_config.scale_origin, var_config.scale_origin)
        else:
            declared_min, declared_max = var_config.limits
            floor_value = float(valid_series.min()) if declared_min is None else float(declared_min)
            ceiling_value = float(valid_series.max()) if declared_max is None else float(declared_max)
            origins = (
                "observado" if declared_min is None else "declarado",
                "observado" if declared_max is None else "declarado",
            )

        for side_label, bound_value, step_direction, origin_label in zip(
            ("piso", "teto"), (floor_value, ceiling_value), (1, -1), origins
        ):
            if variable_type == "ordinal":
                frequency = int(valid_series.eq(bound_value).sum())
            else:
                frequency = int(np.isclose(valid_series, float(bound_value), rtol=0, atol=1e-9).sum())
            percentage = 100.0 * frequency / sample_size
            item_label = f"{variable_name} · {side_label}"

            records.append(_record(config.dataset_name, block_name, item_label, "Valor do extremo", bound_value, sample_size))
            records.append(_record(config.dataset_name, block_name, item_label, "Origem do extremo", origin_label, sample_size))
            records.append(_record(config.dataset_name, block_name, item_label, "% no extremo", percentage, sample_size))

            row_entry: dict[str, Any] = {
                "variável": variable_name,
                "extremo": side_label,
                "valor do extremo": bound_value,
                "origem do extremo": origin_label,
                "n": sample_size,
                "frequência": frequency,
                "% no extremo": percentage,
                "contraste (p.p.)": None,
            }

            step_size = var_config.step
            if variable_type == "ordinal" or step_size is None:
                delta_note = "Contraste exige medida quantitativa com passo conhecido."
            elif float(ceiling_value) - float(floor_value) + 1e-9 < 5.0 * step_size:
                delta_note = "Intervalo comporta menos de cinco passos vizinhos."
            else:
                neighbors = [
                    float(bound_value) + step_direction * offset * step_size for offset in range(1, 6)
                ]
                neighbor_counts = [
                    int(np.isclose(valid_series, neighbor_val, rtol=0, atol=1e-9).sum())
                    for neighbor_val in neighbors
                ]
                contrast_pp = float(percentage - 100.0 * float(np.mean(neighbor_counts)) / sample_size)
                row_entry["vizinhos (valor: frequência)"] = ", ".join(
                    f"{val:.8g}: {cnt}" for val, cnt in zip(neighbors, neighbor_counts)
                )
                row_entry["contraste (p.p.)"] = contrast_pp
                delta_note = ""
                records.append(
                    _record(
                        config.dataset_name,
                        block_name,
                        item_label,
                        "Contraste com vizinhos (p.p.)",
                        contrast_pp,
                        sample_size,
                    )
                )
                if contrast_pp >= 1.0:
                    clipping_alerts.append(
                        {
                            "variável": variable_name,
                            "extremo": side_label,
                            "valor": bound_value,
                            "percentual": percentage,
                            "contraste_pp": contrast_pp,
                        }
                    )

            if delta_note:
                row_entry["observação"] = delta_note
                records.append(
                    _record(
                        config.dataset_name,
                        block_name,
                        item_label,
                        "Contraste com vizinhos (p.p.)",
                        reference_count=sample_size,
                        note=delta_note,
                    )
                )
            limit_rows.append(row_entry)

    return records, {
        "limits_table": pd.DataFrame(limit_rows),
        "clipping_alerts": clipping_alerts,
    }


def run_association_block(
    config: AuditConfig,
    prepared: PreparedDataset,
) -> tuple[list[AuditMetricRecord], dict[str, Any]]:
    """Bloco 5: correlações de Spearman, inversão de sinal e colinearidade determinística."""
    block_name = "5. Associação"
    records: list[AuditMetricRecord] = []
    association_rows: list[dict[str, Any]] = []

    if not config.pairs:
        records.append(_record(config.dataset_name, block_name, "Par", "Spearman", note="Nenhum par configurado."))
        return records, {"associations_table": pd.DataFrame()}

    for pair_cfg in config.pairs:
        left_name = pair_cfg.left_variable
        right_name = pair_cfg.right_variable
        pair_label = f"{left_name} × {right_name}"

        if left_name == right_name:
            records.append(
                _record(config.dataset_name, block_name, pair_label, "Spearman", note="Variáveis idênticas.")
            )
            continue

        availability_error = ""
        for endpoint_name in (left_name, right_name):
            _, reason = get_valid_series(prepared, endpoint_name)
            if reason:
                availability_error = f"{endpoint_name}: {reason}"
                break
            if config.variables[endpoint_name].variable_type not in ORDERED_TYPES:
                availability_error = f"{endpoint_name} precisa ser ordinal ou quantitativa."
                break

        if availability_error:
            records.append(
                _record(config.dataset_name, block_name, pair_label, "Spearman", note=availability_error)
            )
            continue

        paired_frame = pd.DataFrame(
            {
                left_name: prepared.validated_series[left_name],
                right_name: prepared.validated_series[right_name],
            }
        ).dropna()
        pair_count = len(paired_frame)
        if pair_count < 3 or paired_frame.nunique().min() < 2:
            records.append(
                _record(
                    config.dataset_name,
                    block_name,
                    pair_label,
                    "Spearman",
                    reference_count=pair_count,
                    note="Spearman requer ≥ 3 pares válidos e variação nas duas medidas.",
                )
            )
            continue

        normalized_ranks: list[np.ndarray] = []
        for endpoint_name in (left_name, right_name):
            col_series = paired_frame[endpoint_name]
            var_cfg = config.variables[endpoint_name]
            if var_cfg.variable_type == "ordinal":
                col_series = pd.Series(
                    pd.Categorical(col_series, categories=list(var_cfg.categories), ordered=True).codes,
                    index=paired_frame.index,
                )
            ranked = col_series.rank(method="average").to_numpy(dtype=float)
            centered = ranked - ranked.mean()
            normalized_ranks.append(centered / np.linalg.norm(centered))

        spearman_rho = float(np.clip(np.dot(normalized_ranks[0], normalized_ranks[1]), -1.0, 1.0))
        sign_inverted = False
        if pair_cfg.expected_sign == "positive" and spearman_rho <= -0.15:
            sign_inverted = True
        elif pair_cfg.expected_sign == "negative" and spearman_rho >= 0.15:
            sign_inverted = True

        records.append(_record(config.dataset_name, block_name, pair_label, "Spearman", spearman_rho, pair_count))
        association_rows.append(
            {
                "par": pair_label,
                "spearman": spearman_rho,
                "n": pair_count,
                "sinal_esperado": pair_cfg.expected_sign or "não especificado",
                "sinal_invertido": sign_inverted,
            }
        )

    return records, {"associations_table": pd.DataFrame(association_rows)}
