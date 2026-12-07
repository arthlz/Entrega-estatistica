"""Interface de linha de comando do Protocolo Estatístico Automatizado (PEAC)."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from protocolo.criterios import avaliar_referencias, avaliar_tabela
from protocolo.dados import carregar_tabela
from protocolo.posthoc import avaliar_posthoc
from protocolo.relatorio import gerar_laudo_alvo, gerar_relatorio_referencias


DEFAULT_MANIFEST = Path("configs") / "referencias.json"
DEFAULT_TARGET_CSV = Path("dados") / "Social_media_impact_on_life.csv"
DEFAULT_POSTHOC = Path("configs") / "posthoc_impact_on_life.json"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="peac",
        description="Protocolo Estatístico Automatizado de Auditoria Comparativa (Real × Sintética).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    ref_parser = sub.add_parser(
        "referencias",
        help="Analisa as 4 bases de referência comprovadas e gera o comparativo.",
    )
    ref_parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST), help="Manifesto JSON das 4 referências.")
    ref_parser.add_argument("--data-dir", default="dados", help="Pasta onde ficam os CSVs.")
    ref_parser.add_argument("--output", default="outputs", help="Pasta de saída dos artefatos.")

    eval_parser = sub.add_parser(
        "avaliar",
        help="Aplica os 6 critérios a priori na base alvo e compara com as 4 referências.",
    )
    eval_parser.add_argument("--csv", default=str(DEFAULT_TARGET_CSV), help="CSV alvo a ser avaliado.")
    eval_parser.add_argument("--name", default=None, help="Nome amigável da base no laudo.")
    eval_parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST), help="Manifesto JSON das 4 referências.")
    eval_parser.add_argument("--data-dir", default="dados", help="Pasta onde ficam os CSVs de referência.")
    eval_parser.add_argument("--posthoc", default=None, help="JSON opcional de regras exploratórias post-hoc.")
    eval_parser.add_argument("--sem-posthoc", action="store_true", help="Desativa o bloco exploratório post-hoc.")
    eval_parser.add_argument("--output", default="outputs", help="Pasta de saída dos artefatos.")

    return parser.parse_args(argv)


def _resolve_posthoc_path(csv_path: Path, explicit_posthoc: str | None, disable_posthoc: bool) -> Path | None:
    if disable_posthoc:
        return None
    if explicit_posthoc is not None:
        return Path(explicit_posthoc)
    if csv_path.name == DEFAULT_TARGET_CSV.name and DEFAULT_POSTHOC.is_file():
        return DEFAULT_POSTHOC
    return None


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        if args.command == "referencias":
            ref_evals = avaliar_referencias(args.manifest, data_dir=args.data_dir)
            artifacts = gerar_relatorio_referencias(ref_evals, output_dir=args.output)
            print(f"Referências avaliadas ({len(ref_evals)} bases):")
            for ev in ref_evals:
                m = ev.summary_metrics
                print(
                    f"  • {ev.profile.name:24s} | origem={ev.origin_label:9s} | "
                    f"sint={m['criterios_sintetica']} real={m['criterios_real']} | {ev.verdict_label}"
                )
            for label, path in artifacts.items():
                print(f"  - {label}: {path}")
            return 0

        if args.command == "avaliar":
            ref_evals = avaliar_referencias(args.manifest, data_dir=args.data_dir)
            target_name = args.name or ("Impact on Life (alvo)" if Path(args.csv).name == DEFAULT_TARGET_CSV.name else None)
            target_profile = carregar_tabela(args.csv, name=target_name)
            target_eval = avaliar_tabela(target_profile)
            posthoc_path = _resolve_posthoc_path(target_profile.path, args.posthoc, args.sem_posthoc)
            posthoc_findings = avaliar_posthoc(target_profile, posthoc_path) if posthoc_path else []
            artifacts = gerar_laudo_alvo(
                target_eval=target_eval,
                reference_evals=ref_evals,
                posthoc_findings=posthoc_findings,
                output_dir=args.output,
            )
            m = target_eval.summary_metrics
            print(f"Base avaliada: {target_profile.name} (N={target_profile.row_count:,})".replace(",", "."))
            print(f"Parecer a priori: {target_eval.verdict_label}")
            print(f"  - Critérios: {m['criterios_sintetica']} → sintética | {m['criterios_real']} → real | {m['criterios_neutros']} neutros")
            if posthoc_findings:
                print(f"  - Verificações exploratórias (post-hoc): {len(posthoc_findings)} regra(s) executada(s) em seção separada")
            for label, path in artifacts.items():
                print(f"  - {label}: {path}")
            return 0
    except (FileNotFoundError, ValueError, KeyError, OSError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
