"""Aprendizado supervisionado do padrão real × sintético a partir de bases rotuladas.

Cada base rotulada é fatiada em janelas contíguas de tamanho fixo; cada janela vira
um vetor de atributos universais (``auditor.universal``). Dois modelos complementares
são ajustados sobre essas janelas:

* regressão logística regularizada com sinais restritos: o peso de cada atributo é
  aprendido dos dados, mas só pode apontar na direção prevista pela teoria forense
  (``FeatureSpec.direction``); atributos que contradizem a teoria ficam com peso 0;
* classificador de centroide mais próximo no espaço padronizado (checagem não paramétrica).

Atributos marcados como ``marker`` (presença/ausência de um artefato) são centrados em
zero: a ausência de um artefato não conta como evidência para o lado oposto.

As bases pesam igualmente no ajuste, independentemente do número de linhas. A
validação é *leave-one-dataset-out*: o modelo é reajustado sem uma base inteira e
precisa acertar o rótulo dessa base, o que mede a generalização para bases inéditas.
O modelo é salvo em JSON legível (sem pickle).
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from auditor.loader import resolve_csv_path
from auditor.universal import FEATURE_NAMES, FEATURE_SPECS, TableProfile, extract_feature_matrix, load_table


LABEL_REAL = "real"
LABEL_SYNTHETIC = "sintetica"
_VALID_LABELS = (LABEL_REAL, LABEL_SYNTHETIC)
MODEL_FORMAT_VERSION = 1


@dataclass(frozen=True)
class LabeledDataset:
    name: str
    csv: str
    label: str


@dataclass(frozen=True)
class TrainingManifest:
    datasets: tuple[LabeledDataset, ...]
    window_size: int = 300
    windows_per_dataset: int = 60
    regularization: float = 0.03
    seed: int = 42


def load_manifest(path: str | Path) -> TrainingManifest:
    """Lê e valida o manifesto JSON com as bases rotuladas de treino."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    datasets = tuple(
        LabeledDataset(name=item["name"], csv=item["csv"], label=item["label"])
        for item in payload.get("datasets", [])
    )
    for dataset in datasets:
        if dataset.label not in _VALID_LABELS:
            raise ValueError(f"Rótulo inválido '{dataset.label}' em '{dataset.name}'. Use {_VALID_LABELS}.")
    labels = {dataset.label for dataset in datasets}
    if labels != set(_VALID_LABELS):
        raise ValueError("O manifesto precisa de pelo menos uma base 'real' e uma 'sintetica'.")
    return TrainingManifest(
        datasets=datasets,
        window_size=int(payload.get("window_size", 300)),
        windows_per_dataset=int(payload.get("windows_per_dataset", 60)),
        regularization=float(payload.get("regularization", 0.03)),
        seed=int(payload.get("seed", 42)),
    )


def build_training_frame(
    manifest: TrainingManifest,
    search_dirs: tuple[Path, ...] = (),
    profiles: dict[str, TableProfile] | None = None,
) -> pd.DataFrame:
    """Extrai as janelas de todas as bases rotuladas em um único DataFrame."""
    frames: list[pd.DataFrame] = []
    for offset, dataset in enumerate(manifest.datasets):
        profile = (profiles or {}).get(dataset.name) or load_table(
            resolve_csv_path(dataset.csv, base_dirs=search_dirs), name=dataset.name
        )
        matrix = extract_feature_matrix(
            profile, manifest.window_size, manifest.windows_per_dataset, manifest.seed + offset
        )
        matrix.insert(0, "rotulo", dataset.label)
        matrix.insert(0, "base", dataset.name)
        frames.append(matrix)
    return pd.concat(frames, ignore_index=True)


@dataclass
class FittedModel:
    """Parâmetros do pré-processamento e dos dois classificadores."""

    medians: np.ndarray
    means: np.ndarray
    scales: np.ndarray
    coefficients: np.ndarray
    intercept: float
    centroid_real: np.ndarray
    centroid_synthetic: np.ndarray

    def standardize(self, features: pd.DataFrame) -> np.ndarray:
        values = features[list(FEATURE_NAMES)].to_numpy(dtype=float)
        values = np.where(np.isnan(values), self.medians, values)
        return (values - self.means) / self.scales

    def synthetic_probability(self, features: pd.DataFrame) -> np.ndarray:
        logits = self.standardize(features) @ self.coefficients + self.intercept
        return 1.0 / (1.0 + np.exp(-logits))

    def centroid_vote(self, features: pd.DataFrame) -> np.ndarray:
        """1 quando a janela está mais perto do centroide sintético do que do real."""
        standardized = self.standardize(features)
        to_real = np.linalg.norm(standardized - self.centroid_real, axis=1)
        to_synthetic = np.linalg.norm(standardized - self.centroid_synthetic, axis=1)
        return (to_synthetic < to_real).astype(float)


