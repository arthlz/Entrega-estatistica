"""Verificador universal: combina o modelo aprendido, as evidências de base e o Protocolo v2."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
import json
from pathlib import Path
from typing import Any

from auditor.engine import StatisticalAuditor, build_auto_config
from auditor.evidence import Evidence, collect_dataset_evidence
from auditor.learner import LABEL_REAL, LABEL_SYNTHETIC, classify_table
from auditor.schema import DatasetAuditResult, load_audit_config
from auditor.universal import TableProfile, load_table


LABEL_TEXT = {LABEL_SYNTHETIC: "FALSA (sintética)", LABEL_REAL: "VERDADEIRA (coleta real)"}


@dataclass
class VerificationResult:
    profile: TableProfile
    classification: dict[str, Any]
    evidences: list[Evidence]
    protocol: DatasetAuditResult | None
    protocol_source: str

    @property
    def evidence_tally(self) -> Counter:
        return Counter(evidence.leans for evidence in self.evidences)

    @property
    def evidence_label(self) -> str | None:
        tally = self.evidence_tally
        if tally[LABEL_SYNTHETIC] == tally[LABEL_REAL]:
            return None
        return LABEL_SYNTHETIC if tally[LABEL_SYNTHETIC] > tally[LABEL_REAL] else LABEL_REAL

    @property
    def protocol_label(self) -> str | None:
        if self.protocol is None:
            return None
        strong = int(self.protocol.forensic_summary["Alertas Fortes"])
        return LABEL_SYNTHETIC if strong >= 3 else LABEL_REAL if strong == 0 else None

    @property
    def final_label(self) -> str:
        return self.classification["label"]

    @property
    def agreeing_lines(self) -> tuple[int, int]:
        votes = [
            self.classification["label"],
            LABEL_SYNTHETIC if self.classification["centroid_synthetic_share"] >= 0.5 else LABEL_REAL,
            self.evidence_label,
            self.protocol_label,
        ]
        cast = [vote for vote in votes if vote is not None]
        return sum(vote == self.final_label for vote in cast), len(cast)


def evidence_scoreboard(profile: TableProfile) -> dict[str, int]:
    tally = Counter(evidence.leans for evidence in collect_dataset_evidence(profile))
    return {key: int(tally[key]) for key in (LABEL_SYNTHETIC, LABEL_REAL, "neutra")}


def _find_protocol_config(csv_path: Path, configs_dir: Path | None) -> Path | None:
    if configs_dir is None or not configs_dir.is_dir():
        return None
    for config_path in sorted(configs_dir.glob("*.json")):
        payload = json.loads(config_path.read_text(encoding="utf-8"))
        if Path(str(payload.get("csv_path", ""))).name == csv_path.name:
            return config_path
    return None


def _run_protocol(profile: TableProfile, configs_dir: Path | None) -> tuple[DatasetAuditResult | None, str]:
    config_path = _find_protocol_config(profile.path, configs_dir)
    auditor = StatisticalAuditor(search_dirs=(profile.path.parent,))
    try:
        if config_path is not None:
            config = replace(load_audit_config(config_path), csv_path=str(profile.path))
            return auditor.audit(config), f"configuração declarada `{config_path.name}`"
        config = build_auto_config(profile.path, profile.name, separator=profile.separator, encoding=profile.encoding)
        return auditor.audit(config), "configuração inferida automaticamente (modo auto)"
    except (ValueError, KeyError, OSError) as exc:
        return None, f"não executado ({exc})"


def verify_csv(
    csv_path: str | Path,
    model_payload: dict[str, Any],
    name: str | None = None,
    configs_dir: str | Path | None = None,
) -> VerificationResult:
    """Classifica um CSV como real ou sintético e reúne toda a evidência de apoio."""
    profile = load_table(Path(csv_path), name=name)
    classification = classify_table(profile, model_payload)
    evidences = collect_dataset_evidence(profile)
    protocol, protocol_source = _run_protocol(profile, Path(configs_dir) if configs_dir else None)
    return VerificationResult(profile, classification, evidences, protocol, protocol_source)
