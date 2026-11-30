"""Testes forenses sobre a base inteira, usados para detalhar e justificar o veredito.

Ao contrário dos atributos por janela (que alimentam o modelo), estes testes usam
todas as linhas e apontam colunas e valores concretos. Cada evidência informa para
qual lado ela pesa (``sintetica``, ``real`` ou ``neutra``) e uma explicação alternativa.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
import warnings

import numpy as np
import pandas as pd
from scipy import stats

from auditor.universal import MISSING_TOKENS, TableProfile, is_sequential_identifier, normalized_entropy


_MAX_PAIR_COLUMNS = 15
_ALPHA = 0.01


@dataclass(frozen=True)
class Evidence:
    test: str
    result: str
    leans: str
    alternative: str
    details: pd.DataFrame | None = None


def _format_count(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def _missing_mask(profile: TableProfile, column: str) -> pd.Series:
    return profile.trimmed[column].isin(MISSING_TOKENS)


def _analyzable_numeric(profile: TableProfile, min_levels: int) -> list[str]:
    return [column for column, series in profile.numeric_cache.items() if series.nunique() >= min_levels]


def _missingness_evidence(profile: TableProfile) -> list[Evidence]:
    row_count = profile.row_count
    analyzable = [column for column, kind in profile.column_types.items() if kind not in ("identificador", "vazia")]
    rows: list[dict[str, object]] = []
    for column in analyzable:
        mask = _missing_mask(profile, column)
        count = int(mask.sum())
        if count == 0 or count == row_count:
            continue
        others_p: list[float] = []
        for other in analyzable:
            if other == column:
                continue
            if other in profile.numeric_cache:
                values = profile.numeric_cache[other]
                present, absent = values[~mask].dropna(), values[mask].dropna()
                if len(absent) >= 5 and present.nunique() > 1:
                    others_p.append(stats.mannwhitneyu(present, absent).pvalue)
            elif profile.column_types[other] == "categorica":
                table = pd.crosstab(mask, profile.trimmed[other])
                if table.shape[1] >= 2:
                    others_p.append(stats.chi2_contingency(table.to_numpy())[1])
        threshold = _ALPHA / max(1, len(others_p))
        rows.append(
            {
                "coluna": column,
                "ausentes": count,
                "% ausência": round(100 * count / row_count, 3),
                "taxa redonda (múltiplo de 0,5%)": (count * 200) % row_count == 0,
                "colunas associadas à ausência": int(sum(p < threshold for p in others_p)),
                "colunas testadas": len(others_p),
            }
        )
    if not rows:
        return [
            Evidence(
                "Padrão de ausências",
                "Nenhuma célula ausente em nenhuma coluna.",
                "neutra",
                "Base completa ocorre tanto em formulários com campos obrigatórios quanto em geradores sem injeção de NaN.",
            )
        ]
    table = pd.DataFrame(rows)
    evidences: list[Evidence] = []
    round_count = int(table["taxa redonda (múltiplo de 0,5%)"].sum())
    if round_count and row_count >= 1000:
        chance = (200 / row_count) ** round_count
        evidences.append(
            Evidence(
                "Taxas de ausência 'redondas'",
                f"{round_count} de {len(table)} coluna(s) com ausência têm taxa exatamente múltipla de 0,5% "
                f"(chance ao acaso ≈ {chance:.2e} para N = {_format_count(row_count)}).",
                "sintetica",
                "Um pipeline real pode descartar respostas até atingir uma cota exata, mas isso é incomum.",
                table,
            )
        )
    mcar = table[(table["colunas testadas"] > 0) & (table["colunas associadas à ausência"] == 0)]
    low_rate = table[table["% ausência"] <= 5]
    if len(low_rate) and len(mcar) == len(table):
        evidences.append(
            Evidence(
                "Ausência completamente aleatória (MCAR)",
                f"Em todas as {len(table)} coluna(s) com vazios, a ausência não se associa a nenhuma outra coluna "
                "(Mann-Whitney / qui-quadrado com correção de Bonferroni).",
                "sintetica",
                "Ausência MCAR genuína existe (falha técnica aleatória), mas em questionários a omissão costuma "
                "depender do perfil (idade, sintomas, tema sensível).",
                table,
            )
        )
    elif len(table) > len(mcar):
        evidences.append(
            Evidence(
                "Ausência dependente do perfil",
                f"{len(table) - len(mcar)} coluna(s) têm ausência associada a outras variáveis.",
                "real",
                "Também pode surgir de regra condicional explícita num gerador.",
                table,
            )
        )
    else:
        evidences.append(Evidence("Padrão de ausências", "Ausências sem padrão conclusivo.", "neutra", "—", table))
    return evidences


def _boundary_evidence(profile: TableProfile) -> Evidence | None:
    rows: list[dict[str, object]] = []
    for column in _analyzable_numeric(profile, 8):
        counts = profile.numeric_cache[column].dropna().round(6).value_counts().sort_index()
        total = counts.sum()
        for side, extreme, neighbor in (("piso", 0, 1), ("teto", -1, -2)):
            ratio = (counts.iloc[extreme] + 1) / (counts.iloc[neighbor] + 1)
            if ratio >= 2.0 and counts.iloc[extreme] / total >= 0.01:
                rows.append(
                    {
                        "coluna": column,
                        "limite": f"{side} = {counts.index[extreme]:g}",
                        "% no limite": round(100 * counts.iloc[extreme] / total, 2),
                        "% no vizinho": round(100 * counts.iloc[neighbor] / total, 2),
                        "razão": round(float(ratio), 1),
                    }
                )
    if not rows:
        return None
    table = pd.DataFrame(rows).sort_values("razão", ascending=False)
    top = table.iloc[0]
    return Evidence(
        "Empilhamento artificial nos limites (clipping)",
        f"{len(table)} limite(s) com pico isolado; o maior é '{top['coluna']}' ({top['limite']}): "
        f"{top['% no limite']}% no limite contra {top['% no vizinho']}% no valor vizinho.",
        "sintetica",
        "Efeito piso/teto real (ex.: nenhum sintoma, nota máxima) também concentra massa, mas costuma decair "
        "gradualmente nos valores vizinhos.",
        table,
    )


def _shape_evidence(profile: TableProfile) -> Evidence | None:
    rows: list[dict[str, object]] = []
    for column in _analyzable_numeric(profile, 8):
        values = profile.numeric_cache[column].dropna()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            skewness, kurtosis = float(stats.skew(values)), float(stats.kurtosis(values))
        rows.append(
            {
                "coluna": column,
                "assimetria": round(skewness, 3),
                "curtose (excesso)": round(kurtosis, 3),
                "gaussiana": abs(skewness) < 0.5 and abs(kurtosis) < 0.75,
            }
        )
    if not rows:
        return None
    table = pd.DataFrame(rows)
    gaussian = table[table["gaussiana"]]
    share = len(gaussian) / len(table)
    leans = "sintetica" if share >= 0.4 else "neutra"
    names = ", ".join(gaussian["coluna"].head(8))
    return Evidence(
        "Formato das distribuições numéricas",
        f"{len(gaussian)} de {len(table)} coluna(s) numéricas ricas têm assimetria e curtose ≈ 0 "
        f"(formato de sorteio normal){': ' + names if names else ''}.",
        leans,
        "Somas de muitos itens tendem à normal pelo Teorema Central do Limite; medidas brutas de "
        "autorrelato raramente são simétricas.",
        table,
    )


def _association_evidence(profile: TableProfile) -> list[Evidence]:
    categorical = [
        column
        for column in profile.columns_of("categorica")
        if profile.trimmed[column][~profile.trimmed[column].isin(MISSING_TOKENS)].nunique() >= 2
    ][:_MAX_PAIR_COLUMNS]
    numeric = _analyzable_numeric(profile, 5)[:_MAX_PAIR_COLUMNS]
    evidences: list[Evidence] = []

    cat_rows: list[dict[str, object]] = []
    for left, right in combinations(categorical, 2):
        mask = ~_missing_mask(profile, left) & ~_missing_mask(profile, right)
        table = pd.crosstab(profile.trimmed.loc[mask, left], profile.trimmed.loc[mask, right])
        chi2, p_value, _, _ = stats.chi2_contingency(table.to_numpy())
        cramer = np.sqrt(chi2 / (table.to_numpy().sum() * (min(table.shape) - 1)))
        cat_rows.append({"par": f"{left} × {right}", "V de Cramér": round(float(cramer), 3), "p": float(p_value)})

    mixed_rows: list[dict[str, object]] = []
    for numeric_column in numeric:
        for categorical_column in categorical:
            values = profile.numeric_cache[numeric_column]
            labels = profile.trimmed[categorical_column]
            groups = [
                values[(labels == level) & values.notna()]
                for level in labels[~labels.isin(MISSING_TOKENS)].unique()
            ]
            groups = [group for group in groups if len(group) >= 5]
            if len(groups) < 2:
                continue
            statistic, p_value = stats.kruskal(*groups)
            epsilon = statistic / (sum(len(group) for group in groups) - 1)
            mixed_rows.append(
                {"par": f"{numeric_column} × {categorical_column}", "ε² (Kruskal)": round(float(epsilon), 4), "p": float(p_value)}
            )

    for title, rows, effect in (
        ("Independência entre colunas categóricas", cat_rows, "V de Cramér"),
        ("Independência entre colunas numéricas e categóricas", mixed_rows, "ε² (Kruskal)"),
    ):
        if len(rows) < 3:
            continue
        table = pd.DataFrame(rows).sort_values("p", ascending=False)
        significant = float((table["p"] < _ALPHA).mean())
        ks_p = float(stats.kstest(table["p"], "uniform").pvalue)
        leans = "sintetica" if significant < 0.25 else "real" if significant >= 0.5 else "neutra"
        evidences.append(
            Evidence(
                title,
                f"{100 * significant:.1f}% de {len(table)} pares são associados (p < 0,01) com N = "
                f"{_format_count(profile.row_count)}; KS dos p-valores contra U(0,1): p = {ks_p:.3f} "
                "(p alto = p-valores uniformes, como sob independência total).",
                leans,
                "Variáveis realmente não relacionadas existem, mas demografia e comportamento reais quase sempre se "
                "entrelaçam (ex.: idade × ocupação). Independência generalizada é típica de sorteio coluna a coluna.",
                table.assign(p=table["p"].map(lambda value: f"{value:.3g}")).head(15),
            )
        )
    return evidences


def _derived_column_evidence(profile: TableProfile) -> Evidence | None:
    numeric = _analyzable_numeric(profile, 3)[:_MAX_PAIR_COLUMNS]
    rows: list[dict[str, object]] = []
    for target in profile.columns_of("categorica"):
        labels = profile.trimmed[target]
        valid = ~labels.isin(MISSING_TOKENS)
        if labels[valid].nunique() < 2:
            continue
        baseline = labels[valid].value_counts(normalize=True).iloc[0]
        best: tuple[float, str] | None = None
        candidates = [(column,) for column in numeric] + list(combinations(numeric, 2))
        for predictors in candidates:
            frame = pd.DataFrame({name: profile.numeric_cache[name] for name in predictors})
            frame["alvo"] = labels
            frame = frame[valid & frame[list(predictors)].notna().all(axis=1)]
            if len(frame) < 50:
                continue
            counts = frame.groupby(list(predictors) + ["alvo"]).size()
            levels = list(range(len(predictors)))
            totals = counts.groupby(level=levels).sum()
            kept = totals >= 5
            if totals[kept].sum() < 0.8 * len(frame):
                continue
            purity = counts.groupby(level=levels).max()[kept].sum() / totals[kept].sum()
            if purity >= 0.995 and (best is None or purity > best[0]):
                best = (float(purity), " + ".join(predictors))
            if best is not None and len(predictors) == 1:
                break
        if best is not None and baseline < 0.95:
            rows.append(
                {
                    "coluna derivada": target,
                    "determinada por": best[1],
                    "pureza": round(best[0], 4),
                    "acerto do palpite majoritário": round(float(baseline), 3),
                }
            )
    if not rows:
        return None
    table = pd.DataFrame(rows)
    return Evidence(
        "Colunas categóricas derivadas deterministicamente",
        "; ".join(f"'{row['coluna derivada']}' é função exata de {row['determinada por']}" for row in rows) + ".",
        "neutra",
        "Escalas clínicas reais também derivam faixas de escores (ex.: PHQ-9 → gravidade); o achado mostra que "
        "a coluna não traz informação nova, não prova síntese por si só.",
        table,
    )


def _categorical_balance_evidence(profile: TableProfile) -> Evidence | None:
    rows: list[dict[str, object]] = []
    for column in profile.columns_of("categorica"):
        counts = profile.trimmed[column][~_missing_mask(profile, column)].value_counts()
        if len(counts) < 2:
            continue
        rows.append(
            {
                "coluna": column,
                "níveis": len(counts),
                "entropia normalizada": round(normalized_entropy(counts.to_numpy()), 3),
                "menor nível (%)": round(100 * counts.iloc[-1] / counts.sum(), 2),
                "níveis < 1%": int((counts / counts.sum() < 0.01).sum()),
            }
        )
    if not rows:
        return None
    table = pd.DataFrame(rows)
    rare = int((table["níveis < 1%"] > 0).sum())
    mean_entropy = float(table["entropia normalizada"].mean())
    leans = "sintetica" if rare == 0 and mean_entropy >= 0.8 else "real" if rare >= len(table) / 3 else "neutra"
    return Evidence(
        "Equilíbrio e cauda das categorias",
        f"Entropia normalizada média = {mean_entropy:.3f}; {rare} de {len(table)} coluna(s) têm algum nível "
        "com menos de 1% das respostas.",
        leans,
        "Listas fechadas em formulários reais também evitam cauda longa; a evidência pesa mais quando somada "
        "à alta uniformidade.",
        table,
    )


def _identifier_evidence(profile: TableProfile) -> Evidence | None:
    sequential = [column for column in profile.columns_of("identificador") if is_sequential_identifier(profile.trimmed[column])]
    if not sequential:
        return None
    examples = ", ".join(f"{column} ({profile.trimmed[column].iloc[0]} → {profile.trimmed[column].iloc[-1]})" for column in sequential)
    return Evidence(
        "Identificador sequencial perfeito",
        f"Coluna(s) incrementando de 1 em 1 em toda a base: {examples}.",
        "sintetica",
        "Sistemas reais também numeram registros, mas costumam ter lacunas (exclusões, testes) e não começam em "
        "números redondos.",
    )


def _correlation_evidence(profile: TableProfile) -> Evidence | None:
    numeric = _analyzable_numeric(profile, 5)[:60]
    if len(numeric) < 3:
        return None
    matrix = pd.DataFrame({column: profile.numeric_cache[column] for column in numeric}).corr(method="spearman")
    pairs = [
        {"par": f"{left} × {right}", "ρ": round(float(matrix.loc[left, right]), 4)}
        for left, right in combinations(numeric, 2)
        if not np.isnan(matrix.loc[left, right])
    ]
    table = pd.DataFrame(pairs)
    table["|ρ|"] = table["ρ"].abs()
    noise_floor = 2.58 / np.sqrt(profile.row_count)
    independent = float((table["|ρ|"] < noise_floor).mean())
    near_deterministic = table[table["|ρ|"] >= 0.98]
    leans = "sintetica" if len(near_deterministic) or (independent >= 0.3 and len(table) >= 10) else "neutra"
    return Evidence(
        "Estrutura de correlações numéricas",
        f"{len(table)} pares; {100 * independent:.1f}% com |ρ| abaixo do ruído amostral "
        f"({noise_floor:.3f}); {len(near_deterministic)} par(es) quase determinísticos (|ρ| ≥ 0,98); "
        f"mediana |ρ| = {table['|ρ|'].median():.3f}.",
        leans,
        "Bases reais com muitas colunas não relacionadas também têm pares nulos; |ρ| ≈ 1 em escores compostos "
        "(item × soma) é esperado.",
        table.sort_values("|ρ|", ascending=False).drop(columns="|ρ|").head(12),
    )


def collect_dataset_evidence(profile: TableProfile) -> list[Evidence]:
    """Roda todos os testes de nível de base e devolve as evidências encontradas."""
    evidences = _missingness_evidence(profile)
    for builder in (
        _identifier_evidence,
        _boundary_evidence,
        _shape_evidence,
        _categorical_balance_evidence,
        _correlation_evidence,
        _derived_column_evidence,
    ):
        evidence = builder(profile)
        if evidence is not None:
            evidences.append(evidence)
    evidences.extend(_association_evidence(profile))
    return evidences
