"""Avaliação opcional de regras exploratórias (post-hoc) isoladas do parecer a priori."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from protocolo.dados import MISSING_TOKENS, TableProfile


@dataclass(frozen=True)
class PostHocFinding:
    """Resultado de uma verificação exploratória post-hoc com explicação alternativa."""

    rule_name: str
    rule_type: str
    n_evaluable: int
    divergences: int
    divergence_pct: float | None
    compliance_pct: float | None
    severity: str
    summary: str
    alternative_explanation: str


def _resolve_series(profile: TableProfile, column_ref: str, numeric: bool = False) -> pd.Series:
    if column_ref not in profile.trimmed.columns:
        raise KeyError(f"Coluna '{column_ref}' não encontrada para regra post-hoc.")
    raw_series = profile.trimmed[column_ref]
    missing = raw_series.isin(MISSING_TOKENS)
    if numeric:
        cleaned = raw_series.mask(missing).str.replace(",", ".", regex=False)
        return pd.to_numeric(cleaned, errors="coerce").astype(float)
    return raw_series.mask(missing)


def _evaluate_atomic_condition(profile: TableProfile, condition: dict[str, Any]) -> tuple[pd.Series, pd.Series]:
    field_ref = str(condition["field"])
    operator = str(condition["op"])
    target_val = condition.get("value")

    if operator in {"lt", "le", "gt", "ge"}:
        series = _resolve_series(profile, field_ref, numeric=True)
        evaluable = series.notna()
        threshold = float(target_val)
        ops = {
            "lt": series.lt(threshold),
            "le": series.le(threshold),
            "gt": series.gt(threshold),
            "ge": series.ge(threshold),
        }
        return evaluable, ops[operator].fillna(False)

    series = _resolve_series(profile, field_ref, numeric=False).astype("string")
    evaluable = series.notna()
    if operator == "eq":
        matched = series.eq(str(target_val))
    elif operator == "ne":
        matched = series.ne(str(target_val))
    elif operator == "in":
        matched = series.isin([str(item) for item in target_val])
    else:
        raise ValueError(f"Operador não suportado em regra post-hoc: '{operator}'.")
    return evaluable, matched.fillna(False)


def _evaluate_rule(profile: TableProfile, rule_type: str, params: dict[str, Any]) -> tuple[int, int]:
    if rule_type == "linear_composite_cut":
        composite = pd.Series(0.0, index=profile.trimmed.index, dtype=float)
        evaluable = pd.Series(True, index=profile.trimmed.index, dtype=bool)
        for comp in params["components"]:
            col_series = _resolve_series(profile, str(comp["column"]), numeric=True)
            scale_max = float(comp["scale_max"])
            weight = float(comp["weight"])
            invert = bool(comp.get("invert", False))
            norm = ((scale_max - col_series) / scale_max) if invert else (col_series / scale_max)
            evaluable &= col_series.notna()
            composite = composite + weight * norm

        expected = pd.cut(
            composite,
            bins=[float(edge) for edge in params["bins"]],
            labels=[str(label) for label in params["labels"]],
        ).astype("string")
        target = _resolve_series(profile, str(params["target_column"]), numeric=False).astype("string")
        evaluable &= expected.notna() & target.notna()
        divergent = target.ne(expected)

    elif rule_type == "condition_violation":
        evaluable = pd.Series(True, index=profile.trimmed.index, dtype=bool)
        for cond in params.get("scope_conditions", []):
            cond_eval, cond_match = _evaluate_atomic_condition(profile, cond)
            evaluable &= cond_eval & cond_match
        divergent = pd.Series(True, index=profile.trimmed.index, dtype=bool)
        for cond in params["violation_conditions"]:
            cond_eval, cond_match = _evaluate_atomic_condition(profile, cond)
            evaluable &= cond_eval
            divergent &= cond_match

    elif rule_type == "physical_sum_max":
        total = pd.Series(0.0, index=profile.trimmed.index, dtype=float)
        evaluable = pd.Series(True, index=profile.trimmed.index, dtype=bool)
        for term in params["terms"]:
            col_series = _resolve_series(profile, str(term["column"]), numeric=True)
            evaluable &= col_series.notna()
            total = total + col_series * float(term.get("scale", 1.0))
        divergent = total.gt(float(params["max_total"]))

    else:
        raise ValueError(f"Tipo de regra post-hoc desconhecido: '{rule_type}'.")

    eval_mask = evaluable.fillna(False)
    div_mask = eval_mask & divergent.fillna(False)
    return int(eval_mask.sum()), int(div_mask.sum())


def avaliar_posthoc(profile: TableProfile, config_path: str | Path) -> list[PostHocFinding]:
    """Executa verificações exploratórias documentadas manualmente sem alterar o parecer a priori."""
    resolved = Path(config_path)
    if not resolved.is_file():
        return []
    payload = json.loads(resolved.read_text(encoding="utf-8"))
    findings: list[PostHocFinding] = []
    for rule in payload.get("regras", []):
        rule_name = str(rule["nome"])
        rule_type = str(rule["tipo"])
        alternative = str(rule.get("explicacao_alternativa", ""))
        declared_sev = str(rule.get("severidade_se_confirmada", "info"))
        n_eval, div_count = _evaluate_rule(profile, rule_type, rule["params"])
        div_pct = (100.0 * div_count / n_eval) if n_eval else None
        comp_pct = (100.0 - div_pct) if div_pct is not None else None

        if rule_type == "linear_composite_cut":
            triggered = div_pct is not None and div_pct <= 2.0
            severity = declared_sev if triggered else "info"
            summary = (
                f"Alvo reconstruído em {comp_pct:.2f}% ({n_eval - div_count}/{n_eval} registros; "
                f"{div_count} divergências de borda)."
                if comp_pct is not None
                else "Sem registros avaliáveis."
            )
        elif rule_type == "condition_violation":
            triggered = div_count >= 15 and (100.0 * div_count / max(1, profile.row_count) >= 1.0)
            severity = declared_sev if triggered else "info"
            summary = f"{div_count} casos observados em {n_eval} avaliáveis ({div_pct:.2f}%)." if div_pct is not None else "Sem registros avaliáveis."
        else:
            severity = "forte" if (div_count > 0) else "info"
            summary = f"{div_count} violações físicas em {n_eval} registros avaliáveis ({div_pct:.2f}%)." if div_pct is not None else "Sem registros avaliáveis."

        findings.append(
            PostHocFinding(
                rule_name=rule_name,
                rule_type=rule_type,
                n_evaluable=n_eval,
                divergences=div_count,
                divergence_pct=round(div_pct, 3) if div_pct is not None else None,
                compliance_pct=round(comp_pct, 2) if comp_pct is not None else None,
                severity=severity,
                summary=summary,
                alternative_explanation=alternative,
            )
        )
    return findings
