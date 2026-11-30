"""Motor declarativo de regras de consistência interna e plausibilidade cruzada (Bloco 6)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from auditor.loader import PreparedDataset
from auditor.schema import AuditConfig, AuditMetricRecord, ConsistencyRuleConfig


def _resolve_series(prepared: PreparedDataset, reference: str, numeric: bool = False) -> pd.Series:
    """Resolve uma referência por nome de variável mapeada ou cabeçalho literal do CSV."""
    if reference in prepared.validated_series:
        series = prepared.validated_series[reference]
    elif reference in prepared.trimmed_frame.columns:
        series = prepared.trimmed_frame[reference]
    else:
        raise KeyError(f"Referência de coluna/variável não encontrada na regra: '{reference}'.")

    if numeric:
        return pd.to_numeric(series, errors="coerce").astype(float)
    return series


def _evaluate_atomic_condition(prepared: PreparedDataset, condition: dict[str, Any]) -> tuple[pd.Series, pd.Series]:
    """Avalia uma condição atômica retornando (máscara_avaliável, máscara_verdadeira)."""
    field_ref = str(condition["field"])
    operator = str(condition["op"])
    target_val = condition.get("value")

    if operator in {"lt", "le", "gt", "ge"}:
        series = _resolve_series(prepared, field_ref, numeric=True)
        evaluable = series.notna()
        threshold = float(target_val)
        if operator == "lt":
            matched = series.lt(threshold)
        elif operator == "le":
            matched = series.le(threshold)
        elif operator == "gt":
            matched = series.gt(threshold)
        else:
            matched = series.ge(threshold)
        return evaluable, matched.fillna(False)

    series = _resolve_series(prepared, field_ref, numeric=False).astype("string")
    evaluable = series.notna()
    if operator == "eq":
        matched = series.eq(str(target_val))
    elif operator == "ne":
        matched = series.ne(str(target_val))
    elif operator == "in":
        allowed = [str(item) for item in target_val]
        matched = series.isin(allowed)
    elif operator == "not_empty":
        matched = series.ne("") & series.ne("N/A")
    else:
        raise ValueError(f"Operador desconhecido na condição: '{operator}'.")
    return evaluable, matched.fillna(False)


def _evaluate_rule(
    prepared: PreparedDataset,
    rule_config: ConsistencyRuleConfig,
) -> tuple[int, int]:
    """Avalia uma regra declarativa retornando (n_avaliável, divergências)."""
    rule_type = rule_config.rule_type
    params = rule_config.params

    if rule_type == "sum_equals":
        item_refs = [str(ref) for ref in params["item_columns"]]
        total_ref = str(params["total_column"])
        tolerance = float(params.get("tolerance", 1e-6))

        item_frame = pd.DataFrame({ref: _resolve_series(prepared, ref, numeric=True) for ref in item_refs})
        computed_sum = item_frame.sum(axis=1, min_count=len(item_refs))
        declared_total = _resolve_series(prepared, total_ref, numeric=True)
        evaluable = computed_sum.notna() & declared_total.notna()
        divergent = (computed_sum - declared_total).abs().gt(tolerance)

    elif rule_type == "cut_equals":
        source_refs = params.get("source_columns")
        if source_refs:
            source_frame = pd.DataFrame(
                {str(ref): _resolve_series(prepared, str(ref), numeric=True) for ref in source_refs}
            )
            agg_mode = str(params.get("aggregation", "max"))
            if agg_mode == "max":
                score_series = source_frame.max(axis=1)
            elif agg_mode == "sum":
                score_series = source_frame.sum(axis=1, min_count=len(source_refs))
            else:
                raise ValueError(f"Agregação não suportada em cut_equals: '{agg_mode}'.")
        else:
            score_series = _resolve_series(prepared, str(params["source_column"]), numeric=True)

        bins = [float(edge) for edge in params["bins"]]
        labels = [str(label) for label in params["labels"]]
        target_series = _resolve_series(prepared, str(params["target_column"]), numeric=False).astype("string")
        expected_labels = pd.cut(score_series, bins=bins, labels=labels).astype("string")
        evaluable = expected_labels.notna() & target_series.notna()
        divergent = target_series.ne(expected_labels)

    elif rule_type == "linear_formula":
        predictor = _resolve_series(prepared, str(params["predictor_column"]), numeric=True)
        target = _resolve_series(prepared, str(params["target_column"]), numeric=True)
        intercept = float(params["intercept"])
        slope = float(params["slope"])
        round_decimals = params.get("round_decimals")
        tolerance = float(params.get("tolerance", 1e-6))

        expected = intercept + slope * predictor
        if round_decimals is not None:
            expected = np.round(expected, int(round_decimals))
        evaluable = predictor.notna() & target.notna()
        divergent = (target - expected).abs().gt(tolerance)

    elif rule_type == "group_ratio":
        denominator = _resolve_series(prepared, str(params["denominator_column"]), numeric=True)
        numerator = _resolve_series(prepared, str(params["numerator_column"]), numeric=True)
        group_series = _resolve_series(prepared, str(params["group_column"]), numeric=False).astype("string")
        ratio_map = {str(key): float(val) for key, val in params["ratio_by_group"].items()}
        tolerance = float(params.get("tolerance", 1.0))

        mapped_ratios = group_series.map(ratio_map)
        expected_numerator = np.round(denominator * mapped_ratios)
        evaluable = denominator.notna() & numerator.notna() & mapped_ratios.notna()
        divergent = (numerator - expected_numerator).abs().gt(tolerance)

    elif rule_type == "linear_composite_cut":
        components = params["components"]
        composite_score = pd.Series(0.0, index=prepared.raw_frame.index, dtype=float)
        evaluable = pd.Series(True, index=prepared.raw_frame.index, dtype=bool)

        for comp in components:
            col_series = _resolve_series(prepared, str(comp["column"]), numeric=True)
            scale_max = float(comp["scale_max"])
            weight = float(comp["weight"])
            invert = bool(comp.get("invert", False))
            normalized = ((scale_max - col_series) / scale_max) if invert else (col_series / scale_max)
            evaluable &= col_series.notna()
            composite_score = composite_score + weight * normalized

        bins = [float(edge) for edge in params["bins"]]
        labels = [str(label) for label in params["labels"]]
        target_series = _resolve_series(prepared, str(params["target_column"]), numeric=False).astype("string")
        expected_labels = pd.cut(composite_score, bins=bins, labels=labels).astype("string")
        evaluable &= expected_labels.notna() & target_series.notna()
        divergent = target_series.ne(expected_labels)

    elif rule_type == "physical_sum_max":
        terms = params["terms"]
        max_total = float(params["max_total"])
        total_series = pd.Series(0.0, index=prepared.raw_frame.index, dtype=float)
        evaluable = pd.Series(True, index=prepared.raw_frame.index, dtype=bool)
        for term in terms:
            col_series = _resolve_series(prepared, str(term["column"]), numeric=True)
            scale_factor = float(term.get("scale", 1.0))
            evaluable &= col_series.notna()
            total_series = total_series + col_series * scale_factor
        divergent = total_series.gt(max_total)

    elif rule_type == "condition_violation":
        scope_conditions = params.get("scope_conditions", [])
        violation_conditions = params["violation_conditions"]
        evaluable = pd.Series(True, index=prepared.raw_frame.index, dtype=bool)
        for cond in scope_conditions:
            cond_eval, cond_match = _evaluate_atomic_condition(prepared, cond)
            evaluable &= cond_eval & cond_match

        divergent = pd.Series(True, index=prepared.raw_frame.index, dtype=bool)
        for cond in violation_conditions:
            cond_eval, cond_match = _evaluate_atomic_condition(prepared, cond)
            evaluable &= cond_eval
            divergent &= cond_match

    else:
        raise ValueError(f"Tipo de regra de consistência desconhecido: '{rule_type}'.")

    evaluable_count = int(evaluable.fillna(False).sum())
    divergent_count = int((evaluable.fillna(False) & divergent.fillna(False)).sum())
    return evaluable_count, divergent_count


def run_consistency_block(
    config: AuditConfig,
    prepared: PreparedDataset,
) -> tuple[list[AuditMetricRecord], dict[str, Any]]:
    """Executa todas as regras declarativas do Bloco 6 e devolve quadro + tabela resumo."""
    block_name = "6. Consistência"
    records: list[AuditMetricRecord] = []
    rows: list[dict[str, Any]] = []

    if not config.consistency_rules:
        records.append(
            AuditMetricRecord(
                dataset_name=config.dataset_name,
                block=block_name,
                item="Regras de consistência",
                metric="Divergências",
                status="indisponível",
                note="Nenhuma regra declarada para esta base.",
            )
        )
        return records, {"consistency_table": pd.DataFrame()}

    for rule_cfg in config.consistency_rules:
        evaluable_count, divergent_count = _evaluate_rule(prepared, rule_cfg)
        divergent_pct = (100.0 * divergent_count / evaluable_count) if evaluable_count else None
        rows.append(
            {
                "verificação": rule_cfg.name,
                "tipo_regra": rule_cfg.rule_type,
                "n avaliável": evaluable_count,
                "divergências": divergent_count,
                "% divergências": divergent_pct,
            }
        )
        records.append(
            AuditMetricRecord(
                dataset_name=config.dataset_name,
                block=block_name,
                item=rule_cfg.name,
                metric="Divergências",
                value=divergent_count if evaluable_count else None,
                reference_count=evaluable_count,
                status="calculado" if evaluable_count else "indisponível",
                note="" if evaluable_count else "Sem registros avaliáveis.",
            )
        )
        records.append(
            AuditMetricRecord(
                dataset_name=config.dataset_name,
                block=block_name,
                item=rule_cfg.name,
                metric="% divergências",
                value=divergent_pct,
                reference_count=evaluable_count,
                status="calculado" if evaluable_count else "indisponível",
                note="" if evaluable_count else "Sem registros avaliáveis.",
            )
        )

    return records, {"consistency_table": pd.DataFrame(rows)}
