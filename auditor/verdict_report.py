"""Relatórios do verificador: dossiê de treino e laudo de verificação de uma base."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from auditor.learner import LABEL_REAL, LABEL_SYNTHETIC
from auditor.report import _format_markdown_table
from auditor.universal import FEATURE_NAMES, FEATURE_SPECS
from auditor.verifier import LABEL_TEXT, VerificationResult


_LEANS_TEXT = {LABEL_SYNTHETIC: "sintética", LABEL_REAL: "real", "neutra": "neutra", "indeterminado": "—"}
_COLORS = {LABEL_SYNTHETIC: "#c0392b", LABEL_REAL: "#2471a3", "neutra": "#7f8c8d"}


def _pct(value: float) -> str:
    return f"{100 * value:.1f}%"


def _feature_label(name: str) -> str:
    return FEATURE_SPECS[name].label


def _direction_text(direction: int) -> str:
    return {1: "↑ sintética", -1: "↑ real", 0: "descritivo"}[direction]


def write_training_report(payload: dict[str, Any], output_path: str | Path) -> Path:
    """Escreve o dossiê do treino: bases, pesos aprendidos, perfis e validação cruzada."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    datasets = pd.DataFrame(payload["training_datasets"])
    validation = pd.DataFrame(payload["validation"])
    references = pd.DataFrame(payload["reference_profiles"]).T
    scoreboard = payload.get("evidence_scoreboard", {})

    sections = [
        "# Dossiê de Treino do Verificador Universal",
        f"Janela = {payload['window_size']} linhas contíguas · {payload['windows_per_dataset']} janelas por base · "
        f"regularização C = {payload['regularization']} · semente = {payload['seed']}.",
        "## 1. Bases rotuladas",
        _format_markdown_table(
            pd.DataFrame(
                {
                    "base": datasets["name"],
                    "arquivo": datasets["csv"],
                    "rótulo": datasets["label"].map(LABEL_TEXT),
                    "janelas": datasets["windows"],
                    "P(sintética) no treino": datasets["train_prob_synthetic"].round(3),
                    "evidências → sintética": datasets["name"].map(lambda name: scoreboard.get(name, {}).get(LABEL_SYNTHETIC)),
                    "evidências → real": datasets["name"].map(lambda name: scoreboard.get(name, {}).get(LABEL_REAL)),
                }
            )
        ),
        "## 2. O que o modelo aprendeu",
        "Pesos da regressão logística sobre atributos padronizados (divididos pelo desvio-padrão do treino). "
        "O sinal de cada peso é restrito à direção prevista pela teoria forense; peso 0 significa que os dados "
        "de treino não sustentaram aquele atributo na direção teórica.",
    ]
    weights = pd.DataFrame(
        {
            "atributo": [_feature_label(name) for name in payload["features"]],
            "direção teórica": [_direction_text(FEATURE_SPECS[name].direction) for name in payload["features"]],
            "peso aprendido": np.round(payload["coefficients"], 3),
        }
    ).sort_values("peso aprendido", key=np.abs, ascending=False)
    sections.append(_format_markdown_table(weights))
    sections.append(f"Intercepto: {payload['intercept']:.3f}.")

    sections.append("## 3. Perfil médio de cada base (média das janelas)")
    profile_table = references[list(FEATURE_NAMES)].astype(float).T.round(3)
    profile_table.index = [_feature_label(name) for name in profile_table.index]
    sections.append(_format_markdown_table(profile_table.reset_index().rename(columns={"index": "atributo"})))

    sections.append("## 4. Validação cruzada leave-one-dataset-out")
    sections.append(
        "O modelo é reajustado sem uma base inteira e precisa classificar essa base inédita. Com apenas duas "
        "bases por classe, cada rodada treina com **uma** base daquela classe, então o teste é severo: ele mede "
        "se o padrão de uma base basta para reconhecer a outra."
    )
    shown = validation.rename(
        columns={
            "base": "base retirada",
            "rotulo": "rótulo real",
            "prob_sintetica_media": "P(sintética)",
            "acuracia_janelas": "acerto por janela",
            "voto_centroide": "% janelas → centroide sintético",
            "previsto": "previsto",
            "acerto": "acertou",
        }
    ).drop(columns=["avaliavel"], errors="ignore")
    sections.append(_format_markdown_table(shown))
    hits = int(validation.get("acerto", pd.Series(dtype=bool)).fillna(False).sum())
    sections.append(
        f"Acerto leave-one-dataset-out: **{hits}/{len(validation)}**. Erros aqui indicam que uma base usa uma "
        "assinatura que a outra base da mesma classe não tem (ex.: um gerador com fórmulas determinísticas e outro "
        "com ruído gaussiano). Por isso o laudo de verificação não depende só do modelo: ele cruza o modelo com "
        "as evidências de base inteira e com o Protocolo v2."
    )
    target.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    return target


