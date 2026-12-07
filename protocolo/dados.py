"""Ingestão segura de CSVs, inferência de tipos e cálculo de estatísticas descritivas."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
import warnings

import numpy as np
import pandas as pd
from scipy import stats


MISSING_TOKENS = frozenset({"", "N/A", "NA", "n/a", "na", "nan", "NaN", "null", "NULL", "None", "-"})
_MAX_CATEGORICAL_LEVELS = 30


@dataclass
class TableProfile:
    """Representação auditável de um CSV carregado sem configuração prévia."""

    name: str
    path: Path
    raw: pd.DataFrame
    trimmed: pd.DataFrame
    separator: str
    encoding: str
    column_types: dict[str, str]
    numeric_series: dict[str, pd.Series]
    inferred_steps: dict[str, float | None]
    position_table: pd.DataFrame
    categorical_table: pd.DataFrame
    quality_summary: dict[str, object]

    @property
    def row_count(self) -> int:
        return len(self.trimmed)

    @property
    def col_count(self) -> int:
        return self.trimmed.shape[1]

    def columns_of(self, *kinds: str) -> list[str]:
        return [column for column, kind in self.column_types.items() if kind in kinds]


def resolver_csv(csv_path: str | Path, base_dirs: tuple[Path, ...] = ()) -> Path:
    """Localiza o arquivo CSV diretamente, nos diretórios informados ou em ``dados/``."""
    direct = Path(csv_path).expanduser()
    if direct.is_file():
        return direct.resolve()

    repo_root = Path(__file__).resolve().parent.parent
    candidate_roots: list[Path] = []
    for base in (*base_dirs, Path.cwd(), Path.cwd().parent, repo_root):
        candidate_roots.append(base)
        if base.name.lower() != "dados":
            candidate_roots.append(base / "dados")

    seen: set[Path] = set()
    for root in candidate_roots:
        resolved_root = root.resolve()
        if resolved_root in seen:
            continue
        seen.add(resolved_root)
        for candidate in (resolved_root / direct.name, resolved_root / csv_path):
            if candidate.is_file():
                return candidate

    searched = ", ".join(str(path) for path in sorted(seen))
    raise FileNotFoundError(f"Arquivo CSV não encontrado: '{csv_path}'. Procurado em: {searched}.")


def _sniff_separator(sample: str) -> str:
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def _read_csv_safe(path: Path) -> tuple[pd.DataFrame, str, str]:
    """Lê qualquer CSV como texto puro detectando encoding e separador."""
    last_error: Exception | None = None
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            sample = path.read_text(encoding=encoding)[:65536]
            separator = _sniff_separator(sample)
            frame = pd.read_csv(
                path,
                dtype="string",
                keep_default_na=False,
                sep=separator,
                encoding=encoding,
            )
            frame.columns = frame.columns.str.strip()
            if frame.empty:
                raise ValueError(f"Arquivo CSV sem registros: '{path.name}'.")
            if frame.columns.has_duplicates:
                raise ValueError(f"Cabeçalhos duplicados encontrados em '{path.name}'.")
            return frame, separator, encoding
        except UnicodeDecodeError as exc:
            last_error = exc
    raise ValueError(f"Falha ao decodificar '{path.name}'.") from last_error


def _to_numeric(series: pd.Series) -> pd.Series:
    cleaned = series.where(~series.isin(MISSING_TOKENS))
    return pd.to_numeric(cleaned.str.replace(",", ".", regex=False), errors="coerce").astype(float)


def _infer_column_type(series: pd.Series) -> str:
    present = series[~series.isin(MISSING_TOKENS)]
    if present.empty:
        return "vazia"
    unique_ratio = present.nunique() / len(present)
    parsed = _to_numeric(present)
    if parsed.notna().mean() >= 0.95:
        values = parsed.dropna()
        fractional_share = float((~np.isclose(values, np.round(values), atol=1e-9)).mean())
        if unique_ratio >= 0.98 and fractional_share == 0.0:
            return "identificador"
        return "numerica"
    if unique_ratio >= 0.90:
        return "identificador"
    return "categorica" if present.nunique() <= _MAX_CATEGORICAL_LEVELS else "texto"


def infer_resolution_step(values: np.ndarray) -> float | None:
    """Infere a resolução dominante δ (1, 0,1 ou 0,01) tolerando raras digitações anômalas."""
    if len(values) < 10:
        return None
    for scale, step in ((1.0, 1.0), (10.0, 0.1), (100.0, 0.01)):
        if float(np.mean(np.isclose(values * scale, np.round(values * scale), atol=1e-9))) >= 0.98:
            return step
    return None


def normalized_entropy(counts: np.ndarray) -> float:
    """Entropia de Shannon normalizada em [0, 1] (1 = distribuição perfeitamente uniforme)."""
    if len(counts) < 2 or counts.sum() == 0:
        return 0.0
    probs = counts / counts.sum()
    probs = probs[probs > 0]
    return float(-(probs * np.log(probs)).sum() / np.log(len(counts)))


def _build_position_table(numeric_series: dict[str, pd.Series]) -> pd.DataFrame:
    """Calcula medidas de posição, variabilidade e formato (Bloco 3 do protocolo)."""
    rows: list[dict[str, object]] = []
    for column, series in numeric_series.items():
        clean = series.dropna()
        n = len(clean)
        if n == 0:
            continue
        q1, median, q3 = clean.quantile([0.25, 0.50, 0.75], interpolation="linear")
        iqr = float(q3 - q1)
        if iqr > 0:
            outliers = int(((clean < q1 - 1.5 * iqr) | (clean > q3 + 1.5 * iqr)).sum())
        else:
            outliers = 0
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            skewness = float(stats.skew(clean)) if clean.nunique() > 1 else 0.0
            kurtosis = float(stats.kurtosis(clean)) if clean.nunique() > 1 else 0.0
        rows.append(
            {
                "variavel": column,
                "n": n,
                "media": round(float(clean.mean()), 4),
                "desvio_padrao": round(float(clean.std(ddof=1)), 4) if n > 1 else None,
                "minimo": round(float(clean.min()), 4),
                "Q1": round(float(q1), 4),
                "mediana": round(float(median), 4),
                "Q3": round(float(q3), 4),
                "IIQ": round(iqr, 4),
                "maximo": round(float(clean.max()), 4),
                "assimetria": round(skewness, 3),
                "curtose": round(kurtosis, 3),
                "outliers_iqr_pct": round(100.0 * outliers / n, 2),
            }
        )
    return pd.DataFrame(rows)


def _build_categorical_table(trimmed: pd.DataFrame, categorical_cols: list[str]) -> pd.DataFrame:
    """Resume distribuições de frequências, moda, cauda rara e entropia normalizada."""
    rows: list[dict[str, object]] = []
    for column in categorical_cols:
        present = trimmed[column][~trimmed[column].isin(MISSING_TOKENS)]
        if present.empty:
            continue
        counts = present.value_counts()
        n = int(counts.sum())
        if len(counts) < 2:
            continue
        chi2_stat, chi2_p = stats.chisquare(counts.to_numpy())
        rows.append(
            {
                "variavel": column,
                "n": n,
                "niveis": int(len(counts)),
                "moda": str(counts.index[0]),
                "moda_pct": round(100.0 * float(counts.iloc[0]) / n, 2),
                "menor_nivel": str(counts.index[-1]),
                "menor_nivel_pct": round(100.0 * float(counts.iloc[-1]) / n, 2),
                "niveis_abaixo_1pct": int((counts / n < 0.01).sum()),
                "entropia_norm": round(normalized_entropy(counts.to_numpy()), 4),
                "chi2_uniforme": round(float(chi2_stat), 2),
                "p_uniforme": float(chi2_p),
            }
        )
    return pd.DataFrame(rows)


def _build_quality_summary(
    raw: pd.DataFrame,
    trimmed: pd.DataFrame,
    column_types: dict[str, str],
    numeric_series: dict[str, pd.Series],
) -> dict[str, object]:
    """Inventário literal de vazios, códigos N/A, duplicatas integrais e perfis substantivos."""
    row_count = len(trimmed)
    empty_cols = int(trimmed.eq("").sum().gt(0).sum())
    na_cols = int(trimmed.isin(["N/A", "NA", "n/a", "na"]).sum().gt(0).sum())
    integral_duplicates = int(raw.duplicated().sum())

    # Seleciona até 6 colunas substantivas com variação para estimar repetição de perfil a priori.
    candidate_cols = [
        col
        for col, kind in column_types.items()
        if kind in ("numerica", "categorica")
        and trimmed[col][~trimmed[col].isin(MISSING_TOKENS)].nunique() >= 2
    ][:6]

    profile_repetition_pct: float | None = None
    if len(candidate_cols) >= 2:
        subset = trimmed[candidate_cols]
        complete_mask = ~subset.isin(MISSING_TOKENS).any(axis=1)
        complete_profiles = subset[complete_mask]
        if not complete_profiles.empty:
            unique_profiles = len(complete_profiles.drop_duplicates())
            profile_repetition_pct = round(100.0 * (1.0 - unique_profiles / len(complete_profiles)), 2)

    return {
        "n_registros": row_count,
        "n_colunas": trimmed.shape[1],
        "cols_com_vazios": empty_cols,
        "cols_com_na": na_cols,
        "linhas_repetidas": integral_duplicates,
        "linhas_repetidas_pct": round(100.0 * integral_duplicates / row_count, 2),
        "campos_perfil_apriori": candidate_cols,
        "perfis_repetidos_pct": profile_repetition_pct,
        "n_numericas": len(numeric_series),
        "n_categoricas": sum(1 for k in column_types.values() if k == "categorica"),
    }


def carregar_tabela(path: str | Path, name: str | None = None) -> TableProfile:
    """Carrega um CSV, infere tipos e calcula qualidade, posição/variabilidade e frequências."""
    resolved = resolver_csv(path)
    raw, separator, encoding = _read_csv_safe(resolved)
    trimmed = raw.apply(lambda column: column.str.strip())
    column_types = {column: _infer_column_type(trimmed[column]) for column in trimmed.columns}
    numeric_series = {
        column: _to_numeric(trimmed[column])
        for column, kind in column_types.items()
        if kind == "numerica"
    }
    inferred_steps = {
        column: infer_resolution_step(series.dropna().to_numpy(dtype=float))
        for column, series in numeric_series.items()
    }
    categorical_cols = [column for column, kind in column_types.items() if kind == "categorica"]

    return TableProfile(
        name=name or resolved.stem,
        path=resolved,
        raw=raw,
        trimmed=trimmed,
        separator=separator,
        encoding=encoding,
        column_types=column_types,
        numeric_series=numeric_series,
        inferred_steps=inferred_steps,
        position_table=_build_position_table(numeric_series),
        categorical_table=_build_categorical_table(trimmed, categorical_cols),
        quality_summary=_build_quality_summary(raw, trimmed, column_types, numeric_series),
    )
