"""Motor Python unificado para auditoria estatística e forense de bases tabulares."""

from auditor.engine import StatisticalAuditor, build_auto_config
from auditor.schema import AuditConfig, DatasetAuditResult, load_audit_config

__all__ = [
    "AuditConfig",
    "DatasetAuditResult",
    "StatisticalAuditor",
    "build_auto_config",
    "load_audit_config",
]
