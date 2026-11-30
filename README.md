# Verificador Universal de Bases Tabulares: Real × Sintética

Este projeto aprende, a partir de **duas bases reais e duas bases sintéticas**, que
padrões estatísticos separam dados coletados de pessoas de dados produzidos por um
gerador. Depois usa esse aprendizado para classificar uma base nova como
**VERDADEIRA (coleta real)** ou **FALSA (sintética)** e gera um laudo com a análise
completa.

O verificador não depende dos nomes das colunas nem de configuração por base: ele
lê qualquer CSV (detecta o separador e o encoding), deduz o tipo de cada coluna e
calcula atributos forenses genéricos. Funciona, portanto, com qualquer base de
respostas ou registros desse tipo (questionários, pesquisas, cadastros).

## Bases do estudo

| Arquivo | N | Papel |
| --- | ---: | --- |
| `smmh.csv` | 481 | Treino — **verdadeira** (coleta real) |
| `mental_health2425v8in.csv` | 579 | Treino — **verdadeira** (coleta real) |
| `mental_health_social_media_dataset.csv` | 5.000 | Treino — **falsa** (sintética) |
| `social_media_screentime_mental_health_2026.csv` | 7.000 | Treino — **falsa** (sintética) |
| `Social_media_impact_on_life.csv` | 4.500 | **Alvo** — a classificar; não participa do treino |

Os rótulos ficam em [`configs/treino/manifesto.json`](configs/treino/manifesto.json).
A base alvo é mantida fora do treino para que a classificação seja honesta: o
verificador nunca viu `Social_media_impact_on_life.csv` durante o aprendizado.

## Resultado da entrega

A base a analisar, `Social_media_impact_on_life.csv` (4.500 linhas, 16 colunas), foi
classificada como **FALSA (sintética)**:

| Linha de evidência | Resultado | Voto |
| --- | --- | --- |
| 1. Modelo aprendido (regressão logística) | P(sintética) = 0,999 (faixa de 95% das janelas: 0,998–0,999) | Sintética |
| 2. Centroide mais próximo (não paramétrico) | 100% das 120 janelas mais perto das bases sintéticas | Sintética |
| 3. Testes forenses na base inteira | 6 evidências → sintética, 0 → real, 2 neutras | Sintética |
| 4. Protocolo v2 (6 blocos) | 3 alertas fortes, 2 de atenção | Sintética |

As quatro linhas de evidência concordam. Principais achados, todos detalhados no laudo:

- **Vazios injetados e sem padrão:** só `Perceived_Stress_Score` (1,02%) e
  `Academic_Performance_GPA` (1,89%) têm vazios, e a ausência não se associa a
  nenhuma das outras 14 colunas (MCAR puro).
- **Identificador de gerador:** `Student_ID` vai de `STU_2024000` a `STU_2028499`, de
  1 em 1, sem lacuna.
- **Colunas sorteadas de forma independente:** apenas 4,8% dos 21 pares de colunas
  categóricas são associados, e 23,2% dos 56 pares numérica × categórica (p-valores
  com distribuição uniforme: KS p = 0,002 e 0,004). Idade, nível acadêmico, gênero e
  plataforma não se relacionam entre si.
- **Metade das colunas numéricas é fracionária:** as 4 colunas de horas/notas são
  floats contínuos, enquanto as 4 escalas de resposta são inteiras. Respostas humanas
  em formulário não vêm nessa mistura.
- **Truncamento (`clip`):** há picos isolados nos limites: `Daily_Usage_Hours = 14`
  (1,22% contra 0,04% no vizinho), `Mental_Health_Index = 98` (7,24%) e
  `Academic_Performance_GPA = 4,0` (8,00%).
- **Correlações fortes e simultâneas:** 5 pares com |ρ| ≥ 0,65 (máximo 0,796 entre
  `Daily_Usage_Hours` e `Mental_Health_Index`), padrão de gerador em cadeia com
  ruído baixo.
- **Vazamento de alvo:** o Protocolo v2 reconstrói `Overall_Impact` em 99,31% dos
  casos pela fórmula `0,35·MHI/100 + 0,35·(40−PSS)/40 + 0,30·GPA/4`. O rótulo é uma
  conta das próprias variáveis preditoras.
- **Neutras:** só 2 de 7 colunas numéricas têm formato gaussiano e nenhuma das 7
  categóricas tem nível raro. A força da conclusão vem dos testes acima, não desses.

Artefatos: [`outputs/verificacao_Social_media_impact_on_life_laudo.md`](outputs/verificacao_Social_media_impact_on_life_laudo.md)
(laudo completo), `..._painel.png` (painel visual) e `..._atributos.csv`
(decomposição atributo a atributo).

## Como funciona

