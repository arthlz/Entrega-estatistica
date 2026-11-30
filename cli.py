"""Interface de linha de comando (CLI) do Auditor Estatístico de Bases (Protocolo v2)."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from auditor.engine import StatisticalAuditor, build_auto_config
from auditor.report import export_audit_bundle


def _parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="auditor-estatistico",
        description="Auditor Estatístico e Forense de Bases Tabulares (Protocolo v2).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Subcomando 1: auditar uma base a partir de JSON
    audit_parser = subparsers.add_parser("audit", help="Audita uma base usando arquivo JSON de configuração.")
    audit_parser.add_argument("--config", required=True, help="Caminho para o arquivo JSON da base.")
    audit_parser.add_argument("--data-dir", default=".", help="Diretório adicional para localizar o CSV.")
    audit_parser.add_argument("--output", default="outputs", help="Diretório de saída dos artefatos.")
    audit_parser.add_argument("--prefix", default=None, help="Prefixo dos arquivos gerados.")

    # Subcomando 2: auditar um lote de JSONs e gerar comparativo consolidado
    batch_parser = subparsers.add_parser("batch", help="Audita todos os JSONs de uma pasta e gera comparativo.")
    batch_parser.add_argument("--configs-dir", default="configs", help="Pasta contendo os JSONs de configuração.")
    batch_parser.add_argument("--data-dir", default=".", help="Diretório onde estão os arquivos CSV.")
    batch_parser.add_argument("--output", default="outputs", help="Diretório de saída dos artefatos.")
    batch_parser.add_argument("--prefix", default="consolidado_5_bases", help="Prefixo dos arquivos consolidados.")

    # Subcomando 3: auditoria rápida de qualquer CSV inédito sem JSON prévio
    auto_parser = subparsers.add_parser("auto", help="Infere schema automaticamente e audita qualquer CSV inédito.")
    auto_parser.add_argument("--csv", required=True, help="Caminho para o arquivo CSV inédito.")
    auto_parser.add_argument("--name", default=None, help="Nome amigável da base no relatório.")
    auto_parser.add_argument("--sep", default=",", help="Separador de colunas do CSV (padrão: ',').")
    auto_parser.add_argument("--decimal", default=".", help="Separador decimal do CSV (padrão: '.').")
    auto_parser.add_argument(
        "--encoding", default="utf-8-sig", help="Encoding do CSV (padrão: 'utf-8-sig')."
    )
    auto_parser.add_argument("--output", default="outputs", help="Diretório de saída dos artefatos.")

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_arguments(argv)

    if args.command == "audit":
        try:
            auditor = StatisticalAuditor(search_dirs=(Path(args.data_dir),))
            result = auditor.audit_from_config(args.config)
            prefix = args.prefix or Path(args.config).stem
            artifacts = export_audit_bundle([result], output_dir=args.output, prefix=prefix)
        except (FileNotFoundError, ValueError, KeyError, OSError) as exc:
            print(f"Erro ao auditar '{args.config}': {exc}", file=sys.stderr)
            return 1
        print(
            f"Auditoria concluída: {result.config.dataset_name} "
            f"(N={result.row_count:,}, alertas fortes={result.forensic_summary['Alertas Fortes']}, "
            f"veredito={result.forensic_summary['Veredito (triagem)']})."
        )
        for artifact_name, artifact_path in artifacts.items():
            print(f"  - {artifact_name}: {artifact_path}")
        return 0

    if args.command == "batch":
        config_files = sorted(Path(args.configs_dir).glob("*.json"))
        if not config_files:
            print(f"Nenhum arquivo JSON encontrado em '{args.configs_dir}'.", file=sys.stderr)
            return 1
        auditor = StatisticalAuditor(search_dirs=(Path(args.data_dir),))
        results = []
        failures: list[tuple[Path, Exception]] = []
        for config_path in config_files:
            try:
                results.append(auditor.audit_from_config(config_path))
            except (FileNotFoundError, ValueError, KeyError, OSError) as exc:
                failures.append((config_path, exc))
                print(f"  ! Falha em {config_path.name}: {exc}", file=sys.stderr)

        if not results:
            print("Nenhuma base pôde ser auditada; verifique os caminhos em --data-dir.", file=sys.stderr)
            return 1

        artifacts = export_audit_bundle(results, output_dir=args.output, prefix=args.prefix)
        print(f"Auditoria consolidada concluída para {len(results)} base(s):")
        for res in results:
            print(
                f"  • {res.config.dataset_name:24s} | N={res.row_count:5d} | "
                f"Fortes={res.forensic_summary['Alertas Fortes']} | "
                f"Atenção={res.forensic_summary['Alertas Atenção']} | "
                f"{res.forensic_summary['Veredito (triagem)']}"
            )
        print("Artefatos gerados:")
        for artifact_name, artifact_path in artifacts.items():
            print(f"  - {artifact_name}: {artifact_path}")
        if failures:
            print(f"{len(failures)} base(s) falharam: {', '.join(path.name for path, _ in failures)}", file=sys.stderr)
            return 1
        return 0

    if args.command == "auto":
        try:
            auto_config = build_auto_config(
                csv_path=args.csv,
                dataset_name=args.name,
                separator=args.sep,
                encoding=args.encoding,
                decimal=args.decimal,
            )
            auditor = StatisticalAuditor(search_dirs=(Path(args.csv).parent,))
            result = auditor.audit(auto_config)
            prefix = f"auto_{Path(args.csv).stem}"
            artifacts = export_audit_bundle([result], output_dir=args.output, prefix=prefix)
        except (FileNotFoundError, ValueError, KeyError, OSError) as exc:
            print(f"Erro na auditoria automática de '{args.csv}': {exc}", file=sys.stderr)
            return 1
        print(
            f"Auditoria automática concluída: {result.config.dataset_name} "
            f"(N={result.row_count:,}, veredito={result.forensic_summary['Veredito (triagem)']})."
        )
        for artifact_name, artifact_path in artifacts.items():
            print(f"  - {artifact_name}: {artifact_path}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
