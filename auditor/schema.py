"""Estruturas de dados tipadas e validação declarativa de configurações JSON."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

NUMERIC_TYPES = frozenset({"quantitativa", "discreta"})
ORDERED_TYPES = frozenset({"quantitativa", "discreta", "ordinal"})
VALID_VARIABLE_TYPES = frozenset({"quantitativa", "discreta", "ordinal", "nominal"})
VALID_EXPECTED_SIGNS = frozenset({"positive", "negative"})
VALID_RULE_TYPES = frozenset(
    {
        "sum_equals",
        "cut_equals",
        "linear_formula",
        "group_ratio",
        "linear_composite_cut",
        "physical_sum_max",
        "condition_violation",
    }
)
VALID_CONDITION_OPERATORS = frozenset({"lt", "le", "gt", "ge", "eq", "ne", "in", "not_empty"})


@dataclass(frozen=True)
class CsvOptions:
    """Parâmetros de leitura segura do arquivo CSV."""

    separator: str = ","
    encoding: str = "utf-8-sig"
    decimal: str = "."


@dataclass(frozen=True)
class VariableConfig:
    """Configuração declarativa de uma variável auditada."""

    name: str
    column: str | None
    variable_type: str
    unit: str = ""
    construct: str = ""
    direction: str = ""
    factor: float = 1.0
    step: float | None = None
    limits: tuple[float | None, float | None] = (None, None)
    domain: tuple[float | None, float | None] | None = None
    categories: tuple[str, ...] = ()
    missing_codes: tuple[str, ...] = ()
    not_applicable_codes: tuple[str, ...] = ()
    scale_origin: str = "categoria da escala"
    histogram_bins: int = 20

    def effective_domain(self) -> tuple[float | None, float | None]:
        """Retorna o domínio físico de validação (ou os limites declarados)."""
        if self.domain is not None:
            return self.domain
        return self.limits


@dataclass(frozen=True)
class PairConfig:
    """Par de variáveis ordenadas para auditoria de associação (Spearman)."""

    left_variable: str
    right_variable: str
    expected_sign: str | None = None  # "positive", "negative", ou None


@dataclass(frozen=True)
class ConsistencyRuleConfig:
    """Regra declarativa de consistência interna ou plausibilidade cruzada."""

    name: str
    rule_type: str
    params: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AuditConfig:
    """Especificação completa para auditar uma base CSV sob o protocolo v2."""

    dataset_name: str
    csv_path: str
    csv_options: CsvOptions
    metadata: dict[str, str]
    variables: dict[str, VariableConfig]
    profile_fields: tuple[str, ...]
    pairs: tuple[PairConfig, ...]
    consistency_rules: tuple[ConsistencyRuleConfig, ...] = ()
    target_variable: str | None = None
    primary_nominal_variable: str | None = None
    identifier_column: str | None = None


@dataclass
class AuditMetricRecord:
    """Linha padronizada do quadro comparativo v2."""

    dataset_name: str
    block: str
    item: str
    metric: str
    value: Any = None
    reference_count: int | None = None
    status: str = "calculado"
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "base": self.dataset_name,
            "bloco": self.block,
            "variável ou par": self.item,
            "métrica": self.metric,
            "valor": self.value,
            "n de referência": self.reference_count,
            "situação": self.status,
            "observação": self.note,
        }


@dataclass
class ForensicFinding:
    """Evidência estatística auditável acompanhada de explicação alternativa."""

    dataset_name: str
    block: str
    dimension: str
    severity: str  # "info", "atencao", "forte"
    evidence: str
    alternative_explanation: str

    def to_dict(self) -> dict[str, str]:
        return {
            "base": self.dataset_name,
            "bloco": self.block,
            "dimensão": self.dimension,
            "severidade": self.severity,
            "evidência": self.evidence,
            "explicação alternativa": self.alternative_explanation,
        }


@dataclass
class DatasetAuditResult:
    """Resultado consolidado da auditoria de uma única base."""

    config: AuditConfig
    row_count: int
    column_count: int
    metric_records: list[AuditMetricRecord]
    findings: list[ForensicFinding]
    forensic_summary: dict[str, Any]
    tables: dict[str, Any]


def _finite_float(value: Any, label: str) -> float:
    """Converte para float e rejeita NaN/infinito com mensagem explícita."""
    try:
        converted = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Valor numérico inválido em {label}: {value!r}") from exc
    if not math.isfinite(converted):
        raise ValueError(f"Valor numérico precisa ser finito em {label}: {value!r}")
    return converted


def _parse_bounds(raw_bounds: list[Any] | None, label: str = "limites") -> tuple[float | None, float | None]:
    if raw_bounds is None:
        return (None, None)
    if not isinstance(raw_bounds, (list, tuple)) or len(raw_bounds) != 2:
        raise ValueError(f"{label.capitalize()} devem conter exatamente 2 elementos: {raw_bounds}")
    lower = None if raw_bounds[0] is None else _finite_float(raw_bounds[0], f"{label}[0]")
    upper = None if raw_bounds[1] is None else _finite_float(raw_bounds[1], f"{label}[1]")
    if lower is not None and upper is not None and lower > upper:
        raise ValueError(f"{label.capitalize()} invertidos: ({lower}, {upper})")
    return (lower, upper)


def _require_reference(params: dict[str, Any], key: str, rule_name: str) -> str:
    value = params.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Regra '{rule_name}' exige o campo textual '{key}'.")
    return value


def _validate_bins_and_labels(params: dict[str, Any], rule_name: str) -> None:
    bins = params.get("bins")
    labels = params.get("labels")
    if not isinstance(bins, (list, tuple)) or len(bins) < 2:
        raise ValueError(f"Regra '{rule_name}' exige 'bins' com pelo menos 2 valores.")
    numeric_bins = [_finite_float(edge, f"bins de '{rule_name}'") for edge in bins]
    if any(right <= left for left, right in zip(numeric_bins, numeric_bins[1:])):
        raise ValueError(f"Regra '{rule_name}' exige 'bins' estritamente crescentes: {numeric_bins}.")
    if not isinstance(labels, (list, tuple)) or len(labels) != len(numeric_bins) - 1:
        raise ValueError(
            f"Regra '{rule_name}' exige {len(numeric_bins) - 1} rótulos, "
            f"mas recebeu {0 if labels is None else len(labels)}."
        )
    if any(not str(label).strip() for label in labels):
        raise ValueError(f"Regra '{rule_name}' contém rótulo vazio em 'labels'.")


def _validate_conditions(raw_conditions: Any, rule_name: str, key: str) -> None:
    if not isinstance(raw_conditions, (list, tuple)) or not raw_conditions:
        raise ValueError(f"Regra '{rule_name}' exige uma lista não vazia em '{key}'.")
    for index, condition in enumerate(raw_conditions):
        if not isinstance(condition, dict):
            raise ValueError(f"Condição {index} de '{rule_name}' precisa ser um objeto JSON.")
        field_ref = condition.get("field")
        if not isinstance(field_ref, str) or not field_ref.strip():
            raise ValueError(f"Condição {index} de '{rule_name}' exige 'field' textual.")
        operator = condition.get("op")
        if operator not in VALID_CONDITION_OPERATORS:
            raise ValueError(
                f"Operador inválido na condição {index} de '{rule_name}': {operator!r}. "
                f"Use um de {sorted(VALID_CONDITION_OPERATORS)}."
            )
        if operator == "in":
            if not isinstance(condition.get("value"), (list, tuple)) or not condition["value"]:
                raise ValueError(f"Condição {index} de '{rule_name}' com op='in' exige lista de valores.")
        elif operator != "not_empty" and "value" not in condition:
            raise ValueError(f"Condição {index} de '{rule_name}' com op='{operator}' exige 'value'.")


def _validate_rule_config(raw_rule: dict[str, Any]) -> ConsistencyRuleConfig:
    """Valida uma regra declarativa antes de ela chegar ao motor de execução."""
    if not isinstance(raw_rule, dict):
        raise ValueError(f"Definição de regra inválida: {raw_rule!r}")

    name = str(raw_rule.get("name", "")).strip()
    if not name:
        raise ValueError("Toda regra de consistência precisa de um 'name' não vazio.")

    rule_type = str(raw_rule.get("rule_type", "")).strip()
    if rule_type not in VALID_RULE_TYPES:
        raise ValueError(f"Tipo de regra desconhecido em '{name}': {rule_type!r}.")

    params = raw_rule.get("params", {})
    if not isinstance(params, dict):
        raise ValueError(f"Os 'params' da regra '{name}' precisam ser um objeto JSON.")

    if rule_type == "sum_equals":
        item_columns = params.get("item_columns")
        if not isinstance(item_columns, (list, tuple)) or not item_columns:
            raise ValueError(f"Regra '{name}' exige 'item_columns' não vazio.")
        _require_reference(params, "total_column", name)

    elif rule_type == "cut_equals":
        source_columns = params.get("source_columns")
        if source_columns is not None:
            if not isinstance(source_columns, (list, tuple)) or not source_columns:
                raise ValueError(f"Regra '{name}' exige 'source_columns' não vazio.")
            if str(params.get("aggregation", "max")) not in {"max", "sum"}:
                raise ValueError(f"Agregação não suportada em '{name}': {params.get('aggregation')!r}.")
        else:
            _require_reference(params, "source_column", name)
        _require_reference(params, "target_column", name)
        _validate_bins_and_labels(params, name)

    elif rule_type == "linear_formula":
        _require_reference(params, "predictor_column", name)
        _require_reference(params, "target_column", name)
        _finite_float(params.get("intercept"), f"intercept de '{name}'")
        _finite_float(params.get("slope"), f"slope de '{name}'")
        if params.get("round_decimals") is not None:
            decimals = _finite_float(params["round_decimals"], f"round_decimals de '{name}'")
            if decimals < 0 or not decimals.is_integer():
                raise ValueError(f"'round_decimals' deve ser inteiro não negativo em '{name}'.")
        if _finite_float(params.get("tolerance", 1e-6), f"tolerance de '{name}'") < 0:
            raise ValueError(f"'tolerance' não pode ser negativa em '{name}'.")

    elif rule_type == "group_ratio":
        _require_reference(params, "denominator_column", name)
        _require_reference(params, "numerator_column", name)
        _require_reference(params, "group_column", name)
        ratio_by_group = params.get("ratio_by_group")
        if not isinstance(ratio_by_group, dict) or not ratio_by_group:
            raise ValueError(f"Regra '{name}' exige 'ratio_by_group' não vazio.")
        for group_key, ratio_value in ratio_by_group.items():
            _finite_float(ratio_value, f"ratio_by_group[{group_key!r}] de '{name}'")
        if _finite_float(params.get("tolerance", 1.0), f"tolerance de '{name}'") < 0:
            raise ValueError(f"'tolerance' não pode ser negativa em '{name}'.")

    elif rule_type == "linear_composite_cut":
        components = params.get("components")
        if not isinstance(components, (list, tuple)) or not components:
            raise ValueError(f"Regra '{name}' exige 'components' não vazio.")
        for index, component in enumerate(components):
            if not isinstance(component, dict):
                raise ValueError(f"Componente {index} de '{name}' precisa ser um objeto JSON.")
            _require_reference(component, "column", name)
            if _finite_float(component.get("scale_max"), f"scale_max de '{name}'") <= 0:
                raise ValueError(f"'scale_max' precisa ser positivo em '{name}'.")
            _finite_float(component.get("weight"), f"weight de '{name}'")
        _require_reference(params, "target_column", name)
        _validate_bins_and_labels(params, name)

    elif rule_type == "physical_sum_max":
        terms = params.get("terms")
        if not isinstance(terms, (list, tuple)) or not terms:
            raise ValueError(f"Regra '{name}' exige 'terms' não vazio.")
        for index, term in enumerate(terms):
            if not isinstance(term, dict):
                raise ValueError(f"Termo {index} de '{name}' precisa ser um objeto JSON.")
            _require_reference(term, "column", name)
            _finite_float(term.get("scale", 1.0), f"scale de '{name}'")
        _finite_float(params.get("max_total"), f"max_total de '{name}'")

    elif rule_type == "condition_violation":
        _validate_conditions(params.get("violation_conditions"), name, "violation_conditions")
        if "scope_conditions" in params:
            _validate_conditions(params["scope_conditions"], name, "scope_conditions")

    return ConsistencyRuleConfig(name=name, rule_type=rule_type, params=dict(params))


def parse_audit_config(raw_payload: dict[str, Any]) -> AuditConfig:
    """Valida e converte um dicionário em AuditConfig imutável."""
    if not isinstance(raw_payload, dict):
        raise ValueError("A configuração precisa ser um objeto JSON.")

    raw_dataset_name = raw_payload.get("dataset_name")
    raw_csv_path = raw_payload.get("csv_path")
    dataset_name = "" if raw_dataset_name is None else str(raw_dataset_name).strip()
    csv_path = "" if raw_csv_path is None else str(raw_csv_path).strip()
    if not dataset_name or not csv_path:
        raise ValueError("Os campos 'dataset_name' e 'csv_path' são obrigatórios.")

    raw_csv_opts = raw_payload.get("csv_options", {})
    if not isinstance(raw_csv_opts, dict):
        raise ValueError("'csv_options' precisa ser um objeto JSON.")
    csv_options = CsvOptions(
        separator=str(raw_csv_opts.get("separator", ",")),
        encoding=str(raw_csv_opts.get("encoding", "utf-8-sig")),
        decimal=str(raw_csv_opts.get("decimal", ".")),
    )
    if len(csv_options.separator) != 1:
        raise ValueError("'csv_options.separator' deve ter exatamente 1 caractere.")
    if len(csv_options.decimal) != 1:
        raise ValueError("'csv_options.decimal' deve ter exatamente 1 caractere.")

    raw_variables = raw_payload.get("variables", {})
    if not isinstance(raw_variables, dict):
        raise ValueError("'variables' precisa ser um objeto JSON com nomes de variáveis.")

    variables: dict[str, VariableConfig] = {}
    for variable_name, raw_var in raw_variables.items():
        if not isinstance(raw_var, dict):
            raise ValueError(f"Definição da variável '{variable_name}' precisa ser um objeto JSON.")
        variable_type = str(raw_var.get("type", "")).strip()
        if variable_type not in VALID_VARIABLE_TYPES:
            raise ValueError(f"Tipo inválido para '{variable_name}': {variable_type!r}")

        raw_categories = raw_var.get("order" if variable_type == "ordinal" else "categories", [])
        if not isinstance(raw_categories, (list, tuple)):
            raise ValueError(f"'categories'/'order' de '{variable_name}' precisa ser uma lista.")
        categories = tuple(str(item).strip() for item in raw_categories)
        if variable_type == "ordinal" and (len(categories) < 2 or len(set(categories)) != len(categories)):
            raise ValueError(f"Variável ordinal '{variable_name}' exige ≥ 2 categorias distintas.")

        raw_missing_codes = raw_var.get("missing_codes", [])
        raw_not_applicable_codes = raw_var.get("not_applicable_codes", [])
        if not isinstance(raw_missing_codes, (list, tuple)) or not isinstance(
            raw_not_applicable_codes, (list, tuple)
        ):
            raise ValueError(f"'missing_codes' e 'not_applicable_codes' de '{variable_name}' precisam ser listas.")
        missing_codes = tuple(str(code).strip() for code in raw_missing_codes)
        not_applicable_codes = tuple(str(code).strip() for code in raw_not_applicable_codes)
        if set(missing_codes) & set(not_applicable_codes):
            raise ValueError(f"Códigos de ausência e não aplicabilidade sobrepostos em '{variable_name}'.")
        if set(categories) & (set(missing_codes) | set(not_applicable_codes)):
            raise ValueError(f"Categoria válida coincide com código de ausência em '{variable_name}'.")

        factor = _finite_float(raw_var.get("factor", 1.0), f"factor de '{variable_name}'")
        if factor <= 0:
            raise ValueError(f"Fator de conversão deve ser positivo em '{variable_name}'.")

        raw_step = raw_var.get("step")
        step = None if raw_step is None else _finite_float(raw_step, f"step de '{variable_name}'")
        if step is not None and step <= 0:
            raise ValueError(f"Passo deve ser positivo em '{variable_name}'.")

        limits = _parse_bounds(raw_var.get("limits"), f"limites de '{variable_name}'")
        domain = _parse_bounds(raw_var["domain"], f"domínio de '{variable_name}'") if "domain" in raw_var else None

        histogram_bins = int(raw_var.get("histogram_bins", 20))
        if histogram_bins < 1:
            raise ValueError(f"'histogram_bins' deve ser ≥ 1 em '{variable_name}'.")

        raw_column = raw_var.get("column")
        column = None if raw_column is None or not str(raw_column).strip() else str(raw_column).strip()

        variables[variable_name] = VariableConfig(
            name=variable_name,
            column=column,
            variable_type=variable_type,
            unit=str(raw_var.get("unit", "")),
            construct=str(raw_var.get("construct", "")),
            direction=str(raw_var.get("direction", "")),
            factor=factor,
            step=step,
            limits=limits,
            domain=domain,
            categories=categories,
            missing_codes=missing_codes,
            not_applicable_codes=not_applicable_codes,
            scale_origin=str(raw_var.get("scale_origin", "categoria da escala")),
            histogram_bins=histogram_bins,
        )

    pairs: list[PairConfig] = []
    raw_pairs = raw_payload.get("pairs", [])
    if not isinstance(raw_pairs, (list, tuple)):
        raise ValueError("'pairs' precisa ser uma lista.")
    for raw_pair in raw_pairs:
        if isinstance(raw_pair, dict):
            left_raw = raw_pair.get("left")
            right_raw = raw_pair.get("right")
            if left_raw is None or right_raw is None:
                raise ValueError(f"Par precisa declarar 'left' e 'right': {raw_pair}")
            left_name = str(left_raw)
            right_name = str(right_raw)
            expected_sign = raw_pair.get("expected_sign")
        elif isinstance(raw_pair, (list, tuple)) and len(raw_pair) >= 2:
            left_name = str(raw_pair[0])
            right_name = str(raw_pair[1])
            expected_sign = raw_pair[2] if len(raw_pair) >= 3 else None
        else:
            raise ValueError(f"Definição de par inválida: {raw_pair}")

        for endpoint in (left_name, right_name):
            if endpoint not in variables:
                raise ValueError(
                    f"Par '{left_name} × {right_name}' referencia variável não declarada: '{endpoint}'."
                )
        if left_name == right_name:
            raise ValueError(f"Par inválido com a mesma variável nos dois lados: '{left_name}'.")
        if expected_sign is not None and expected_sign not in VALID_EXPECTED_SIGNS:
            raise ValueError(
                f"Sinal esperado inválido no par '{left_name} × {right_name}': {expected_sign!r}."
            )
        pairs.append(
            PairConfig(left_variable=left_name, right_variable=right_name, expected_sign=expected_sign)
        )

    raw_rules = raw_payload.get("consistency_rules", [])
    if not isinstance(raw_rules, (list, tuple)):
        raise ValueError("'consistency_rules' precisa ser uma lista.")
    consistency_rules = tuple(_validate_rule_config(raw_rule) for raw_rule in raw_rules)

    raw_profile_fields = raw_payload.get("profile_fields", [])
    if not isinstance(raw_profile_fields, (list, tuple)):
        raise ValueError("'profile_fields' precisa ser uma lista.")
    profile_fields = tuple(str(field_name) for field_name in raw_profile_fields)
    if len(set(profile_fields)) != len(profile_fields):
        raise ValueError("'profile_fields' contém variáveis repetidas.")
    unknown_profile_fields = [field_name for field_name in profile_fields if field_name not in variables]
    if unknown_profile_fields:
        raise ValueError(
            "Campos de perfil não declarados em 'variables': " + ", ".join(unknown_profile_fields)
        )

    target_variable = raw_payload.get("target_variable")
    if target_variable is not None and target_variable not in variables:
        raise ValueError(f"'target_variable' não declarada em 'variables': {target_variable!r}.")

    primary_nominal_variable = raw_payload.get("primary_nominal_variable")
    if primary_nominal_variable is not None and primary_nominal_variable not in variables:
        raise ValueError(
            f"'primary_nominal_variable' não declarada em 'variables': {primary_nominal_variable!r}."
        )

    identifier_column = raw_payload.get("identifier_column")
    identifier_column = (
        None
        if identifier_column is None or not str(identifier_column).strip()
        else str(identifier_column).strip()
    )

    raw_metadata = raw_payload.get("metadata", {})
    if not isinstance(raw_metadata, dict):
        raise ValueError("'metadata' precisa ser um objeto JSON.")

    return AuditConfig(
        dataset_name=dataset_name,
        csv_path=csv_path,
        csv_options=csv_options,
        metadata={str(key): str(val) for key, val in raw_metadata.items()},
        variables=variables,
        profile_fields=profile_fields,
        pairs=tuple(pairs),
        consistency_rules=consistency_rules,
        target_variable=target_variable,
        primary_nominal_variable=primary_nominal_variable,
        identifier_column=identifier_column,
    )


def load_audit_config(config_path: str | Path) -> AuditConfig:
    """Lê e valida um arquivo JSON de configuração de auditoria."""
    resolved_path = Path(config_path)
    with resolved_path.open("r", encoding="utf-8") as file_handle:
        raw_payload = json.load(file_handle)
    return parse_audit_config(raw_payload)
