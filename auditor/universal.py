"""Leitura universal de CSVs e extração de atributos forenses independentes de configuração.

Os atributos daqui não dependem de nomes de colunas, domínios declarados ou regras
específicas de uma base: funcionam em qualquer tabela de respostas/registros. São
calculados sobre janelas contíguas de tamanho fixo para que bases grandes e pequenas
sejam comparadas com o mesmo poder estatístico e para preservar a ordem original
das linhas (o atributo de dependência de ordem só faz sentido em blocos contíguos).
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path
import re
import warnings

import numpy as np
import pandas as pd
from scipy import stats


MISSING_TOKENS = frozenset({"", "N/A", "NA", "n/a", "na", "nan", "NaN", "null", "NULL", "None", "-"})
_MAX_CATEGORICAL_LEVELS = 30
_MAX_CORRELATION_COLUMNS = 60
_MAX_ASSOCIATION_COLUMNS = 12
_ID_SUFFIX_PATTERN = re.compile(r"^(.*?)(\d+)$")
_MULTI_SEPARATOR_PATTERN = re.compile(r"\s*[,;|]\s*")


@dataclass(frozen=True)
class FeatureSpec:
    """Descrição de um atributo forense e de como interpretá-lo."""

    label: str
    description: str
    synthetic_reading: str
    real_reading: str
    # +1: valores altos indicam síntese; -1: indicam coleta real; 0: apenas descritivo.
    direction: int = 1
    # Marcador: só a presença é evidência; ausência (valor 0) não empurra para nenhum lado.
    marker: bool = False


FEATURE_SPECS: dict[str, FeatureSpec] = {
    "ausencia_pontual": FeatureSpec(
        "Ausência pontual",
        "Fração das colunas com ausência baixa e isolada (0% < ausência ≤ 5%).",
        "Poucas colunas com 1–2% de vazios é a assinatura de injeção aleatória de NaN por gerador.",
        "Coletas reais tendem a ter ausência nula (campos obrigatórios) ou estruturada.",
        1,
        True,
    ),
    "ausencia_estruturada": FeatureSpec(
        "Ausência estruturada",
        "Fração das colunas com ausência alta (> 20%), típica de perguntas condicionais.",
        "Geradores raramente reproduzem lógica de salto (skip logic).",
        "Questionários reais têm blocos inteiros não aplicáveis a parte dos respondentes.",
        -1,
        True,
    ),
    "colunas_decimais": FeatureSpec(
        "Colunas decimais",
        "Fração das colunas numéricas com valores fracionários.",
        "Geradores produzem floats contínuos (horas, escores) com 1–2 casas decimais.",
        "Respostas humanas a formulários são majoritariamente inteiras ou categóricas.",
        1,
        True,
    ),
    "forma_gaussiana": FeatureSpec(
        "Forma gaussiana",
        "Fração das colunas numéricas ricas (≥ 8 valores) com |assimetria| < 0,5 e |curtose| < 0,75.",
        "Sorteios de np.random.normal geram simetria e curtose praticamente nulas.",
        "Variáveis reais costumam ser assimétricas, multimodais ou com caudas pesadas.",
        1,
        True,
    ),
    "empilhamento_extremos": FeatureSpec(
        "Empilhamento nos extremos",
        "Maior log-razão entre a massa no mínimo/máximo e a massa do valor vizinho.",
        "np.clip após um sorteio empilha massa artificial no limite (pico isolado).",
        "Efeitos piso/teto reais decaem de forma gradual para os valores vizinhos.",
        1,
    ),
    "arredondamento_humano": FeatureSpec(
        "Arredondamento humano",
        "Excesso de dígitos finais 0/5 em colunas de faixa ampla (0 = uniforme, 1 = só 0/5).",
        "Gerador produz dígito final uniforme (≈ 20% de 0/5).",
        "Pessoas arredondam autorrelatos (30 min, 2,5 h, 100 notificações).",
        0,
    ),
    "uniformidade_categorica": FeatureSpec(
        "Uniformidade categórica",
        "Entropia normalizada média das colunas categóricas (1 = equiprovável).",
        "Sorteios com probabilidades fixas produzem distribuições muito equilibradas.",
        "Populações reais concentram respostas em poucas categorias.",
        1,
    ),
    "categorias_raras": FeatureSpec(
        "Categorias raras",
        "Fração das colunas categóricas com algum nível de frequência < 1,5%.",
        "Geradores sorteiam de listas fechadas; níveis raros quase não aparecem.",
        "Respostas reais têm cauda longa (\"Outro\", grafias únicas, casos isolados).",
        -1,
    ),
    "variantes_grafia": FeatureSpec(
        "Variantes de grafia",
        "Fração das colunas de texto com espaços sobrando ou grafias que colidem ao normalizar.",
        "Gerador usa rótulos canônicos, sem ruído de digitação.",
        "Digitação humana gera 'Non-binary' / 'Non binary ' / 'nonbinary'.",
        -1,
        True,
    ),
    "multiselecao": FeatureSpec(
        "Respostas múltiplas",
        "Fração das colunas de texto com listas de opções (ex.: 'Facebook, Instagram').",
        "Geradores simples sorteiam um único rótulo por célula.",
        "Formulários reais exportam perguntas de múltipla escolha como listas.",
        -1,
        True,
    ),
    "correlacao_mediana": FeatureSpec(
        "Correlação mediana",
        "Mediana de |ρ de Spearman| entre pares de colunas numéricas com ≥ 5 níveis.",
        "Valores extremos (≈ 0 ou muito altos) indicam colunas independentes ou derivadas por fórmula.",
        "Itens de questionário reais se correlacionam de forma fraca a moderada.",
        0,
    ),
    "pares_independentes": FeatureSpec(
        "Pares independentes",
        "Fração dos pares numéricos (≥ 5 níveis) com |ρ| < 0,05.",
        "Colunas sorteadas de forma independente ficam com correlação ≈ 0.",
        "Em dados reais quase tudo se correlaciona um pouco (\"crud factor\").",
        1,
    ),
    "colinearidade_max": FeatureSpec(
        "Colinearidade máxima",
        "Maior |ρ de Spearman| entre pares numéricos (≥ 5 níveis).",
        "|ρ| ≈ 1 entre medidas distintas denuncia fórmula determinística.",
        "Também ocorre em escores compostos reais (soma de itens), por isso é ambíguo.",
        1,
    ),
    "dependencia_ordem": FeatureSpec(
        "Dependência da ordem",
        "Fração das colunas numéricas com autocorrelação de lag 1 significativa (|r₁|·√n > 2,58).",
        "Linhas geradas são i.i.d.: a ordem do arquivo não carrega informação.",
        "Coletas reais vêm em ondas (turmas, dias, divulgação), o que deixa rastro na ordem.",
        -1,
    ),
    "uniformidade_discreta": FeatureSpec(
        "Uniformidade discreta",
        "Fração das colunas numéricas com 3–15 níveis cuja distribuição é plana (entropia > 0,97).",
        "np.random.randint gera frequências iguais em todos os níveis.",
        "Escalas Likert reais raramente são planas.",
        1,
    ),
    "id_sequencial": FeatureSpec(
        "Identificador sequencial",
        "1 se alguma coluna é um identificador que incrementa exatamente de 1 em 1 na ordem do arquivo.",
        "Geradores numeram linhas com range(N) (P300000, P300001, ...).",
        "Exportações reais usam carimbo de tempo, IDs embaralhados ou nenhum ID.",
        1,
        True,
    ),
    "associacao_categorica": FeatureSpec(
        "Associação categórica",
        "Fração dos pares de colunas categóricas associados (qui-quadrado, p < 0,01).",
        "Geradores sorteiam categorias de forma independente entre si.",
        "Demografia real é entrelaçada (idade × ocupação, curso × gênero).",
        -1,
    ),
}

FEATURE_NAMES: tuple[str, ...] = tuple(FEATURE_SPECS)


@dataclass
class TableProfile:
    """Tabela carregada como texto e o tipo inferido de cada coluna."""

    name: str
    path: Path
    raw: pd.DataFrame
    trimmed: pd.DataFrame
    column_types: dict[str, str]
    separator: str
    encoding: str
    numeric_cache: dict[str, pd.Series] = field(default_factory=dict)

    @property
    def row_count(self) -> int:
        return len(self.trimmed)

    def columns_of(self, *kinds: str) -> list[str]:
        return [column for column, kind in self.column_types.items() if kind in kinds]


def _sniff_separator(sample: str) -> str:
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def read_any_csv(path: str | Path) -> tuple[pd.DataFrame, str, str]:
    """Lê um CSV qualquer como texto puro, detectando encoding e separador."""
    resolved = Path(path).expanduser()
    if not resolved.is_file():
        raise FileNotFoundError(f"Arquivo CSV não encontrado: '{path}'.")
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            sample = resolved.read_text(encoding=encoding)[:65536]
            break
        except UnicodeDecodeError:
            continue
    separator = _sniff_separator(sample)
    frame = pd.read_csv(resolved, dtype="string", keep_default_na=False, sep=separator, encoding=encoding)
    frame.columns = frame.columns.str.strip()
    if frame.empty:
        raise ValueError(f"Arquivo CSV sem registros: '{resolved.name}'.")
    if frame.columns.has_duplicates:
        raise ValueError(f"Cabeçalhos duplicados encontrados em '{resolved.name}'.")
    return frame, separator, encoding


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
        fractional_share = float((~np.isclose(values, np.round(values))).mean())
        if unique_ratio >= 0.98 and fractional_share == 0:
            return "identificador"
        return "decimal" if fractional_share > 0.05 else "inteira"
    if unique_ratio >= 0.9:
        return "identificador"
    return "categorica" if present.nunique() <= _MAX_CATEGORICAL_LEVELS else "texto"


def load_table(path: str | Path, name: str | None = None) -> TableProfile:
    """Carrega um CSV e infere os tipos de coluna sem nenhuma configuração prévia."""
    raw, separator, encoding = read_any_csv(path)
    trimmed = raw.apply(lambda column: column.str.strip())
    column_types = {column: _infer_column_type(trimmed[column]) for column in trimmed.columns}
    profile = TableProfile(
        name=name or Path(path).stem,
        path=Path(path),
        raw=raw,
        trimmed=trimmed,
        column_types=column_types,
        separator=separator,
        encoding=encoding,
    )
    profile.numeric_cache = {column: _to_numeric(trimmed[column]) for column in profile.columns_of("inteira", "decimal")}
    return profile


def _safe_mean(values: list[float]) -> float:
    return float(np.mean(values)) if values else float("nan")


def normalized_entropy(counts: np.ndarray) -> float:
    if len(counts) < 2:
        return 0.0
    probabilities = counts / counts.sum()
    probabilities = probabilities[probabilities > 0]
    return float(-(probabilities * np.log(probabilities)).sum() / np.log(len(counts)))


def is_sequential_identifier(values: pd.Series) -> bool:
    present = values[~values.isin(MISSING_TOKENS)]
    if len(present) < 10:
        return False
    matches = present.str.extract(_ID_SUFFIX_PATTERN)
    if matches[1].isna().mean() > 0.05 or matches[0].nunique() > 1:
        return False
    numbers = pd.to_numeric(matches[1], errors="coerce").dropna().to_numpy()
    return bool(len(numbers) > 1 and (np.diff(numbers) == 1).mean() >= 0.95)


def _boundary_spike(values: pd.Series) -> float:
    counts = values.round(6).value_counts().sort_index()
    if len(counts) < 3:
        return float("nan")
    low = np.log((counts.iloc[0] + 1) / (counts.iloc[1] + 1))
    high = np.log((counts.iloc[-1] + 1) / (counts.iloc[-2] + 1))
    return float(max(low, high))


def _heaping_index(values: pd.Series, is_decimal: bool) -> float:
    if is_decimal:
        digits = np.round(values * 10).astype(int) % 10
    else:
        if values.max() - values.min() < 20:
            return float("nan")
        digits = np.round(values).astype(int) % 10
    return float((np.isin(digits, (0, 5)).mean() - 0.2) / 0.8)


def _spelling_variants(raw_values: pd.Series) -> bool:
    present = raw_values[~raw_values.str.strip().isin(MISSING_TOKENS)]
    if present.empty:
        return False
    if (present != present.str.strip()).any():
        return True
    distinct = pd.Series(present.unique())
    distinct = distinct[distinct.str.contains(r"[A-Za-z]", regex=True)]
    keys = distinct.str.lower().str.replace(r"[^0-9a-z]", "", regex=True)
    return bool(keys.duplicated().any())


def _has_multiselect(values: pd.Series) -> bool:
    present = values[~values.isin(MISSING_TOKENS)]
    if present.empty:
        return False
    standalone = set(present[~present.str.contains(_MULTI_SEPARATOR_PATTERN)])
    multi = present[present.str.contains(_MULTI_SEPARATOR_PATTERN)]
    if len(multi) < 0.05 * len(present):
        return False
    first_tokens = multi.str.split(_MULTI_SEPARATOR_PATTERN).str[0]
    return bool(first_tokens.isin(standalone).mean() >= 0.5)


def _categorical_association_share(window: pd.DataFrame, columns: list[str]) -> float:
    columns = columns[:_MAX_ASSOCIATION_COLUMNS]
    flags: list[bool] = []
    for left_index, left in enumerate(columns):
        for right in columns[left_index + 1:]:
            mask = ~window[left].isin(MISSING_TOKENS) & ~window[right].isin(MISSING_TOKENS)
            table = pd.crosstab(window.loc[mask, left], window.loc[mask, right])
            if table.shape[0] < 2 or table.shape[1] < 2:
                continue
            p_value = stats.chi2_contingency(table.to_numpy())[1]
            flags.append(p_value < 0.01)
    return _safe_mean(flags)


def extract_window_features(profile: TableProfile, start: int, size: int) -> dict[str, float]:
    """Calcula os atributos forenses de uma janela contígua de linhas."""
    stop = min(start + size, profile.row_count)
    window = profile.trimmed.iloc[start:stop]
    raw_window = profile.raw.iloc[start:stop]
    row_count = len(window)
    numeric = {column: series.iloc[start:stop] for column, series in profile.numeric_cache.items()}
    numeric = {column: series for column, series in numeric.items() if series.nunique() >= 2}
    rich = [column for column, series in numeric.items() if series.nunique() >= 8]
    categorical = profile.columns_of("categorica")
    textual = profile.columns_of("categorica", "texto")
    analyzable = [column for column, kind in profile.column_types.items() if kind != "identificador"]

    features: dict[str, float] = {}
    missing_rates = np.array([window[column].isin(MISSING_TOKENS).mean() for column in analyzable])
    features["ausencia_pontual"] = float(((missing_rates > 0) & (missing_rates <= 0.05)).mean())
    features["ausencia_estruturada"] = float((missing_rates > 0.20).mean())
    numeric_columns = profile.columns_of("inteira", "decimal")
    features["colunas_decimais"] = (
        len(profile.columns_of("decimal")) / len(numeric_columns) if numeric_columns else 0.0
    )

    gaussian_flags: list[bool] = []
    spikes: list[float] = []
    heaping: list[float] = []
    for column in rich:
        values = numeric[column].dropna()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            gaussian_flags.append(abs(stats.skew(values)) < 0.5 and abs(stats.kurtosis(values)) < 0.75)
        spikes.append(_boundary_spike(values))
        heap = _heaping_index(values, profile.column_types[column] == "decimal")
        if not np.isnan(heap):
            heaping.append(heap)
    features["forma_gaussiana"] = _safe_mean(gaussian_flags)
    features["empilhamento_extremos"] = float(np.nanmax(spikes)) if spikes else float("nan")
    features["arredondamento_humano"] = _safe_mean(heaping)

    entropies: list[float] = []
    rare_flags: list[bool] = []
    for column in categorical:
        counts = window[column][~window[column].isin(MISSING_TOKENS)].value_counts().to_numpy()
        if len(counts) < 2:
            continue
        entropies.append(normalized_entropy(counts))
        rare_flags.append(bool((counts / counts.sum() < 0.015).any()))
    features["uniformidade_categorica"] = _safe_mean(entropies)
    features["categorias_raras"] = _safe_mean(rare_flags)
    features["variantes_grafia"] = _safe_mean([_spelling_variants(raw_window[column]) for column in textual])
    features["multiselecao"] = _safe_mean([_has_multiselect(window[column]) for column in textual])

    correlation_columns = [column for column, series in numeric.items() if series.nunique() >= 5]
    correlation_columns = correlation_columns[:_MAX_CORRELATION_COLUMNS]
    if len(correlation_columns) >= 2:
        matrix = pd.DataFrame({column: numeric[column] for column in correlation_columns}).corr(method="spearman")
        upper = np.abs(matrix.to_numpy()[np.triu_indices(len(correlation_columns), 1)])
        upper = upper[~np.isnan(upper)]
    else:
        upper = np.array([])
    features["correlacao_mediana"] = float(np.median(upper)) if upper.size else float("nan")
    features["pares_independentes"] = float((upper < 0.05).mean()) if upper.size else float("nan")
    features["colinearidade_max"] = float(upper.max()) if upper.size else float("nan")

    order_flags: list[bool] = []
    for column, series in numeric.items():
        if series.nunique() < 3:
            continue
        values = series.fillna(series.median()).to_numpy()
        lag_corr = np.corrcoef(values[:-1], values[1:])[0, 1]
        if not np.isnan(lag_corr):
            order_flags.append(abs(lag_corr) * np.sqrt(row_count) > 2.58)
    features["dependencia_ordem"] = _safe_mean(order_flags)

    flat_flags: list[bool] = []
    for series in numeric.values():
        counts = series.dropna().value_counts().to_numpy()
        if 3 <= len(counts) <= 15:
            flat_flags.append(normalized_entropy(counts) > 0.97)
    features["uniformidade_discreta"] = _safe_mean(flat_flags)

    identifiers = profile.columns_of("identificador")
    features["id_sequencial"] = float(any(is_sequential_identifier(window[column]) for column in identifiers))
    features["associacao_categorica"] = _categorical_association_share(window, categorical)
    return features


def window_starts(row_count: int, size: int, count: int, rng: np.random.Generator) -> list[int]:
    """Sorteia inícios de janelas contíguas; a base inteira vira uma janela se for pequena."""
    if row_count <= size:
        return [0]
    return sorted(int(start) for start in rng.integers(0, row_count - size + 1, size=count))


def extract_feature_matrix(
    profile: TableProfile,
    window_size: int,
    window_count: int,
    seed: int,
) -> pd.DataFrame:
    """Extrai a matriz de atributos (uma linha por janela) de uma tabela."""
    rng = np.random.default_rng(seed)
    starts = window_starts(profile.row_count, window_size, window_count, rng)
    rows = [extract_window_features(profile, start, window_size) for start in starts]
    return pd.DataFrame(rows, columns=list(FEATURE_NAMES))
