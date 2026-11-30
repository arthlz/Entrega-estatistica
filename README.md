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

## Resultado da entrega

A base anexada, `social_media_screentime_mental_health_2026.csv` (7.000 linhas,
25 colunas), foi classificada como **FALSA (sintética)**:

| Linha de evidência | Resultado | Voto |
| --- | --- | --- |
| 1. Modelo aprendido (regressão logística) | P(sintética) = 0,968 (faixa de 95% das janelas: 0,958–0,977) | Sintética |
| 2. Centroide mais próximo (não paramétrico) | 100% das 120 janelas mais perto das bases sintéticas | Sintética |
| 3. Testes forenses na base inteira | 9 evidências → sintética, 0 → real, 1 neutra | Sintética |
| 4. Protocolo v2 (6 blocos) | 4 alertas fortes, 1 de atenção | Sintética |

As quatro linhas de evidência concordam. Principais achados, todos detalhados no laudo:

- **Ausência injetada:** só `gender` (exatamente 1,00%) e `avg_sleep_hours`
  (exatamente 1,50%) têm vazios. As duas taxas são múltiplos exatos de 0,5%
  (chance ≈ 8·10⁻⁴ ao acaso), e a ausência não se associa a nenhuma das outras 23
  colunas (MCAR puro).
- **Identificador de gerador:** `participant_id` vai de `P300000` a `P306999`, de 1 em 1, sem nenhuma lacuna.
- **Sorteio coluna a coluna:** só 2,2% dos 45 pares de colunas categóricas são
  associados com N = 7.000, e os p-valores seguem uma distribuição uniforme, como
  acontece quando nada se relaciona. Idade × região, ocupação × região e gênero ×
  propósito não mostram relação nenhuma. Por isso aparecem 221 pessoas com menos
  de 16 anos e emprego em tempo integral, e 212 aposentados com menos de 45 anos.
- **Distribuições de `np.random.normal`:** 9 de 14 colunas numéricas têm assimetria
  e curtose ≈ 0 (`avg_sleep_hours`: −0,05 / −0,07).
- **Truncamento (`clip`):** há picos isolados nos limites: `age = 13` (6,27% contra
  1,27% no vizinho) e `low_mood_score = 0` (26,3% contra 7,9%).
- **Categorias equilibradas demais:** a entropia normalizada média é 0,87 (acima de
  todas as bases de treino) e nenhuma das 10 colunas categóricas tem um nível com
  menos de 1% das respostas.
- **Neutra:** `wellbeing_band` é uma função exata de `anxiety_score` e
  `low_mood_score`. Escalas clínicas reais também fazem isso, então esse achado não
  pesa para nenhum lado.

Artefatos: [`outputs/verificacao_social_media_screentime_mental_health_2026_laudo.md`](outputs/verificacao_social_media_screentime_mental_health_2026_laudo.md)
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
| Colinearidade máxima | +0,68 | | Associação categórica | −0,48 |
| Uniformidade categórica | +0,36 | | Variantes de grafia | −0,40 |
| Colunas decimais | +0,27 | | Respostas múltiplas | −0,40 |
| Empilhamento nos extremos | +0,16 | | Ausência estruturada | −0,36 |
| Identificador sequencial | +0,13 | | Categorias raras | −0,05 |
| Forma gaussiana | +0,11 | | | |
| Ausência pontual | +0,09 | | | |

**Validação leave-one-dataset-out:** o modelo é reajustado sem uma base inteira e
precisa classificar essa base inédita. Resultado: **3 de 4 bases**.

| Base retirada | Rótulo | P(sintética) | Previsto |
| --- | --- | ---: | --- |
| SMMH Real (Kaggle) | real | 0,494 | real ✔ |
| UMD Real (Acadêmica) | real | 0,283 | real ✔ |
| Sintética Ref. (Kaggle) | sintética | 0,133 | real ✘ |
| Impact on Life | sintética | 1,000 | sintética ✔ |

O erro é informativo. A Sintética Ref. foi gerada por fórmulas determinísticas (ρ ≈ 0,999
entre tela, sono e atividade física), enquanto a Impact on Life usa ruído gaussiano
com NaN injetado. Treinando só com uma delas, o modelo não reconhece a outra família
de gerador. Por isso o veredito final cruza quatro linhas de evidência em vez de
depender só do modelo, e é por isso também que adicionar mais bases rotuladas ao
manifesto melhora o verificador diretamente.

## Como executar

Requisitos: Python 3.10+ e as bibliotecas de `requirements.txt`.

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate   |   Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 1. Treinar o verificador com as 4 bases rotuladas (gera modelo/verificador.json e outputs/treino_dossie.md)
python cli.py treinar

# 2. Verificar a base da entrega (ou qualquer outro CSV)
python cli.py verificar --csv dados/social_media_screentime_mental_health_2026.csv --name "Screentime 2026"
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
  linhas de evidência independentes concordam, como no caso da base entregue.
- **Extrapolação.** Na base entregue, três atributos ficaram além da faixa vista no
  treino: forma gaussiana, uniformidade categórica e categorias raras. Eles
  ultrapassam até as bases sintéticas, na direção sintética. O laudo sinaliza
  esses casos.
- **Probabilidade não calibrada.** P(sintética) ordena bem as bases, mas não é uma
  frequência calibrada. Calibrá-la exigiria muito mais bases rotuladas.
- **Geradores sofisticados.** Cópulas, GANs ou LLMs podem imitar associações e
  ruído humano. A ausência de sinais sintéticos não prova autenticidade.
- **Regras do Protocolo v2.** As regras de consistência dos JSONs em `configs/`
  foram escritas conhecendo as bases. O modelo e os testes de base inteira não
  dependem delas.