```text
           ┌───────────────────────── treino ─────────────────────────┐
 4 CSVs    │ janelas contíguas de 300 linhas → 17 atributos universais │
 rotulados │ → regressão logística com sinais restritos + centroides   │──► modelo/verificador.json
           │ → validação leave-one-dataset-out                         │
           └───────────────────────────────────────────────────────────┘
           ┌──────────────────────── verificação ──────────────────────┐
 CSV novo  │ 120 janelas → P(sintética) por janela → média e faixa     │
           │ + testes forenses na base inteira (colunas concretas)     │──► laudo .md + painel .png
           │ + Protocolo v2 (config declarada ou inferida)             │
           └───────────────────────────────────────────────────────────┘
```

1. **Janelas de tamanho fixo.** Cada base é fatiada em janelas contíguas de 300
   linhas, e cada janela vira um vetor de atributos. Assim, bases de 481 e de
   7.000 linhas são comparadas com o mesmo poder estatístico, sem o viés de tamanho
   amostral que afetava a versão anterior, e a ordem original das linhas é
   preservada.
2. **Atributos universais** (`auditor/universal.py`): cada um tem uma direção
   teórica, ou seja, se valores altos sugerem síntese ou coleta real.

   | Atributo | Direção | O que captura |
   | --- | --- | --- |
   | Ausência pontual | ↑ sintética | Poucas colunas com 0–5% de vazios (injeção de NaN) |
   | Ausência estruturada | ↑ real | Colunas com > 20% de vazios (perguntas condicionais) |
   | Colunas decimais | ↑ sintética | Floats contínuos em vez de respostas inteiras |
   | Forma gaussiana | ↑ sintética | Assimetria e curtose ≈ 0 |
   | Empilhamento nos extremos | ↑ sintética | Pico isolado no mínimo/máximo (`clip`) |
   | Uniformidade categórica | ↑ sintética | Entropia alta (sorteio equilibrado) |
   | Categorias raras | ↑ real | Cauda longa de respostas |
   | Variantes de grafia | ↑ real | `"Non-binary"` / `"Non binary "` / `"NB"` |
   | Respostas múltiplas | ↑ real | Listas do tipo `"Facebook, Instagram"` |
   | Pares independentes | ↑ sintética | Correlações ≈ 0 entre colunas numéricas |
   | Colinearidade máxima | ↑ sintética | Relação quase determinística entre colunas |
   | Dependência da ordem | ↑ real | Autocorrelação na ordem do arquivo (ondas de coleta) |
   | Uniformidade discreta | ↑ sintética | Frequências iguais em escalas discretas (`randint`) |
   | Identificador sequencial | ↑ sintética | ID incrementando de 1 em 1 |
   | Associação categórica | ↑ real | Pares de categóricas associados (qui-quadrado) |
   | Arredondamento humano · Correlação mediana | descritivo | Mostrados no laudo, sem peso no modelo |

