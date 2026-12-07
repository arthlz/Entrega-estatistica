"""Protocolo Estatístico Automatizado de Auditoria Comparativa (PEAC)."""

from protocolo.criterios import (
    CriterionEvidence,
    DatasetEvaluation,
    ReferenceManifestEntry,
    avaliar_referencias,
    avaliar_tabela,
    carregar_manifesto,
)
from protocolo.dados import TableProfile, carregar_tabela, resolver_csv
from protocolo.posthoc import PostHocFinding, avaliar_posthoc
from protocolo.relatorio import gerar_laudo_alvo, gerar_relatorio_referencias

__all__ = [
    "CriterionEvidence",
    "DatasetEvaluation",
    "PostHocFinding",
    "ReferenceManifestEntry",
    "TableProfile",
    "avaliar_posthoc",
    "avaliar_referencias",
    "avaliar_tabela",
    "carregar_manifesto",
    "carregar_tabela",
    "gerar_laudo_alvo",
    "gerar_relatorio_referencias",
    "resolver_csv",
]