def _feature_table(result: VerificationResult) -> pd.DataFrame:
    table = result.classification["feature_table"].copy()
    table.insert(1, "nome", table["atributo"].map(_feature_label))
    table["direção teórica"] = table["atributo"].map(lambda name: _direction_text(FEATURE_SPECS[name].direction))
    return table


def _verdict_paragraph(result: VerificationResult) -> str:
    classification = result.classification
    agree, total = result.agreeing_lines
    low, high = classification["probability_interval"]
    return (
        f"**Veredito: {LABEL_TEXT[result.final_label]}** — P(sintética) = {classification['synthetic_probability']:.3f} "
        f"(faixa de 95% das janelas: {low:.3f}–{high:.3f}), confiança {classification['confidence']}. "
        f"{_pct(classification['synthetic_window_share'])} das {classification['window_count']} janelas de "
        f"{classification['window_size']} linhas foram classificadas como sintéticas. "
        f"{agree} de {total} linhas de evidência independentes concordam com o veredito."
    )


def _lines_of_evidence(result: VerificationResult) -> pd.DataFrame:
    classification = result.classification
    tally = result.evidence_tally
    rows = [
        {
            "linha de evidência": "1. Modelo aprendido (regressão logística)",
            "resultado": f"P(sintética) = {classification['synthetic_probability']:.3f}",
            "voto": LABEL_TEXT[classification["label"]],
        },
        {
            "linha de evidência": "2. Centroide mais próximo (não paramétrico)",
            "resultado": f"{_pct(classification['centroid_synthetic_share'])} das janelas mais perto das bases sintéticas",
            "voto": LABEL_TEXT[LABEL_SYNTHETIC if classification["centroid_synthetic_share"] >= 0.5 else LABEL_REAL],
        },
        {
            "linha de evidência": "3. Testes de base inteira",
            "resultado": f"{tally[LABEL_SYNTHETIC]} → sintética, {tally[LABEL_REAL]} → real, {tally['neutra']} neutras",
            "voto": LABEL_TEXT.get(result.evidence_label, "empate"),
        },
    ]
    if result.protocol is not None:
        summary = result.protocol.forensic_summary
        rows.append(
            {
                "linha de evidência": "4. Protocolo v2 (6 blocos)",
                "resultado": f"{summary['Alertas Fortes']} alertas fortes, {summary['Alertas Atenção']} de atenção",
                "voto": LABEL_TEXT.get(result.protocol_label, "inconclusivo (1–2 alertas fortes)"),
            }
        )
    return pd.DataFrame(rows)


