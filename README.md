# Auditor Estatístico de Bases Tabulares (Protocolo v2)

Motor Python modular e orientado a configuração JSON para auditoria estatística e forense de bases de dados tabulares, projetado para avaliar qualidade, distribuições, truncamentos (*clipping*), colinearidades determinísticas, plausibilidade demográfica e consistência interna — sempre acompanhando cada evidência com uma **explicação alternativa**.

O objetivo é responder, por triagem estatística, se uma base parece ter sido **gerada sinteticamente** ou se é **compatível com coleta real**. O resultado é um conjunto de evidências auditáveis, não uma prova: nenhum achado isolado confirma geração sintética e a ausência de achados não garante que a base seja real.

## Arquitetura do Projeto

```text
Entrega-estatistica/
├── cli.py                       # Interface de linha de comando (audit, batch, auto)
├── requirements.txt
├── .gitignore
├── auditor/
│   ├── schema.py                # Dataclasses tipadas e validador de configurações JSON
│   ├── loader.py                # Ingestão string-first (keep_default_na=False) e coerção segura
│   ├── checks.py                # Blocos 1 a 5 (Qualidade, Distribuições/Gaps/Entropia, Posição, Limites, Spearman)
│   ├── rules.py                 # Motor declarativo de regras do Bloco 6 (consistência interna e plausibilidade)
│   ├── forensics.py             # Síntese forense com explicações alternativas obrigatórias
│   ├── engine.py                # Orquestrador StatisticalAuditor + inferência automática build_auto_config
│   └── report.py                # Exportação de Quadro v2 CSV, Matriz Forense CSV, Relatório MD e Painel PNG
├── configs/                     # Especificações declarativas JSON das 5 bases do estudo
│   ├── 01_smmh.json
│   ├── 02_umd_real.json
│   ├── 03_sintetica_ref.json
│   ├── 04_screentime_2026.json
│   └── 05_impact_on_life.json
├── dados/                       # CSVs originais (ver dados/README.md)
├── tests/
│   └── test_auditor.py          # Suíte automatizada de testes unitários e de integração
└── outputs/                     # Artefatos gerados pela CLI
```

## Blocos do Protocolo v2

1. **Bloco 1 — Qualidade, Ausências e Repetição:** inventário literal de `""` vs `N/A` em todas as colunas, taxa de inválidos, duplicatas integrais, taxa de repetição de perfil substantivo (excluindo IDs) e teste qui-quadrado de viés de ausência frente à variável-desfecho.
2. **Bloco 2 — Distribuições, Uniformidade e Lacunas (*Gaps*):** frequências exatas/histogramas, entropia de Shannon normalizada (0–1) e detector de classes internas com 0% cercadas por ≥ 2% de massa em cada lado.
3. **Bloco 3 — Posição, Dispersão e Outliers:** quartis (ordinais preservados), média, desvio padrão amostral, IQR e taxa de outliers ($1,5 \times \text{IQR}$).
4. **Bloco 4 — Limites e Contraste (*Clipping*):** distinção explícita entre extremos declarados vs observados e contraste $\Delta$ em pontos percentuais frente à média dos 5 vizinhos na resolução (`step`) da variável.
5. **Bloco 5 — Associações (Spearman):** correlação de postos com empates, detecção de colinearidade quase determinística ($|\rho| \ge 0,95$) e verificação de inversão de sinal clínico esperado.
6. **Bloco 6 — Consistência Interna Declarativa:** motor JSON para regras `sum_equals`, `cut_equals`, `linear_formula`, `group_ratio`, `linear_composite_cut`, `physical_sum_max` e `condition_violation`.
7. **Síntese Forense & Comparativo Inter-Bases:** consolidação em Quadro v2, Matriz Forense Executiva (com veredito de triagem), Achados com Explicações Alternativas, Relatório Markdown e Painel Visual em 4 quadrantes.

## Dados

Os cinco CSVs do estudo estão em `dados/` e são lidos como vieram, sem limpeza
prévia. A descrição de cada arquivo está em [`dados/README.md`](dados/README.md).
O motor localiza o CSV, nesta ordem: caminho absoluto/relativo informado, pasta
`--data-dir`, pasta `dados/` do repositório e diretório atual.

