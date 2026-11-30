"""Ingestão segura de arquivos CSV e validação tipada das colunas."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from auditor.schema import AuditConfig, NUMERIC_TYPES, VariableConfig


@dataclass
class PreparedDataset:
    """Estado validado e imutável dos dados prontos para os blocos de auditoria."""

    raw_frame: pd.DataFrame
    trimmed_frame: pd.DataFrame
    validated_series: dict[str, pd.Series]
    availability_reasons: dict[str, str]
    quality_rows: list[dict[str, Any]]
    row_count: int
    column_count: int
    resolved_csv_path: Path


def resolve_csv_path(csv_path: str, base_dirs: tuple[Path, ...] = ()) -> Path:
    """Localiza o CSV na pasta direta, nos diretórios informados ou em ``dados/``."""
    direct_path = Path(csv_path)
    if direct_path.is_file():
        return direct_path

    package_root = Path(__file__).resolve().parent.parent
    roots = [Path(directory) for directory in base_dirs]
    roots.extend((Path.cwd(), Path.cwd().parent, package_root, Path("Projeto")))

    candidate_roots: list[Path] = []
    for root in roots:
        candidate_roots.append(root)
        if root.name.lower() != "dados":
            candidate_roots.append(root / "dados")
    candidate_roots.extend((Path.cwd() / "dados", package_root / "dados"))

    unique_roots: list[Path] = []
    seen_roots: set[Path] = set()
    for root in candidate_roots:
        resolved_root = root.resolve()
        if resolved_root in seen_roots:
            continue
        seen_roots.add(resolved_root)
        unique_roots.append(resolved_root)

    for root in unique_roots:
        candidate = root / direct_path.name
        if candidate.is_file():
            return candidate
        nested = root / csv_path
        if nested.is_file():
            return nested

    searched = ", ".join(str(root) for root in unique_roots)
    raise FileNotFoundError(
        f"Arquivo CSV não encontrado: '{csv_path}'. Diretórios procurados: {searched}."
    )


def load_raw_dataset(config: AuditConfig, search_dirs: tuple[Path, ...] = ()) -> tuple[pd.DataFrame, Path]:
    """Carrega o CSV preservando strings literais sem inferência automática de NaN."""
    resolved_path = resolve_csv_path(config.csv_path, base_dirs=search_dirs)
    try:
        raw_frame = pd.read_csv(
            resolved_path,
            dtype="string",
            keep_default_na=False,
            sep=config.csv_options.separator,
            encoding=config.csv_options.encoding,
        )
    except UnicodeDecodeError as exc:
        raise ValueError(
            f"Falha ao decodificar '{resolved_path.name}' com encoding="
            f"'{config.csv_options.encoding}'. Ajuste 'csv_options.encoding' no JSON "
            "(por exemplo, 'latin-1' ou 'cp1252')."
        ) from exc
    except pd.errors.EmptyDataError as exc:
        raise ValueError(f"Arquivo CSV vazio: '{resolved_path.name}'.") from exc
    except pd.errors.ParserError as exc:
        raise ValueError(
            f"Falha ao interpretar '{resolved_path.name}' com separador="
            f"'{config.csv_options.separator}'. Ajuste 'csv_options.separator' no JSON."
        ) from exc
    raw_frame.columns = raw_frame.columns.str.strip()
    if raw_frame.columns.has_duplicates:
        raise ValueError(f"Cabeçalhos duplicados encontrados em '{resolved_path.name}'.")
    if len(raw_frame) == 0:
        raise ValueError(f"Arquivo CSV sem registros: '{resolved_path.name}'.")
    return raw_frame, resolved_path


def build_missing_mask(series: pd.Series, variable_config: VariableConfig) -> pd.Series:
    """Marca ausências e não aplicabilidades usando os códigos declarados na variável."""
    missing_set = set(variable_config.missing_codes) | {"", "N/A"}
    return series.isin(missing_set | set(variable_config.not_applicable_codes))


def _validate_single_variable(
    trimmed_frame: pd.DataFrame,
    variable_config: VariableConfig,
    decimal_separator: str,
) -> tuple[pd.Series | None, str, dict[str, Any]]:
    row_count = len(trimmed_frame)
    column_name = variable_config.column
    if column_name is None or column_name not in trimmed_frame.columns:
        reason = (
            "Medida sem coluna mapeada."
            if column_name is None
            else f"Cabeçalho ausente no CSV: {column_name}."
        )
        return None, reason, {
            "variável": variable_config.name,
            "coluna": column_name,
            "situação": reason,
        }

    original_text = trimmed_frame[column_name].fillna("")
    missing_set = set(variable_config.missing_codes) | {"", "N/A"}
    not_applicable_set = set(variable_config.not_applicable_codes)

    skip_mask = original_text.isin(not_applicable_set)
    common_missing_mask = original_text.isin(missing_set)
    total_missing_mask = build_missing_mask(original_text, variable_config)

    if variable_config.variable_type in NUMERIC_TYPES:
        text_for_parsing = original_text.mask(total_missing_mask)
        if decimal_separator != ".":
            text_for_parsing = text_for_parsing.str.replace(decimal_separator, ".", regex=False)
        parsed_numeric = pd.to_numeric(text_for_parsing, errors="coerce").astype(float)
        scaled_values = parsed_numeric * variable_config.factor

        invalid_mask = ~np.isfinite(scaled_values)
        if variable_config.variable_type == "discreta":
            invalid_mask |= ~np.isclose(parsed_numeric, np.round(parsed_numeric), rtol=0, atol=1e-9)

        domain_min, domain_max = variable_config.effective_domain()
        if domain_min is not None:
            invalid_mask |= scaled_values.lt(domain_min) & ~np.isclose(scaled_values, domain_min, rtol=0, atol=1e-9)
        if domain_max is not None:
            invalid_mask |= scaled_values.gt(domain_max) & ~np.isclose(scaled_values, domain_max, rtol=0, atol=1e-9)
        validated_values = scaled_values
    else:
        validated_values = original_text
        if variable_config.categories:
            invalid_mask = ~original_text.isin(variable_config.categories)
        else:
            invalid_mask = pd.Series(False, index=trimmed_frame.index)

    invalid_mask &= ~total_missing_mask
    clean_series = validated_values.mask(total_missing_mask | invalid_mask)

    quality_row = {
        "variável": variable_config.name,
        "coluna": column_name,
        "situação": "disponível",
        "N": row_count,
        "ausências comuns": int(common_missing_mask.sum()),
        "saltos documentados": int(skip_mask.sum()),
        "ausências totais": int(total_missing_mask.sum()),
        "presentes": int((~total_missing_mask).sum()),
        "inválidos": int(invalid_mask.sum()),
        "válidos": int(clean_series.count()),
    }
    return clean_series, "", quality_row


def prepare_validated_dataset(
    config: AuditConfig,
    search_dirs: tuple[Path, ...] = (),
) -> PreparedDataset:
    """Executa leitura segura e validação de todas as variáveis declaradas."""
    raw_frame, resolved_path = load_raw_dataset(config, search_dirs=search_dirs)
    trimmed_frame = raw_frame.apply(lambda column_series: column_series.str.strip())

    validated_series: dict[str, pd.Series] = {}
    availability_reasons: dict[str, str] = {}
    quality_rows: list[dict[str, Any]] = []

    for variable_name, variable_config in config.variables.items():
        clean_series, reason, quality_row = _validate_single_variable(
            trimmed_frame=trimmed_frame,
            variable_config=variable_config,
            decimal_separator=config.csv_options.decimal,
        )
        availability_reasons[variable_name] = reason
        quality_rows.append(quality_row)
        if clean_series is not None:
            validated_series[variable_name] = clean_series

    return PreparedDataset(
        raw_frame=raw_frame,
        trimmed_frame=trimmed_frame,
        validated_series=validated_series,
        availability_reasons=availability_reasons,
        quality_rows=quality_rows,
        row_count=len(raw_frame),
        column_count=len(raw_frame.columns),
        resolved_csv_path=resolved_path,
    )