def _fit_sign_constrained_logistic(
    standardized: np.ndarray,
    target: np.ndarray,
    weights: np.ndarray,
    regularization: float,
) -> tuple[np.ndarray, float]:
    """Minimiza a log-verossimilhança ponderada + L2 com cada peso preso ao sinal teórico."""
    directions = np.array([FEATURE_SPECS[name].direction for name in FEATURE_NAMES])
    signed_target = 2 * target - 1
    penalty = 1.0 / (2.0 * regularization * len(target))

    def objective(params: np.ndarray) -> tuple[float, np.ndarray]:
        coefficients, intercept = params[:-1], params[-1]
        margins = signed_target * (standardized @ coefficients + intercept)
        loss = np.logaddexp(0.0, -margins)
        sigma = np.exp(-np.logaddexp(0.0, margins))
        gradient_factor = -weights * signed_target * sigma / len(target)
        value = float((weights * loss).mean() + penalty * coefficients @ coefficients)
        gradient = np.append(standardized.T @ gradient_factor + 2 * penalty * coefficients, gradient_factor.sum())
        return value, gradient

    bounds = [(0.0, None) if d > 0 else (None, 0.0) if d < 0 else (0.0, 0.0) for d in directions]
    result = minimize(objective, np.zeros(len(directions) + 1), jac=True, method="L-BFGS-B", bounds=bounds + [(None, None)])
    return result.x[:-1], float(result.x[-1])


def fit_model(training: pd.DataFrame, regularization: float) -> FittedModel:
    """Ajusta imputação, padronização, regressão logística e centroides."""
    features = training[list(FEATURE_NAMES)].astype(float)
    medians = features.median().fillna(0.0).to_numpy()
    filled = np.where(np.isnan(features.to_numpy()), medians, features.to_numpy())
    markers = np.array([FEATURE_SPECS[name].marker for name in FEATURE_NAMES])
    means = np.where(markers, 0.0, filled.mean(axis=0))
    scales = filled.std(axis=0)
    scales[scales < 1e-9] = 1.0
    standardized = (filled - means) / scales
    target = (training["rotulo"] == LABEL_SYNTHETIC).to_numpy(dtype=int)
    windows_per_base = training.groupby("base")["base"].transform("count").to_numpy()
    bases_per_class = training.groupby("rotulo")["base"].transform("nunique").to_numpy()
    weights = 1.0 / (windows_per_base * bases_per_class)
    weights = weights * len(weights) / weights.sum()
    coefficients, intercept = _fit_sign_constrained_logistic(standardized, target, weights, regularization)
    base_means = pd.DataFrame(standardized).groupby(training["base"].to_numpy()).mean()
    base_labels = training.groupby("base")["rotulo"].first()
    return FittedModel(
        medians=medians,
        means=means,
        scales=scales,
        coefficients=coefficients,
        intercept=intercept,
        centroid_real=base_means[base_labels == LABEL_REAL].mean().to_numpy(),
        centroid_synthetic=base_means[base_labels == LABEL_SYNTHETIC].mean().to_numpy(),
    )


def leave_one_dataset_out(training: pd.DataFrame, regularization: float) -> pd.DataFrame:
    """Reajusta o modelo sem cada base e mede se ela é classificada corretamente."""
    rows: list[dict[str, Any]] = []
    for base_name, held_out in training.groupby("base", sort=False):
        remaining = training[training["base"] != base_name]
        if remaining["rotulo"].nunique() < 2:
            rows.append({"base": base_name, "rotulo": held_out["rotulo"].iloc[0], "avaliavel": False})
            continue
        model = fit_model(remaining, regularization)
        probabilities = model.synthetic_probability(held_out)
        expected = held_out["rotulo"].iloc[0]
        predicted = LABEL_SYNTHETIC if probabilities.mean() >= 0.5 else LABEL_REAL
        rows.append(
            {
                "base": base_name,
                "rotulo": expected,
                "avaliavel": True,
                "prob_sintetica_media": float(probabilities.mean()),
                "acuracia_janelas": float(((probabilities >= 0.5) == (expected == LABEL_SYNTHETIC)).mean()),
                "voto_centroide": float(model.centroid_vote(held_out).mean()),
                "previsto": predicted,
                "acerto": predicted == expected,
            }
        )
    return pd.DataFrame(rows)


def train_verifier(
    manifest: TrainingManifest,
    search_dirs: tuple[Path, ...] = (),
    profiles: dict[str, TableProfile] | None = None,
) -> dict[str, Any]:
    """Treina o verificador e devolve o modelo serializável com seu dossiê de validação."""
    training = build_training_frame(manifest, search_dirs=search_dirs, profiles=profiles)
    model = fit_model(training, manifest.regularization)
    validation = leave_one_dataset_out(training, manifest.regularization)
    training_probabilities = model.synthetic_probability(training)
    reference = training.groupby("base", sort=False)[list(FEATURE_NAMES)].mean()
    labels = training.groupby("base", sort=False)["rotulo"].first()
    return {
        "format_version": MODEL_FORMAT_VERSION,
        "features": list(FEATURE_NAMES),
        "window_size": manifest.window_size,
        "windows_per_dataset": manifest.windows_per_dataset,
        "regularization": manifest.regularization,
        "seed": manifest.seed,
        "medians": model.medians.tolist(),
        "means": model.means.tolist(),
        "scales": model.scales.tolist(),
        "coefficients": model.coefficients.tolist(),
        "intercept": model.intercept,
        "centroid_real": model.centroid_real.tolist(),
        "centroid_synthetic": model.centroid_synthetic.tolist(),
        "training_datasets": [
            {
                "name": dataset.name,
                "csv": Path(dataset.csv).name,
                "label": dataset.label,
                "windows": int((training["base"] == dataset.name).sum()),
                "train_prob_synthetic": float(training_probabilities[training["base"] == dataset.name].mean()),
            }
            for dataset in manifest.datasets
        ],
        "reference_profiles": {
            name: {"label": labels[name], **{key: _json_float(value) for key, value in row.items()}}
            for name, row in reference.iterrows()
        },
        "validation": validation.to_dict(orient="records"),
    }


