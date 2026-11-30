"""Suíte automatizada de testes unitários e de integração do Auditor Estatístico v2."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd

from auditor.checks import compute_normalized_entropy, detect_internal_gaps
from auditor.engine import StatisticalAuditor, build_auto_config
from auditor.loader import prepare_validated_dataset
from auditor.report import _format_markdown_table, export_audit_bundle
from auditor.schema import parse_audit_config


class TestStatisticalAuditor(unittest.TestCase):
    """Testa schema, blocos 1–6, detecção forense, modo auto e exportação."""

    def test_schema_rejects_inverted_limits(self) -> None:
        bad_payload = {
            "dataset_name": "Teste Inválido",
            "csv_path": "inexistente.csv",
            "variables": {
                "Escore": {"column": "score", "type": "discreta", "limits": [10, 0]}
            },
        }
        with self.assertRaises(ValueError):
            parse_audit_config(bad_payload)

    def test_entropy_and_internal_gap_detection(self) -> None:
        uniform_series = pd.Series(["A", "B", "C", "D"] * 50)
        self.assertAlmostEqual(compute_normalized_entropy(uniform_series), 1.0, places=4)

        left_cluster = np.linspace(10.0, 40.0, 200)
        right_cluster = np.linspace(70.0, 100.0, 200)
        gapped_series = pd.Series(np.concatenate([left_cluster, right_cluster]))
        gaps = detect_internal_gaps(gapped_series, bins=20)
        self.assertGreaterEqual(len(gaps), 1)

    def test_end_to_end_synthetic_signal_detection_and_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            csv_file = tmp_path / "synthetic_test.csv"

            row_total = 300
            rng = np.random.default_rng(42)
            screen_vals = np.concatenate([
                rng.uniform(1.0, 4.0, size=150),
                rng.uniform(8.0, 12.0, size=150),
            ])
            sleep_vals = np.round(10.0 - 0.5 * screen_vals, 2)
            score_vals = np.clip(np.round(10.0 - 2.0 * screen_vals), 0, 20).astype(int)
            age_vals = np.concatenate([np.full(40, 13), rng.integers(14, 40, size=row_total - 40)])
            occ_vals = ["Retired" if idx < 50 else "Student" for idx in range(row_total)]
            plat_vals = ["Alpha", "Beta", "Gamma"] * (row_total // 3)

            synthetic_df = pd.DataFrame(
                {
                    "id": [f"P{idx:04d}" for idx in range(row_total)],
                    "age": age_vals,
                    "occupation": occ_vals,
                    "platform": plat_vals,
                    "screen_hours": np.round(screen_vals, 1),
                    "sleep_hours": sleep_vals,
                    "low_mood": score_vals,
                }
            )
            synthetic_df.to_csv(csv_file, index=False)

            config = parse_audit_config(
                {
                    "dataset_name": "Base Sintética de Teste",
                    "csv_path": str(csv_file),
                    "identifier_column": "id",
                    "primary_nominal_variable": "Plataforma",
                    "variables": {
                        "Idade": {"column": "age", "type": "discreta", "domain": [0, 120], "step": 1},
                        "Ocupação": {"column": "occupation", "type": "nominal"},
                        "Plataforma": {"column": "platform", "type": "nominal"},
                        "Tela": {"column": "screen_hours", "type": "quantitativa", "domain": [0, 24], "step": 0.1},
                        "Sono": {"column": "sleep_hours", "type": "quantitativa", "domain": [0, 24], "step": 0.01},
                        "Baixo humor": {"column": "low_mood", "type": "discreta", "limits": [0, 20], "step": 1},
                    },
                    "profile_fields": ["Idade", "Plataforma", "Tela", "Sono"],
                    "pairs": [
                        {"left": "Tela", "right": "Sono", "expected_sign": "negative"},
                        {"left": "Tela", "right": "Baixo humor", "expected_sign": "positive"},
                    ],
                    "consistency_rules": [
                        {
                            "name": "Fórmula exata sono ~ 10 - 0.5*tela",
                            "rule_type": "linear_formula",
                            "params": {
                                "predictor_column": "Tela",
                                "target_column": "Sono",
                                "intercept": 10.0,
                                "slope": -0.5,
                                "round_decimals": 2,
                                "tolerance": 0.06,
                            },
                        },
                        {
                            "name": "Idade < 45 aposentado",
                            "rule_type": "condition_violation",
                            "params": {
                                "violation_conditions": [
                                    {"field": "Idade", "op": "lt", "value": 45},
                                    {"field": "Ocupação", "op": "eq", "value": "Retired"},
                                ]
                            },
                        },
                    ],
                }
            )

            auditor = StatisticalAuditor()
            result = auditor.audit(config)

            self.assertEqual(result.row_count, row_total)
            self.assertGreaterEqual(result.forensic_summary["Lacunas (Gaps)"], 1)
            self.assertGreaterEqual(result.forensic_summary["Alertas Fortes"], 4)
            self.assertTrue(all(item.alternative_explanation for item in result.findings))

            artifacts = export_audit_bundle([result], output_dir=tmp_path / "out", prefix="teste")
            for artifact_path in artifacts.values():
                self.assertTrue(artifact_path.is_file())

    def test_auto_config_audits_unseen_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_file = Path(tmp_dir) / "unseen.csv"
            pd.DataFrame(
                {
                    "user_id": [f"U{idx}" for idx in range(50)],
                    "hours": np.linspace(1.0, 5.0, 50).round(1),
                    "score": np.arange(50) % 10,
                    "group": ["A", "B"] * 25,
                }
            ).to_csv(csv_file, index=False)

            auto_cfg = build_auto_config(csv_file, dataset_name="CSV Inédito")
            result = StatisticalAuditor().audit(auto_cfg)
            self.assertEqual(result.row_count, 50)
            self.assertEqual(result.config.identifier_column, "user_id")

    def test_schema_rejects_unknown_pair_variable(self) -> None:
        with self.assertRaises(ValueError):
            parse_audit_config(
                {
                    "dataset_name": "Par inválido",
                    "csv_path": "x.csv",
                    "variables": {"A": {"column": "a", "type": "discreta"}},
                    "pairs": [{"left": "A", "right": "B"}],
                }
            )

    def test_schema_rejects_unknown_rule_type(self) -> None:
        with self.assertRaises(ValueError):
            parse_audit_config(
                {
                    "dataset_name": "Regra inválida",
                    "csv_path": "x.csv",
                    "variables": {"A": {"column": "a", "type": "discreta"}},
                    "consistency_rules": [{"name": "r", "rule_type": "magia", "params": {}}],
                }
            )

    def test_schema_rejects_non_increasing_bins(self) -> None:
        with self.assertRaises(ValueError):
            parse_audit_config(
                {
                    "dataset_name": "Bins inválidos",
                    "csv_path": "x.csv",
                    "variables": {"A": {"column": "a", "type": "discreta"}},
                    "consistency_rules": [
                        {
                            "name": "r",
                            "rule_type": "cut_equals",
                            "params": {
                                "source_column": "A",
                                "target_column": "A",
                                "bins": [0, 0, 1],
                                "labels": ["a", "b"],
                            },
                        }
                    ],
                }
            )

    def test_declared_missing_and_not_applicable_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_file = Path(tmp_dir) / "codes.csv"
            pd.DataFrame(
                {"x": ["1", "NAO", "NA", "3"], "y": ["10", "20", "30", "40"]}
            ).to_csv(csv_file, index=False)

            config = parse_audit_config(
                {
                    "dataset_name": "Códigos declarados",
                    "csv_path": str(csv_file),
                    "variables": {
                        "X": {
                            "column": "x",
                            "type": "discreta",
                            "missing_codes": ["NAO"],
                            "not_applicable_codes": ["NA"],
                        },
                        "Y": {"column": "y", "type": "discreta"},
                    },
                }
            )
            prepared = prepare_validated_dataset(config)
            row = next(item for item in prepared.quality_rows if item["variável"] == "X")
            self.assertEqual(row["ausências comuns"], 1)
            self.assertEqual(row["saltos documentados"], 1)
            self.assertEqual(row["ausências totais"], 2)
            self.assertEqual(row["presentes"], 2)
            self.assertEqual(row["válidos"], 2)

    def test_markdown_table_escapes_header_pipes(self) -> None:
        table = _format_markdown_table(pd.DataFrame([{"Máx |Spearman|": 0.5, "Base": "X"}]))
        self.assertIn("Máx \\|Spearman\\|", table)
        self.assertIn("| Base |", table)

    def test_shipped_configs_separate_real_from_synthetic(self) -> None:
        repo_root = Path(__file__).resolve().parents[1]
        data_dir = repo_root / "dados"
        if not data_dir.is_dir():
            self.skipTest("Pasta dados/ ausente; integração com as 5 bases ignorada.")

        expected = {
            "01_smmh.json": (481, 0),
            "02_umd_real.json": (579, 0),
            "03_sintetica_ref.json": (5000, 3),
            "04_screentime_2026.json": (7000, 3),
            "05_impact_on_life.json": (4500, 3),
        }
        auditor = StatisticalAuditor(search_dirs=(data_dir,))
        for filename, (row_count, minimum_strong) in expected.items():
            with self.subTest(config=filename):
                result = auditor.audit_from_config(repo_root / "configs" / filename)
                self.assertEqual(result.row_count, row_count)
                strong_count = result.forensic_summary["Alertas Fortes"]
                self.assertGreaterEqual(strong_count, minimum_strong)
                if minimum_strong == 0:
                    self.assertEqual(strong_count, 0)
                self.assertIn("Veredito (triagem)", result.forensic_summary)
                self.assertTrue(all(item.alternative_explanation for item in result.findings))


if __name__ == "__main__":
    unittest.main()
