"""Orquestrador principal da auditoria estatística e construtor de configuração automática."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from auditor.checks import (
    run_association_block,
    run_distribution_block,
    run_limits_block,
    run_position_block,
    run_quality_block,
)
from auditor.forensics import extract_forensic_findings
from auditor.loader import prepare_validated_dataset
from auditor.rules import run_consistency_block
from auditor.schema import (
    AuditConfig,
    DatasetAuditResult,
    load_audit_config,
    parse_audit_config,
)


_IDENTIFIER_PATTERN = re.compile(r"(^|_)id($|_)|timestamp|uuid|guid")


def _infer_numeric_step(values: pd.Series, is_discrete: bool) -> float | None:
    """Infere o passo mínimo de resolução de uma série numérica."""
    if is_discrete:
        return 1.0
    unique_sorted = np.sort(values.dropna().unique())
    if len(unique_sorted) < 2:
        return None
    diffs = np.diff(unique_sorted)
    positive_diffs = diffs[diffs > 1e-9]
    if len(positive_diffs) == 0:
        return None
    min_step = float(np.round(np.min(positive_diffs), 4))
    return min_step if min_step > 0 else None


def build_auto_config(
    csv_path: str | Path,
    dataset_name: str | None = None,
    separator: str = ",",
    encoding: str = "utf-8-sig",
    decimal: str = ".",
) -> AuditConfig:
    """Gera automaticamente um AuditConfig para auditar qualquer CSV inédito sem JSON prévio."""
    resolved_csv = Path(csv_path).expanduser().resolve()
    if not resolved_csv.is_file():
        raise FileNotFoundError(f"Arquivo CSV não encontrado para auditoria automática: '{csv_path}'.")

    raw_frame = pd.read_csv(
        resolved_csv,
        dtype="string",
        keep_default_na=False,
        sep=separator,
        encoding=encoding,
    )
    raw_frame.columns = raw_frame.columns.str.strip()
    if raw_frame.columns.has_duplicates:
        raise ValueError(f"Cabeçalhos duplicados encontrados em '{resolved_csv.name}'.")
    if len(raw_frame) == 0:
        raise ValueError(f"Arquivo CSV sem registros: '{resolved_csv.name}'.")
    trimmed = raw_frame.apply(lambda col_series: col_series.str.strip())
    row_count = len(trimmed)

    variables_payload: dict[str, dict[str, Any]] = {}
    numeric_var_names: list[str] = []
    nominal_var_names: list[str] = []
    identifier_column: str | None = None

    for column_name in trimmed.columns:
        non_empty = trimmed[column_name][~trimmed[column_name].isin({"", "N/A"})]
        if len(non_empty) == 0:
            variables_payload[column_name] = {"column": column_name, "type": "nominal"}
            continue

        # Detectar coluna de ID provável (alta unicidade textual ou nome com id)
        lower_col = column_name.lower()
        unique_ratio = non_empty.nunique() / max(1, len(non_empty))
        if _IDENTIFIER_PATTERN.search(lower_col) and unique_ratio >= 0.98 and identifier_column is None:
            identifier_column = column_name
            continue

        parse_candidate = non_empty.str.replace(decimal, ".", regex=False) if decimal != "." else non_empty
        parsed_numeric = pd.to_numeric(parse_candidate, errors="coerce")
        numeric_ratio = float(parsed_numeric.notna().mean())

        if numeric_ratio >= 0.95:
            valid_nums = parsed_numeric.dropna().astype(float)
            is_discrete = bool(np.isclose(valid_nums, np.round(valid_nums), atol=1e-9).all())
            step_val = _infer_numeric_step(valid_nums, is_discrete=is_discrete)
            variables_payload[column_name] = {
                "column": column_name,
                "type": "discreta" if is_discrete else "quantitativa",
                "step": step_val,
            }
            numeric_var_names.append(column_name)
        else:
            variables_payload[column_name] = {
                "column": column_name,
                "type": "nominal",
            }
            if 2 <= non_empty.nunique() <= 30:
                nominal_var_names.append(column_name)

    # Selecionar até 6 campos substantivos de perfil
    profile_fields = (numeric_var_names[:4] + nominal_var_names[:2])[:6]

    # Gerar até 10 pares numéricos de maior correlação potencial (ou primeiros pares)
    pairs_payload: list[dict[str, Any]] = []
    selected_numeric = numeric_var_names[:5]
    for left_index in range(len(selected_numeric)):
        for right_index in range(left_index + 1, len(selected_numeric)):
            pairs_payload.append(
                {
                    "left": selected_numeric[left_index],
                    "right": selected_numeric[right_index],
                }
            )

    payload: dict[str, Any] = {
        "dataset_name": dataset_name or resolved_csv.stem,
        "csv_path": str(resolved_csv),
        "csv_options": {
            "separator": separator,
            "encoding": encoding,
            "decimal": decimal,
        },
        "metadata": {
            "fonte": resolved_csv.name,
            "modo": "Configuração inferida automaticamente (modo auto)",
            "unidade de observação": f"1 registro por linha ({row_count:,} linhas)".replace(",", "."),
        },
        "variables": variables_payload,
        "profile_fields": profile_fields,
        "pairs": pairs_payload[:10],
        "consistency_rules": [],
        "primary_nominal_variable": nominal_var_names[0] if nominal_var_names else None,
        "identifier_column": identifier_column,
    }
    return parse_audit_config(payload)


class StatisticalAuditor:
    """Orquestrador modular do protocolo de auditoria estatística e forense v2."""

    def __init__(self, search_dirs: tuple[str | Path, ...] = ()) -> None:
        self._search_dirs = tuple(Path(directory) for directory in search_dirs)

    def audit(self, config: AuditConfig) -> DatasetAuditResult:
        """Executa os 6 blocos analíticos e a síntese forense sobre um AuditConfig."""
        prepared = prepare_validated_dataset(config, search_dirs=self._search_dirs)

        quality_records, quality_artifacts = run_quality_block(config, prepared)
        distribution_records, distribution_artifacts = run_distribution_block(config, prepared)
        position_records, position_artifacts = run_position_block(config, prepared)
        limits_records, limits_artifacts = run_limits_block(config, prepared)
        association_records, association_artifacts = run_association_block(config, prepared)
        consistency_records, consistency_artifacts = run_consistency_block(config, prepared)

        all_records = (
            quality_records
            + distribution_records
            + position_records
            + limits_records
            + association_records
            + consistency_records
        )

        findings, forensic_summary = extract_forensic_findings(
            config=config,
            row_count=prepared.row_count,
            quality_artifacts=quality_artifacts,
            distribution_artifacts=distribution_artifacts,
            limits_artifacts=limits_artifacts,
            association_artifacts=association_artifacts,
            consistency_artifacts=consistency_artifacts,
        )

        tables = {
            "literal_inventory": quality_artifacts["literal_inventory"],
            "quality_table": quality_artifacts["quality_table"],
            "missingness_bias": quality_artifacts["missingness_bias"],
            "frequency_tables": distribution_artifacts["frequency_tables"],
            "position_table": position_artifacts["position_table"],
            "limits_table": limits_artifacts["limits_table"],
            "associations_table": association_artifacts["associations_table"],
            "consistency_table": consistency_artifacts["consistency_table"],
        }

        return DatasetAuditResult(
            config=config,
            row_count=prepared.row_count,
            column_count=prepared.column_count,
            metric_records=all_records,
            findings=findings,
            forensic_summary=forensic_summary,
            tables=tables,
        )

    def audit_from_config(self, config_path: str | Path) -> DatasetAuditResult:
        """Carrega um arquivo JSON de configuração e executa a auditoria."""
        resolved_config_path = Path(config_path)
        config = load_audit_config(resolved_config_path)
        extra_dirs = self._search_dirs + (resolved_config_path.parent, resolved_config_path.parent.parent)
        local_auditor = StatisticalAuditor(search_dirs=extra_dirs)
        return local_auditor.audit(config)

    def audit_batch(self, config_paths: list[str | Path]) -> list[DatasetAuditResult]:
        """Executa auditorias independentes para uma lista de arquivos JSON."""
        return [self.audit_from_config(path_item) for path_item in config_paths]