def _json_float(value: float) -> float | None:
    return None if pd.isna(value) else float(value)


def model_from_payload(payload: dict[str, Any]) -> FittedModel:
    if payload.get("features") != list(FEATURE_NAMES):
        raise ValueError("O modelo salvo usa outro conjunto de atributos; rode 'python cli.py treinar' novamente.")
    return FittedModel(
        medians=np.array(payload["medians"], dtype=float),
        means=np.array(payload["means"], dtype=float),
        scales=np.array(payload["scales"], dtype=float),
        coefficients=np.array(payload["coefficients"], dtype=float),
        intercept=float(payload["intercept"]),
        centroid_real=np.array(payload["centroid_real"], dtype=float),
        centroid_synthetic=np.array(payload["centroid_synthetic"], dtype=float),
    )


def save_model(payload: dict[str, Any], path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def load_model(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _confidence_label(probability: float) -> str:
    distance = abs(probability - 0.5)
    if distance >= 0.3:
        return "alta"
    if distance >= 0.15:
        return "moderada"
    return "baixa (região de fronteira)"


def classify_table(profile: TableProfile, payload: dict[str, Any], window_count: int = 120) -> dict[str, Any]:
    """Classifica uma tabela inédita e decompõe a decisão atributo a atributo."""
    model = model_from_payload(payload)
    windows = extract_feature_matrix(profile, int(payload["window_size"]), window_count, int(payload["seed"]))
    probabilities = model.synthetic_probability(windows)
    centroid_votes = model.centroid_vote(windows)
    mean_probability = float(probabilities.mean())
    label = LABEL_SYNTHETIC if mean_probability >= 0.5 else LABEL_REAL

    mean_features = windows.mean().to_frame().T
    standardized = model.standardize(mean_features)[0]
    contributions = standardized * model.coefficients
    references = pd.DataFrame(payload["reference_profiles"]).T
    real_refs = references[references["label"] == LABEL_REAL][list(FEATURE_NAMES)].astype(float)
    synthetic_refs = references[references["label"] == LABEL_SYNTHETIC][list(FEATURE_NAMES)].astype(float)

    feature_rows: list[dict[str, Any]] = []
    for index, feature in enumerate(FEATURE_NAMES):
        value = float(mean_features[feature].iloc[0])
        real_mean = float(real_refs[feature].mean())
        synthetic_mean = float(synthetic_refs[feature].mean())
        reference_values = references[feature].astype(float).dropna()
        out_of_range = bool(
            not np.isnan(value)
            and len(reference_values)
            and (value < reference_values.min() - 0.05 or value > reference_values.max() + 0.05)
        )
        if np.isnan(value) or np.isnan(real_mean) or np.isnan(synthetic_mean):
            closer = "indeterminado"
        else:
            closer = LABEL_SYNTHETIC if abs(value - synthetic_mean) < abs(value - real_mean) else LABEL_REAL
        feature_rows.append(
            {
                "atributo": feature,
                "valor": value,
                "media_reais": real_mean,
                "media_sinteticas": synthetic_mean,
                "mais_proximo_de": closer,
                "peso_modelo": float(model.coefficients[index]),
                "contribuicao_logit": float(contributions[index]),
                "fora_da_faixa_treino": out_of_range,
            }
        )

    return {
        "dataset_name": profile.name,
        "csv": str(profile.path),
        "row_count": profile.row_count,
        "column_count": profile.trimmed.shape[1],
        "column_types": profile.column_types,
        "window_size": int(payload["window_size"]),
        "window_count": len(windows),
        "label": label,
        "synthetic_probability": mean_probability,
        "probability_interval": (float(np.percentile(probabilities, 2.5)), float(np.percentile(probabilities, 97.5))),
        "synthetic_window_share": float((probabilities >= 0.5).mean()),
        "centroid_synthetic_share": float(centroid_votes.mean()),
        "models_agree": (centroid_votes.mean() >= 0.5) == (label == LABEL_SYNTHETIC),
        "confidence": _confidence_label(mean_probability),
        "intercept": model.intercept,
        "feature_table": pd.DataFrame(feature_rows),
        "window_probabilities": probabilities,
    }
