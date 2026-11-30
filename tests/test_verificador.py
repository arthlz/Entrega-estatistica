"""Testes do verificador universal (atributos, aprendizado, evidências e laudo)."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd

from auditor.evidence import collect_dataset_evidence
from auditor.learner import (
    LABEL_REAL,
    LABEL_SYNTHETIC,
    classify_table,
    fit_model,
    load_manifest,
    load_model,
)
from auditor.universal import FEATURE_NAMES, FEATURE_SPECS, extract_window_features, load_table
from auditor.verdict_report import export_verification_bundle
from auditor.verifier import verify_csv


REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "dados"
MODEL_PATH = REPO_ROOT / "modelo" / "verificador.json"
TARGET_CSV = DATA_DIR / "Social_media_impact_on_life.csv"


def _synthetic_frame(rows: int = 600, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    sleep = np.round(np.clip(rng.normal(7, 1, rows), 4, 10), 1).astype(str)
    sleep[rng.choice(rows, size=rows // 100, replace=False)] = ""
    return pd.DataFrame(
        {
            "participant_id": [f"P{300000 + index}" for index in range(rows)],
            "age": np.clip(np.round(rng.normal(30, 12, rows)), 13, 70).astype(int),
            "sleep_hours": sleep,
            "score": np.clip(np.round(rng.normal(12, 5, rows)), 0, 27).astype(int),
            "platform": rng.choice(["A", "B", "C", "D"], rows),
            "region": rng.choice(["N", "S", "E", "W"], rows),
            "occupation": rng.choice(["Student", "Employed", "Retired"], rows),
        }
    )


def _real_like_frame(rows: int = 600, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    age = rng.permutation(np.concatenate([rng.integers(18, 24, rows * 2 // 3), rng.integers(25, 80, rows - rows * 2 // 3)]))
    occupation = np.where(age < 24, "University Student", np.where(age > 64, "Retired", "Salaried Worker"))
    gender = rng.choice(["Female", "Male", "Male ", "Non-binary", "Non binary", "NB"], rows, p=[0.52, 0.4, 0.03, 0.02, 0.02, 0.01])
    platforms = np.where(
        age < 24,
        rng.choice(["Instagram", "Facebook, Instagram"], rows),
        rng.choice(["Facebook", "Facebook, YouTube"], rows),
    )
    base = rng.integers(1, 6, rows)
    return pd.DataFrame(
        {
            "Timestamp": [f"4/18/2022 19:{index // 60:02d}:{index % 60:02d}" for index in range(rows)],
            "age": age,
            "gender": gender,
            "occupation": occupation,
            "relationship": np.where(age > 30, "Married", rng.choice(["Single", "In a relationship"], rows)),
            "platforms": platforms,
            "item_1": base,
            "item_2": np.clip(base + rng.integers(-1, 2, rows), 1, 5),
            "item_3": np.clip(base + rng.integers(-2, 2, rows), 1, 5),
        }
    )


class TestUniversalFeatures(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _profile(self, frame: pd.DataFrame, name: str, separator: str = ","):
        path = self.tmp_path / f"{name}.csv"
        frame.to_csv(path, index=False, sep=separator)
        return load_table(path, name=name)

    def test_generator_artifacts_are_detected(self) -> None:
        features = extract_window_features(self._profile(_synthetic_frame(), "sintetica"), 0, 300)
        self.assertEqual(features["id_sequencial"], 1.0)
        self.assertGreater(features["ausencia_pontual"], 0.0)
        self.assertGreater(features["colunas_decimais"], 0.0)
        self.assertLess(features["associacao_categorica"], 0.5)

    def test_human_collection_artifacts_are_detected(self) -> None:
        features = extract_window_features(self._profile(_real_like_frame(), "real"), 0, 300)
        synthetic = extract_window_features(self._profile(_synthetic_frame(), "sintetica"), 0, 300)
        self.assertEqual(features["id_sequencial"], 0.0)
        self.assertGreater(features["variantes_grafia"], 0.0)
        self.assertGreater(features["multiselecao"], 0.0)
        self.assertGreater(features["associacao_categorica"], synthetic["associacao_categorica"])

    def test_separator_is_sniffed(self) -> None:
        profile = self._profile(_synthetic_frame(rows=50), "ponto_virgula", separator=";")
        self.assertEqual(profile.separator, ";")
        self.assertEqual(profile.column_types["participant_id"], "identificador")
        self.assertEqual(profile.column_types["sleep_hours"], "decimal")

    def test_dataset_evidence_flags_round_missingness_and_sequential_ids(self) -> None:
        tests = {evidence.test: evidence for evidence in collect_dataset_evidence(self._profile(_synthetic_frame(rows=2000), "ev"))}
        self.assertEqual(tests["Taxas de ausência 'redondas'"].leans, LABEL_SYNTHETIC)
        self.assertEqual(tests["Identificador sequencial perfeito"].leans, LABEL_SYNTHETIC)
        self.assertEqual(tests["Independência entre colunas categóricas"].leans, LABEL_SYNTHETIC)


class TestLearner(unittest.TestCase):
    def test_weights_respect_theoretical_direction(self) -> None:
        rng = np.random.default_rng(7)
        rows = []
        for base, label in (("r1", LABEL_REAL), ("r2", LABEL_REAL), ("s1", LABEL_SYNTHETIC), ("s2", LABEL_SYNTHETIC)):
            for _ in range(30):
                rows.append({"base": base, "rotulo": label, **{name: rng.random() for name in FEATURE_NAMES}})
        model = fit_model(pd.DataFrame(rows), regularization=1.0)
        for name, weight in zip(FEATURE_NAMES, model.coefficients):
            direction = FEATURE_SPECS[name].direction
            if direction > 0:
                self.assertGreaterEqual(weight, 0.0, name)
            elif direction < 0:
                self.assertLessEqual(weight, 0.0, name)
            else:
                self.assertEqual(weight, 0.0, name)

    def test_manifest_requires_both_classes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            manifest = Path(tmp_dir) / "treino.json"
            manifest.write_text(json.dumps({"datasets": [{"name": "a", "csv": "a.csv", "label": "real"}]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_manifest(manifest)

    def test_shipped_manifest_labels_match_the_study_ground_truth(self) -> None:
        manifest = load_manifest(REPO_ROOT / "configs" / "treino" / "manifesto.json")
        labels = {dataset.csv: dataset.label for dataset in manifest.datasets}
        self.assertEqual(
            labels,
            {
                "smmh.csv": LABEL_REAL,
                "mental_health2425v8in.csv": LABEL_REAL,
                "mental_health_social_media_dataset.csv": LABEL_SYNTHETIC,
                "social_media_screentime_mental_health_2026.csv": LABEL_SYNTHETIC,
            },
        )
        self.assertNotIn("Social_media_impact_on_life.csv", labels, "a base alvo não pode participar do treino")


@unittest.skipUnless(MODEL_PATH.is_file() and TARGET_CSV.is_file(), "modelo treinado ou CSV alvo ausente")
class TestShippedVerifier(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.payload = load_model(MODEL_PATH)

    def test_training_bases_are_classified_with_their_labels(self) -> None:
        for item in self.payload["training_datasets"]:
            result = classify_table(load_table(DATA_DIR / item["csv"], name=item["name"]), self.payload, window_count=20)
            self.assertEqual(result["label"], item["label"], item["name"])

    def test_target_base_is_classified_as_synthetic_and_report_is_written(self) -> None:
        result = verify_csv(TARGET_CSV, self.payload, configs_dir=REPO_ROOT / "configs")
        self.assertEqual(result.final_label, LABEL_SYNTHETIC)
        self.assertGreater(result.classification["synthetic_probability"], 0.8)
        agree, total = result.agreeing_lines
        self.assertEqual(agree, total)
        with tempfile.TemporaryDirectory() as tmp_dir:
            artifacts = export_verification_bundle(result, self.payload, tmp_dir, "alvo")
            report = artifacts["laudo_md"].read_text(encoding="utf-8")
            self.assertIn("FALSA (sintética)", report)
            self.assertTrue(artifacts["painel_png"].stat().st_size > 0)


if __name__ == "__main__":
    unittest.main()