def write_verification_report(result: VerificationResult, payload: dict[str, Any], output_path: str | Path) -> Path:
    """Escreve o laudo completo de verificação de uma base."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    classification = result.classification
    profile = result.profile
    features = _feature_table(result)
    type_counts = pd.Series(profile.column_types).value_counts()
    training_names = ", ".join(
        f"{item['name']} ({LABEL_TEXT[item['label']].split(' ')[0].lower()})" for item in payload["training_datasets"]
    )

    sections = [
        f"# Laudo de Verificação — {profile.name}",
        f"Arquivo: `{profile.path.name}` · N = {profile.row_count:,} linhas".replace(",", ".")
        + f" · {profile.trimmed.shape[1]} colunas ({', '.join(f'{count} {kind}' for kind, count in type_counts.items())})"
        f" · separador `{profile.separator}` · encoding `{profile.encoding}`.",
        "## 1. Veredito",
        _verdict_paragraph(result),
        _format_markdown_table(_lines_of_evidence(result)),
        f"Modelo treinado com: {training_names}.",
        "## 2. Por que o modelo decidiu assim",
        "Cada atributo é calculado em janelas contíguas e comparado com o perfil médio das bases de treino. "
        "A contribuição é `peso × valor padronizado`; valores positivos empurram para **sintética**, negativos "
        "para **real**. A soma das contribuições mais o intercepto "
        f"({classification['intercept']:.2f}) é o logit da probabilidade.",
    ]
    ranked = features.sort_values("contribuicao_logit", key=np.abs, ascending=False)
    sections.append(
        _format_markdown_table(
            pd.DataFrame(
                {
                    "atributo": ranked["nome"],
                    "valor na base": ranked["valor"].round(3),
                    "média reais": ranked["media_reais"].round(3),
                    "média sintéticas": ranked["media_sinteticas"].round(3),
                    "mais próximo de": ranked["mais_proximo_de"].map(_LEANS_TEXT),
                    "contribuição (logit)": ranked["contribuicao_logit"].round(3) + 0.0,
                    "fora da faixa do treino": ranked["fora_da_faixa_treino"].map({True: "sim", False: ""}),
                }
            )
        )
    )
    closer = features["mais_proximo_de"].value_counts()
    sections.append(
        f"Atributo a atributo, a base fica mais perto do perfil sintético em {closer.get(LABEL_SYNTHETIC, 0)} "
        f"e do perfil real em {closer.get(LABEL_REAL, 0)} dos {len(features)} atributos."
    )
    outside = features[features["fora_da_faixa_treino"]]
    if not outside.empty:
        sections.append(
            "Atributos fora da faixa vista no treino (extrapolação; leia com cautela): "
            + ", ".join(f"{row.nome} = {row.valor:.3f}" for row in outside.itertuples())
            + "."
        )

    sections.append("### Interpretação dos atributos mais influentes")
    for row in ranked.head(8).itertuples():
        spec = FEATURE_SPECS[row.atributo]
        reading = spec.synthetic_reading if row.contribuicao_logit > 0 else spec.real_reading
        sections.append(
            f"- **{spec.label}** ({spec.description}) — valor {row.valor:.3f} vs. reais {row.media_reais:.3f} / "
            f"sintéticas {row.media_sinteticas:.3f}. {reading}"
        )

    sections.append("## 3. Testes forenses na base inteira")
    sections.append(
        "Testes com todas as linhas, que apontam colunas e valores concretos. Cada um traz o lado para o qual pesa "
        "e uma explicação alternativa, porque nenhum achado isolado prova síntese."
    )
    for index, evidence in enumerate(result.evidences, start=1):
        sections.append(f"### 3.{index} {evidence.test} — pesa para: **{_LEANS_TEXT[evidence.leans]}**")
        sections.append(evidence.result)
        sections.append(f"*Explicação alternativa:* {evidence.alternative}")
        if evidence.details is not None and not evidence.details.empty:
            sections.append(_format_markdown_table(evidence.details.head(15)))

    sections.append("## 4. Protocolo v2 (auditoria por blocos)")
    if result.protocol is None:
        sections.append(f"Protocolo v2 {result.protocol_source}.")
    else:
        summary = result.protocol.forensic_summary
        sections.append(
            f"Executado com {result.protocol_source}. Veredito de triagem: **{summary['Veredito (triagem)']}** "
            f"({summary['Alertas Fortes']} fortes, {summary['Alertas Atenção']} de atenção)."
        )
        for finding in result.protocol.findings:
            if finding.severity in ("forte", "atencao"):
                sections.append(
                    f"- **[{finding.severity.upper()} · {finding.block}]** {finding.evidence}\n"
                    f"  - *Explicação alternativa:* {finding.alternative_explanation}"
                )
        consistency = result.protocol.tables.get("consistency_table")
        if isinstance(consistency, pd.DataFrame) and not consistency.empty:
            sections.append(_format_markdown_table(consistency))

    sections.append("## 5. Limites desta conclusão")
    sections.append(
        "- O modelo aprendeu com quatro bases (duas reais, duas sintéticas); a validação leave-one-dataset-out "
        "está no dossiê de treino e mostra que uma base isolada não cobre todos os tipos de gerador.\n"
        "- O veredito é forte quando as linhas de evidência independentes concordam; se discordarem, trate a base "
        "como inconclusiva e inspecione os testes da seção 3.\n"
        "- Um gerador sofisticado (cópulas, GANs, LLMs) pode imitar parte destes padrões; ausência de sinais "
        "sintéticos não prova autenticidade."
    )
    target.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    return target


def write_verification_dashboard(result: VerificationResult, output_path: str | Path) -> Path:
    """Painel em 3 quadros: contribuições, distribuição das janelas e perfil comparado."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    features = _feature_table(result).sort_values("contribuicao_logit")
    probabilities = result.classification["window_probabilities"]

    figure, axes = plt.subplots(1, 3, figsize=(19, 7.5), gridspec_kw={"width_ratios": [1.2, 0.8, 1.2]})
    colors = [_COLORS[LABEL_SYNTHETIC] if value > 0 else _COLORS[LABEL_REAL] for value in features["contribuicao_logit"]]
    axes[0].barh(features["nome"], features["contribuicao_logit"], color=colors)
    axes[0].axvline(0, color="black", linewidth=0.8)
    axes[0].set_title("Contribuição de cada atributo (logit)\nvermelho → sintética · azul → real")

    axes[1].hist(probabilities, bins=np.linspace(0, 1, 21), color=_COLORS[result.final_label], edgecolor="white")
    axes[1].axvline(0.5, color="black", linestyle="--", linewidth=1)
    axes[1].set_xlim(0, 1)
    axes[1].set_xlabel("P(sintética) por janela")
    axes[1].set_title(f"{len(probabilities)} janelas · média = {probabilities.mean():.3f}")

    ordered = features.sort_values("nome")
    positions = np.arange(len(ordered))
    span = ordered[["valor", "media_reais", "media_sinteticas"]].abs().max(axis=1).fillna(0).replace(0, 1)
    axes[2].scatter(ordered["media_reais"] / span, positions, color=_COLORS[LABEL_REAL], label="média reais", s=60)
    axes[2].scatter(ordered["media_sinteticas"] / span, positions, color=_COLORS[LABEL_SYNTHETIC], label="média sintéticas", s=60)
    axes[2].scatter(ordered["valor"] / span, positions, color="black", marker="D", label="base verificada", s=45)
    axes[2].set_yticks(positions, ordered["nome"])
    axes[2].set_title("Perfil comparado (escala relativa por atributo)")
    axes[2].legend(loc="lower right")

    figure.suptitle(
        f"{result.profile.name} — {LABEL_TEXT[result.final_label]} "
        f"(P = {result.classification['synthetic_probability']:.3f})",
        fontsize=15,
        fontweight="bold",
    )
    figure.tight_layout()
    figure.savefig(target, dpi=130)
    plt.close(figure)
    return target


def export_verification_bundle(
    result: VerificationResult, payload: dict[str, Any], output_dir: str | Path, prefix: str
) -> dict[str, Path]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    features_path = out / f"{prefix}_atributos.csv"
    _feature_table(result).to_csv(features_path, index=False, encoding="utf-8-sig", lineterminator="\n")
    return {
        "laudo_md": write_verification_report(result, payload, out / f"{prefix}_laudo.md"),
        "atributos_csv": features_path,
        "painel_png": write_verification_dashboard(result, out / f"{prefix}_painel.png"),
    }