## Como Executar

Requisitos: Python 3.10+ e as bibliotecas de `requirements.txt`.

```bash
# 0. Ambiente virtual (opcional, recomendado)
python -m venv venv
# Windows: venv\Scripts\activate
# Linux/macOS: source venv/bin/activate
pip install -r requirements.txt

# 1. Rodar a auditoria consolidada nas 5 bases
python cli.py batch --configs-dir configs --data-dir dados --output outputs

# 2. Auditar uma única base configurada
python cli.py audit --config configs/04_screentime_2026.json --data-dir dados --output outputs

# 3. Auditar qualquer CSV inédito sem precisar criar JSON manualmente
python cli.py auto --csv caminho/para/novo_arquivo.csv --name "Base Inédita" --output outputs

# 4. Executar a suíte de testes automatizados
python -m unittest discover -s tests -v
```

O comando `batch` também funciona sem `--data-dir` quando executado na raiz do
repositório, pois `dados/` é um dos diretórios procurados. Se um CSV estiver
ausente, o lote continua as demais bases, informa a falha e termina com código
de saída diferente de zero.

## Saídas Geradas

Para cada execução são produzidos, em `outputs/`:

| Arquivo | Conteúdo |
| --- | --- |
| `*_quadro_v2.csv` | Todas as métricas dos Blocos 1–6, uma linha por métrica |
| `*_matriz_forense.csv` | Uma linha por base, com resumo executivo e veredito de triagem |
| `*_achados_forenses.csv` | Evidências com severidade e explicação alternativa |
| `*_relatorio.md` | Relatório técnico legível, com tabelas e interpretação |
| `*_painel_forense.png` | Painel visual em 4 quadrantes |

### Como ler o veredito

O campo **Veredito (triagem)** resume a contagem de alertas fortes:

- **≥ 3 alertas fortes:** indício forte de geração sintética ou de estrutura
  artificial; revisar cada achado e sua explicação alternativa.
- **1–2 alertas fortes:** indício moderado; a base exige inspeção manual.
- **0 alertas fortes:** sem indícios fortes sob os critérios auditados
  (compatível com dados reais, mas não prova de autenticidade).

As regras do Bloco 6 são declarativas e específicas de cada base. Quando elas
codificam uma fórmula conhecida do gerador, o achado é forte por construção;
os Blocos 1–5 permanecem genéricos e são a evidência mais transferível para
bases novas.

### Resultado de referência (execução atual)

| Base | N | Alertas fortes | Veredito |
| --- | ---: | ---: | --- |
| SMMH Real (Kaggle) | 481 | 0 | Sem indícios fortes — compatível com dados reais |
| UMD Real (Acadêmica) | 579 | 0 | Sem indícios fortes — compatível com dados reais |
| Sintética Ref. (Kaggle) | 5.000 | 6 | Indício forte de base sintética |
| Screentime 2026 | 7.000 | 4 | Indício forte de base sintética |
| Impact on Life | 4.500 | 3 | Indício forte de base sintética |

Esse resultado é reproduzido por `python cli.py batch --output outputs` e está
em `outputs/consolidado_5_bases_matriz_forense.csv`.

## Limitações

- O auditor é uma **triagem heurística**, não um classificador probabilístico.
  Não há estimativa calibrada de probabilidade de a base ser sintética; isso
  exigiria um conjunto maior de bases rotuladas e validação externa.
- A sensibilidade depende do tamanho da amostra. As bases reais deste estudo
  têm 481 e 579 registros, enquanto as sintéticas têm 4.500–7.000; parte da
  diferença de alertas reflete poder estatístico, não apenas origem.
- As regras do Bloco 6 foram escritas com conhecimento das fórmulas de algumas
  bases. Para uma base inédita, use o modo `auto` e trate os achados dos Blocos
  1–5 como a evidência principal.
- Limiares como `|ρ| ≥ 0,95`, contraste `≥ 3 p.p.` e entropia `≥ 0,99` são
  escolhas de projeto. Eles separam bem as cinco bases atuais, mas precisam ser
  revalidados em outros contextos.
- Ausência de alertas não prova autenticidade: um gerador sintético bem
  calibrado pode imitar todos os padrões auditados.

