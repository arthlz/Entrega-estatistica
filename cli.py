"""Interface de linha de comando: verificador universal real × sintético e Protocolo v2."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from auditor.engine import StatisticalAuditor, build_auto_config
from auditor.learner import load_manifest, load_model, save_model, train_verifier
from auditor.loader import resolve_csv_path
from auditor.report import export_audit_bundle
from auditor.universal import load_table
from auditor.verdict_report import export_verification_bundle, write_training_report
from auditor.verifier import LABEL_TEXT, evidence_scoreboard, verify_csv


DEFAULT_MODEL_PATH = Path("modelo") / "verificador.json"
DEFAULT_MANIFEST_PATH = Path("configs") / "treino" / "manifesto.json"


def _parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="auditor-estatistico",
        description="Verificador universal de bases tabulares (real × sintética) e auditoria pelo Protocolo v2.",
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

    # Subcomando 4: aprender o padrão real × sintético com as bases rotuladas
    train_parser = subparsers.add_parser("treinar", help="Treina o verificador com as bases rotuladas do manifesto.")
    train_parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST_PATH), help="Manifesto JSON das bases rotuladas.")
    train_parser.add_argument("--data-dir", default="dados", help="Diretório onde estão os CSVs de treino.")
    train_parser.add_argument("--model", default=str(DEFAULT_MODEL_PATH), help="Arquivo JSON do modelo a ser salvo.")
    train_parser.add_argument("--output", default="outputs", help="Diretório do dossiê de treino.")

    # Subcomando 5: classificar qualquer CSV como verdadeiro (real) ou falso (sintético)
    verify_parser = subparsers.add_parser("verificar", help="Classifica um CSV como real ou sintético com laudo completo.")
    verify_parser.add_argument("--csv", required=True, help="Caminho do CSV a verificar.")
    verify_parser.add_argument("--name", default=None, help="Nome amigável da base no laudo.")
    verify_parser.add_argument("--model", default=str(DEFAULT_MODEL_PATH), help="Modelo treinado (JSON).")
    verify_parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST_PATH), help="Manifesto usado se o modelo não existir.")
    verify_parser.add_argument("--data-dir", default="dados", help="Diretório dos CSVs de treino (se precisar treinar).")
    verify_parser.add_argument("--configs-dir", default="configs", help="Pasta de JSONs do Protocolo v2 (opcional).")
    verify_parser.add_argument("--output", default="outputs", help="Diretório de saída do laudo.")

    return parser.parse_args(argv)


def _train(manifest_path: str, data_dir: str, model_path: str, output_dir: str) -> dict:
    manifest = load_manifest(manifest_path)
    search_dirs = (Path(data_dir),)
    profiles = {
        dataset.name: load_table(resolve_csv_path(dataset.csv, base_dirs=search_dirs), name=dataset.name)
        for dataset in manifest.datasets
    }
    payload = train_verifier(manifest, search_dirs=search_dirs, profiles=profiles)
    payload["evidence_scoreboard"] = {name: evidence_scoreboard(profile) for name, profile in profiles.items()}
    save_model(payload, model_path)
    report_path = write_training_report(payload, Path(output_dir) / "treino_dossie.md")
    hits = sum(bool(row.get("acerto")) for row in payload["validation"])
    print(f"Modelo treinado com {len(manifest.datasets)} bases e salvo em {model_path}.")
    print(f"Validação leave-one-dataset-out: {hits}/{len(payload['validation'])} bases inéditas classificadas corretamente.")
    print(f"  - dossiê de treino: {report_path}")
    return payload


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

    if args.command == "treinar":
        try:
            _train(args.manifest, args.data_dir, args.model, args.output)
        except (FileNotFoundError, ValueError, KeyError, OSError) as exc:
            print(f"Erro no treino: {exc}", file=sys.stderr)
            return 1
        return 0

    if args.command == "verificar":
        try:
            if Path(args.model).is_file():
                payload = load_model(args.model)
            else:
                print(f"Modelo '{args.model}' não encontrado; treinando a partir de '{args.manifest}'.")
                payload = _train(args.manifest, args.data_dir, args.model, args.output)
            result = verify_csv(args.csv, payload, name=args.name, configs_dir=args.configs_dir)
            artifacts = export_verification_bundle(result, payload, args.output, f"verificacao_{Path(args.csv).stem}")
        except (FileNotFoundError, ValueError, KeyError, OSError) as exc:
            print(f"Erro ao verificar '{args.csv}': {exc}", file=sys.stderr)
            return 1
        agree, total = result.agreeing_lines
        print(
            f"Veredito: {LABEL_TEXT[result.final_label]} | P(sintética) = "
            f"{result.classification['synthetic_probability']:.3f} | confiança {result.classification['confidence']} | "
            f"{agree}/{total} linhas de evidência concordam."
        )
        for artifact_name, artifact_path in artifacts.items():
            print(f"  - {artifact_name}: {artifact_path}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