3. **Aprendizado** (`auditor/learner.py`). A regressão logística aprende os pesos
   dos dados, mas cada peso só pode apontar na direção teórica. Com apenas 4 bases,
   isso evita que o modelo aprenda coincidências (por exemplo, "dependência da ordem
   indica síntese" só porque uma das bases sintéticas tem essa característica).
   Atributos de presença (marcadores) são centrados em zero, então a falta de um
   artefato não conta como evidência para o outro lado. As bases pesam igualmente,
   e as classes também. O modelo é salvo em JSON legível, sem pickle.
4. **Testes na base inteira** (`auditor/evidence.py`): taxas de ausência "redondas",
   teste MCAR (Mann-Whitney/qui-quadrado com Bonferroni), identificador sequencial,
   clipping, formato das distribuições, equilíbrio categórico, estrutura de
   correlações, colunas derivadas deterministicamente e independência
   categórica × categórica e numérica × categórica (com KS dos p-valores contra
   U(0,1)). Cada teste indica para que lado pesa e traz uma explicação alternativa.
5. **Protocolo v2** (`auditor/checks.py`, `rules.py`, `forensics.py`): a auditoria em
   6 blocos da versão anterior continua disponível. Se houver um JSON em `configs/`
   para o mesmo arquivo, o verificador o usa (com as regras de consistência daquela
   base). Caso contrário, infere a configuração automaticamente.

## O que o modelo aprendeu

Pesos aprendidos com as 4 bases (atributos padronizados), extraídos de `outputs/treino_dossie.md`:

| Atributo | Peso | | Atributo | Peso |
| --- | ---: | --- | --- | ---: |
| Colinearidade máxima | +0,59 | | Associação categórica | −0,45 |
| Colunas decimais | +0,55 | | Variantes de grafia | −0,36 |
| Uniformidade categórica | +0,28 | | Respostas múltiplas | −0,36 |
| Identificador sequencial | +0,15 | | Ausência estruturada | −0,36 |
| Empilhamento nos extremos | +0,15 | | Categorias raras | −0,07 |
| Forma gaussiana | +0,15 | | | |
| Ausência pontual | +0,09 | | | |

**Validação leave-one-dataset-out:** o modelo é reajustado sem uma base inteira e
precisa classificar essa base inédita. Resultado: **3 de 4 bases**.

| Base retirada | Rótulo | P(sintética) | Previsto |
| --- | --- | ---: | --- |
| SMMH Real (Kaggle) | real | 0,429 | real ✔ |
| UMD Real (Acadêmica) | real | 0,366 | real ✔ |
| Sintética Ref. (Kaggle) | sintética | 0,138 | real ✘ |
| Screentime 2026 | sintética | 0,985 | sintética ✔ |

O erro é informativo. A Sintética Ref. foi gerada por fórmulas determinísticas (ρ ≈ 0,999
entre tela, sono e atividade física), enquanto a Screentime 2026 usa ruído gaussiano,
IDs sequenciais e colunas independentes. Treinando só com uma delas, o modelo não
reconhece a outra família de gerador. Por isso o veredito final cruza quatro linhas de
evidência em vez de depender só do modelo, e é por isso também que adicionar mais bases
rotuladas ao manifesto melhora o verificador diretamente.

## Como executar

Requisitos: Python 3.10+ e as bibliotecas de `requirements.txt`.

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate   |   Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 1. Treinar o verificador com as 4 bases rotuladas (gera modelo/verificador.json e outputs/treino_dossie.md)
python cli.py treinar

# 2. Verificar a base da entrega (ou qualquer outro CSV)
python cli.py verificar --csv dados/Social_media_impact_on_life.csv --name "Impact on Life (alvo)"
python cli.py verificar --csv caminho/para/qualquer_base.csv

# 3. (Opcional) Auditoria comparativa das 5 bases pelo Protocolo v2
python cli.py batch

# 4. Testes automatizados
python -m unittest discover -s tests -v
```

O modelo treinado já vem versionado em `modelo/verificador.json`. Se ele não existir,
`verificar` treina automaticamente antes de classificar. Para ensinar o verificador
com outras bases, adicione entradas em `configs/treino/manifesto.json`
(`"label": "real"` ou `"sintetica"`) e rode `treinar` de novo.

Saída do `verificar`, em `outputs/`:

| Arquivo | Conteúdo |
| --- | --- |
| `verificacao_<base>_laudo.md` | Veredito, linhas de evidência, decomposição do modelo, testes forenses, Protocolo v2 e limites |
| `verificacao_<base>_painel.png` | Contribuição de cada atributo, distribuição de P(sintética) nas janelas e perfil comparado |
| `verificacao_<base>_atributos.csv` | Valor de cada atributo na base, médias de referência, peso e contribuição |

## Estrutura do repositório

```text
Entrega-estatistica/
├── cli.py                        # treinar · verificar · audit · batch · auto
├── requirements.txt
├── auditor/
│   ├── universal.py              # Leitura universal de CSV, tipos de coluna e 17 atributos por janela
│   ├── learner.py                # Janelas, regressão logística com sinais restritos, centroides, LODO, modelo JSON
│   ├── evidence.py               # Testes forenses na base inteira, com explicação alternativa
│   ├── verifier.py               # Combina modelo + evidências + Protocolo v2 no veredito
│   ├── verdict_report.py         # Dossiê de treino, laudo Markdown e painel PNG
│   ├── engine.py, checks.py, rules.py, forensics.py, loader.py, schema.py, report.py  # Protocolo v2
├── configs/
│   ├── treino/manifesto.json     # As 4 bases rotuladas usadas no aprendizado
│   └── 01_…05_*.json             # Configurações declarativas do Protocolo v2
├── modelo/verificador.json       # Modelo treinado (pesos, padronização, perfis de referência, validação)
├── dados/                        # CSVs originais (ver dados/README.md)
├── tests/                        # test_auditor.py (Protocolo v2) · test_verificador.py (verificador)
└── outputs/                      # Laudos, dossiê de treino e artefatos do Protocolo v2
```

## Limitações

- **Poucas bases rotuladas.** Duas bases por classe não cobrem todas as famílias de
  gerador nem todos os tipos de coleta real. A validação leave-one-dataset-out (3/4)
  mostra esse limite. Por isso o veredito só deve ser considerado forte quando as
  linhas de evidência independentes concordam, como no caso da base alvo.
- **Extrapolação.** Na base alvo, três atributos ficaram além da faixa vista no
  treino: colunas decimais (0,50), ausência pontual (0,131) e empilhamento nos
  extremos (2,28). Eles ultrapassam até as bases sintéticas, na direção sintética. O
  laudo sinaliza esses casos.
- **Probabilidade não calibrada.** P(sintética) ordena bem as bases, mas não é uma
  frequência calibrada. Calibrá-la exigiria muito mais bases rotuladas.
- **Geradores sofisticados.** Cópulas, GANs ou LLMs podem imitar associações e
  ruído humano. A ausência de sinais sintéticos não prova autenticidade.
- **Regras do Protocolo v2.** As regras de consistência dos JSONs em `configs/`
  foram escritas conhecendo as bases. O modelo e os testes de base inteira não
  dependem delas.
