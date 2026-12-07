# Protocolo Estatístico Automatizado de Auditoria Comparativa (PEAC)

Este projeto implementa uma **metodologia estatística reprodutível de auditoria comparativa** para responder a uma pergunta central: **como estimar, com rigor estatístico e sem conhecer a fonte geradora, se uma base tabular de pesquisa/questionário apresenta indícios convergentes de geração sintética ou comportamento compatível com coleta real com pessoas?**

O protótipo foi operacionalizado e avaliado no **nicho de redes sociais e saúde mental**, seguindo um percurso metodológico explícito em três fases:
1. **Hipóteses estatísticas prévias (template):** antes da análise dos arquivos, os blocos de auditoria e suas justificativas estatísticas generalistas foram definidos em [`notebooks/Avaliações estatísticas - Projeto.md`](notebooks/Avaliações%20estatísticas%20-%20Projeto.md).
2. **Teste empírico e refinamento nas 4 referências do nicho:** o template foi aplicado a **quatro bases de origem comprovada** — **duas reais** (`smmh.csv` e `mental_health2425v8in.csv`) e **duas sintéticas** (`mental_health_social_media_dataset.csv` e `social_media_screentime_mental_health_2026.csv`) — em [`notebooks/`](notebooks/), verificando quais hipóteses se sustentaram na prática e refinando os limiares operacionais em [`protocolo/`](protocolo/).
3. **Aplicação pré-fixada (*a priori* em relação à base alvo):** as **6 regras heurísticas padronizadas** (pré-fixadas antes da auditoria formal do alvo, sem regras escritas para ele) são executadas de forma idêntica sobre as 4 referências e sobre a base alvo (`Social_media_impact_on_life.csv`), emitindo um **parecer graduado por convergência de evidências**.

> **Escopo de aplicação:** tecnicamente, a CLI executa sobre qualquer arquivo CSV; porém, **o método não é um detector universal nem "mágico"**. Para aplicar esta metodologia com validade a **outro domínio ou nicho** (ex.: finanças, sensores IoT, dados clínicos distintos), é necessário primeiro montar e auditar um conjunto de referência consolidado daquele nicho (no mínimo **2 bases reais e 2 sintéticas comprovadas**) para verificar se as hipóteses e os limiares fazem sentido naquela estrutura de dados.

---

## Das Hipóteses Iniciais do Template à Operacionalização nos Notebooks

Os 6 critérios do pacote [`protocolo/`](protocolo/) não surgiram "do zero" após abrir os 4 notebooks, nem são leis universais provadas antes dos dados: eles partem das **hipóteses prévias** do template [`notebooks/Avaliações estatísticas - Projeto.md`](notebooks/Avaliações%20estatísticas%20-%20Projeto.md), mantidas porque se mostraram informativas nas 4 bases de referência e complementadas por testes operacionais específicos:

| Critério do Protocolo (*A Priori* ao Alvo) | Hipótese prévia do template e o que os 4 notebooks mostraram | Como foi operacionalizado em [`protocolo/criterios.py`](protocolo/criterios.py) |
| --- | --- | --- |
| **1. Integridade e Mecanismo de Ausências** | *Hipótese:* padrões de preenchimento e repetição refletem o processo de coleta. Nas reais (`SMMH` e `UMD`), ausências estavam ligadas ao perfil ou a saltos do questionário; na `Screentime 2026`, havia 1,00% e 1,50% de vazios sem associação com nenhuma outra coluna. | Inventaria vazios/`N/A`/duplicatas e adiciona **teste de hipótese MCAR** (Mann-Whitney e $\chi^2$ com Bonferroni) + verificação de taxas exatamente múltiplas de 0,5% (quando $N \ge 1.000$). |
| **2. Distribuições, Uniformidade ($\chi^2$) e Lacunas** | *Hipótese:* distribuições revelam picos, lacunas e arredondamentos. Na `SMMH Real`, 12 de 13 ordinais rejeitaram uniformidade ($\chi^2$); na `Sintética Ref.`, surgiram **lacunas internas de 0%** (ex.: `sleep_hours = 7,5`) e uniformidade quase exata em `platform` ($H = 0{,}9999$). | Automatiza detecção de lacunas internas (0% cercado de massa válida), entropia de Shannon normalizada, teste $\chi^2$ de aderência à uniforme e busca de níveis raros ($< 1\%$). |
| **3. Concentração nos Extremos (`clip`)** | *Hipótese:* truncamento em limites gera salto local de frequência. O contraste $\Delta$ contra 5 vizinhos na resolução $\delta$ (já formalizado no template) separou decaimento gradual real (`PHQ-9`/`GAD-7` na UMD) de salto abrupto (`low_mood` no piso 0 da `Screentime 2026`, $\Delta = +17{,}76$ p.p.). | Calcula $\Delta_{\min}$ e $\Delta_{\max}$ em pontos percentuais na resolução $\delta$ inferida da coluna, combinado à razão entre a massa no limite e no vizinho imediato. |
| **4. Estrutura de Dependência Numérica** | *Hipótese:* associações quase determinísticas sugerem regra geradora ou variável derivada. Spearman ($r_s$) e o **teste bilateral por permutação ($B = 1.999$)** (ambos do template) identificaram $r_s = 0.999$ na `Sintética Ref.` frente a correlações moderadas nas reais (`0,17` a `0,52` na `SMMH`). | Calcula a matriz de Spearman, testa os 5 pares mais fortes por permutação ($B = 1.999$, semente fixa) e sinaliza colinearidade quase determinística ($|r_s| \ge 0{,}95$) ou cadeias simultâneas altas ($\ge 3$ pares com $|r_s| \ge 0{,}65$). |
| **5. Entrelaçamento Demográfico** | *Extensão operacional para surveys:* pesquisas reais apresentaram demografia e hábitos entrelaçados ($> 50\%$ dos pares categóricos associados, $V \approx 0{,}20$), enquanto `Screentime 2026` exibiu colunas quase independentes apesar de $N = 7.000$. | Testa todos os pares categóricos ($\chi^2$ + **$V$ de Cramér**) e mistos (Kruskal-Wallis + **$\varepsilon^2$**), diferenciando amostras entrelaçadas de sorteios independentes coluna a coluna. |
| **6. IDs Sequenciais e Derivações** | *Refinamento contra falso positivo:* o notebook da `UMD Real` mostrou que **bases reais também têm colunas derivadas deterministicamente** (soma de itens $\rightarrow$ escore `PHQ-9` $\rightarrow$ faixa de gravidade), enquanto `Screentime 2026` trouxe ID sequencial contínuo sem lacunas. | Colunas categóricas derivadas por faixa são registradas como achado **neutro** (exigindo checagem documental); apenas identificadores com incremento $\Delta\mathrm{ID} = 1$ sem lacunas pontuam como indício sintético. |

---

## Como o Protocolo Funciona (Sem Mágica: Regras Fixas + Linha de Base Comparativa)

Um ponto essencial para entender o funcionamento real do código: **as 4 bases de referência não treinam um modelo de *machine learning* nem recalculam limiares dinamicamente**. Tanto `cli.py referencias` quanto `cli.py avaliar` executam **exatamente o mesmo conjunto de 6 regras heurísticas fixas** definidas em [`protocolo/criterios.py`](protocolo/criterios.py). O papel das 4 referências na execução é formar uma **linha de base comparativa** do mesmo nicho para interpretar os números da base alvo lado a lado.

```text
  Etapa 1 — Linha de Base Comparativa (notebooks/*.ipynb + cli.py referencias)
     4 bases comprovadas do nicho (2 reais + 2 sintéticas)
     └─► Execução das 6 regras fixas (criterios.py) ──► Tabela e Painel de Referência

  Etapa 2 — Avaliação A Priori do Alvo (cli.py avaliar)
     Base alvo (Social_media_impact_on_life.csv ou outro CSV do mesmo nicho)
     └─► Mesmas 6 regras fixas + testes de hipóteses + comparação lado a lado com as 4 referências
     └─► Parecer Graduado por Convergência + Painel Visual Comparativo

  Etapa 3 — Verificações Exploratórias Post-Hoc (seção separada e opcional)
     Regras manuais em configs/posthoc_impact_on_life.json
     └─► Documentadas separadamente no laudo, SEM alterar o parecer a priori
```

### Regras Explícitas de Decisão por Critério (e Assimetria Estrutural)

Cada critério retorna um de três estados: **`Sintética`**, **`Real`** ou **`Neutra`**. Note uma **assimetria importante** do desenho: apenas os **Critérios 1, 2 e 5 são bidirecionais** (podem apontar tanto para `Sintética` quanto para `Real`); os **Critérios 3, 4 e 6 atuam como detectores assimétricos de anomalia** (só retornam `Sintética` ou `Neutra`, nunca `Real`):

| Critério | Tipo | Aponta para `Sintética` quando... | Aponta para `Real` quando... | Fica `Neutra` quando... |
| --- | --- | --- | --- | --- |
| **1. Ausências e MCAR** | Bidirecional | Todas as colunas com ausência ($\ge 5$ casos) são MCAR ($0$ associações após Bonferroni) **e** há taxa múltipla exata de $0{,}5\%$ ($N \ge 1.000$); **ou** há ausência baixa ($\le 5\%$) em MCAR puro e $0$ colunas dependentes do perfil. | Pelo menos $1$ coluna com ausência apresenta associação significativa ($p < 0{,}01/k$) com outra variável (perfil/salto). | Sem colunas com $\ge 5$ ausências testáveis (base completa) ou padrão sem conclusão. |
| **2. Distribuições e Lacunas** | Bidirecional | Há $\ge 1$ variável numérica com lacuna interna de $0\%$ (com $\ge 5\%$ de massa de cada lado e vizinhos $\ge 15$) **ou** $\ge 1$ categórica ($\ge 3$ níveis) quase uniforme ($H \ge 0{,}99$ e $\chi^2$ com $p \ge 0{,}05$). | Sem lacunas nem nominais uniformes, **e** $\ge 1$ categórica possui nível raro ($< 1\%$) **e** $\ge 60\%$ das categóricas rejeitam uniformidade ($p < 0{,}05$). | Sem lacunas nem uniformidade exata, mas também sem cauda rara ($< 1\%$) ou rejeição majoritária. |
| **3. Clipping nos Extremos** | Detector de anomalia | Em numérica com $\ge 12$ níveis e amplitude $\ge 5\delta$, existe piso/teto com ($\Delta \ge 3{,}0$ p.p. **e** razão extremo/vizinho $\ge 2{,}0\times$) **ou** (razão $\ge 5{,}0\times$ **e** massa no extremo $\ge 1\%$). | *Não pontua `Real`* (ausência de *clipping* não comprova origem real). | Nenhum extremo atinge os cortes acima ou não há variáveis elegíveis. |
| **4. Dependência Numérica** | Detector de anomalia | Existe $\ge 1$ par numérico com $\|r_s\| \ge 0{,}95$ (colinearidade quase determinística) **ou** $\ge 3$ pares distintos com $\|r_s\| \ge 0{,}65$ simultaneamente. | *Não pontua `Real`* (correlações moderadas ocorrem em ambos os tipos). | Menos de 2 numéricas elegíveis ou correlações abaixo dos cortes. |
| **5. Entrelaçamento Demográfico** | Bidirecional | Há $\ge 3$ pares `Cat×Cat`, **$< 25\%$** são associados ($p < 0{,}01$), mediana de $V$ de Cramér $< 0{,}05$ **e** $N \ge 1.000$. | Há $\ge 3$ pares `Cat×Cat`, **$\ge 50\%$** são associados ($p < 0{,}01$) **e** mediana de $V$ de Cramér $\ge 0{,}10$. | Menos de 3 pares categóricos, faixa intermediária ou $N < 1.000$ no ramo de independência. |
| **6. ID Sequencial e Derivações** | Detector de anomalia | Existe coluna identificadora com incremento contínuo $\Delta\mathrm{ID} = 1$ em $\ge 95\%$ das transições (sem lacunas). | *Não pontua `Real`* (ausência de ID sequencial não comprova origem real). | Sem ID sequencial perfeito (derivações categóricas por faixa ficam sempre em `Neutra`). |

### Regra do Parecer Graduado (*A Priori* ao Alvo)

O protocolo não calcula uma "probabilidade calibrada" a partir de apenas 4 bases de referência; ele consolida os 6 critérios em um **parecer graduado por convergência**:

- **Forte convergência de indícios sintéticos:** $\ge 3$ critérios apontam para `Sintética` e `0` apontam para `Real`.
- **Indícios moderados de geração sintética:** `2` critérios apontam para `Sintética` e `0` apontam para `Real` (exige convergência de ao menos dois critérios independentes).
- **Sinal sintético isolado (inconclusivo):** `1` critério aponta para `Sintética` e `0` para `Real` (um único sinal isolado não configura convergência e admite explicações legítimas de coleta ou exportação).
- **Compatível com coleta real (sem indícios fortes de síntese):** `0` critérios apontam para `Sintética` e $\ge 2$ apontam para `Real` (entre os 3 critérios bidirecionais; ausência de indícios sintéticos não prova autenticidade absoluta).
- **Inconclusivo / sinais mistos:** demais combinações (`0/0`, `0/1` ou conflito entre critérios).

---

## Atendimento aos Critérios de Avaliação do Projeto

| Critério da Disciplina | Como é atendido no projeto | Onde verificar |
| --- | --- | --- |
| **Distribuições de frequências** | Tabelas de frequências absolutas, relativas (%) e acumuladas para ordinais; histogramas, barras, entropia normalizada, detecção de lacunas internas (0%) e contraste no piso/teto ($\Delta$ de 5 vizinhos). | `notebooks/*.ipynb` (Blocos 2 e 4), `protocolo/dados.py`, `protocolo/criterios.py`, Seções 3.2 e 4.2–4.3 do laudo. |
| **Medidas de posição e variabilidade** | Cálculo completo de média ($\bar{x}$), desvio padrão amostral ($s$, `ddof=1`), mínimo, $Q_1$, mediana, $Q_3$, intervalo interquartil ($\mathrm{IIQ}$), máximo, assimetria, curtose e taxa de *outliers* ($1{,}5 \times \mathrm{IIQ}$). | `notebooks/*.ipynb` (Bloco 3), `protocolo/dados.py`, `outputs/*_metricas.csv`, Seção 3.1 do laudo. |
| **Teste de hipóteses** | 1) Teste MCAR (Mann-Whitney U e $\chi^2$ com correção de Bonferroni); 2) Teste $\chi^2$ de aderência à distribuição uniforme; 3) Teste bilateral por permutação de Spearman ($B = 1.999$, semente 42); 4) $\chi^2$ de independência e Kruskal-Wallis entre grupos. | `protocolo/criterios.py`, `notebooks/Auditoria_smmh_real.ipynb` (Bloco 6), Seções 4.1–4.7 do laudo. |
| **Probabilidade** | Proporções empíricas e condicionais, probabilidade exata ao acaso de taxas de ausência múltiplas de 0,5% (critério 1), níveis de significância $\alpha$ ajustados por Bonferroni e $p$-valores empíricos de permutação. | `protocolo/criterios.py`, `notebooks/Avaliações estatísticas - Projeto.md`, Seção 4.1 do laudo. |
| **Visualização de dados** | Painéis visuais de alta resolução comparando as 4 referências e posicionando a base alvo (mapa de dispersão, matriz dos 6 critérios, histograma da cauda de *clipping* e mapa de calor de Spearman), além dos gráficos individuais nos notebooks. | `outputs/referencias_4_bases_painel.png`, `outputs/avaliacao_Social_media_impact_on_life_painel.png`, `notebooks/*.ipynb`. |
| **Desafios e limitações** | Seção dedicada em todos os laudos e explicações alternativas obrigatórias para cada critério (ex.: $n=4$ referências é exploratório; efeito teto real vs. *clip*; derivações clínicas legítimas vs. vazamento; geradores sofisticados como cópulas/GANs/LLMs; separação *a priori* vs. *post-hoc*). | Seção 6 do laudo, blocos de interpretação nos notebooks, seção *Desafios e Limitações* abaixo. |
| **Inovação e criatividade** | Transforma a própria confiabilidade da base em um protocolo forense automatizado e independente de nomes de colunas, combinando auditoria comparativa reprodutível, testes não paramétricos e separação rigorosa entre triagem *a priori* e achados *post-hoc*. | Pacote `protocolo/` e `cli.py`. |

---

## Resultados Obtidos na Entrega

### 1. Comportamento nas 4 Bases de Referência

| Base | Origem Comprovada | N | Cols c/ Ausência Testável (MCAR) | Lacunas 0% / Nominais Unif. | Máx $\Delta$ Limite | Máx $\|r_s\|$ | % Cat×Cat Assoc. ($V$ med.) | ID Sequencial | Critérios (Sint / Real) | Parecer *A Priori* |
| --- | --- | ---: | --- | --- | ---: | ---: | --- | --- | :---: | --- |
| `smmh.csv` | Real | 481 | 1 (0 MCAR) | 0 / 0 | +0,21 p.p. | 0,665 | 53,3% (0,216) | Não | **0 / 3** | Compatível com coleta real |
| `mental_health2425v8in.csv` | Real | 579 | 8 (1 MCAR) | 0 / 0 | +2,00 p.p. | 0,474 | 58,1% (0,197) | Não | **0 / 3** | Compatível com coleta real |
| `mental_health_social_media_dataset.csv` | Sintética | 5.000 | 0 (0 MCAR) | **3 / 1** | +0,22 p.p. | **0,999** | 33,3% (0,028) | Não | **2 / 0** | Indícios moderados de síntese |
| `social_media_screentime_mental_health_2026.csv` | Sintética | 7.000 | 2 (**2 MCAR**) | 0 / 0 | **+17,76 p.p.** | 0,648 | **2,2%** (0,024) | `participant_id` | **4 / 0** | Forte convergência sintética |

### 2. Avaliação da Base Alvo (`Social_media_impact_on_life.csv`, N = 4.500)

- **Parecer *a priori*:** **Forte convergência de indícios sintéticos** — **5 de 6 critérios *a priori*** apontam para geração sintética e **0** apontam para coleta real:
  1. **Ausências e MCAR (Sintética):** ausências isoladas e baixas apenas em `Perceived_Stress_Score` (1,022%) e `Academic_Performance_GPA` (1,889%), com 0 associações às outras 14 colunas (MCAR puro).
  2. **Distribuições e Lacunas (Neutra):** sem lacunas internas ou nominais uniformes, embora nenhuma das 7 categóricas apresente níveis raros ($< 1\%$).
  3. **Clipping nos Extremos (Sintética):** 3 extremos com salto abrupto isolado — `Academic_Performance_GPA` no teto 4 (`8,00%` vs. `0,50%` em 3,99; $\Delta = +7{,}55$ p.p.; razão $15{,}4\times$), `Mental_Health_Index` no teto 98 ($\Delta = +5{,}34$ p.p.; $5{,}2\times$) e `Daily_Usage_Hours` no teto 14 ($1{,}22\%$ vs. $0{,}04\%$; $18{,}7\times$).
  4. **Dependência Numérica (Sintética):** 8 pares numéricos atingem simultaneamente $|r_s| \ge 0{,}65$ (máximo em `Daily_Usage_Hours × Mental_Health_Index`, $r_s = -0{,}796$, $p_{\text{perm}} = 0{,}0005$ com $B = 1.999$).
  5. **Entrelaçamento Demográfico (Sintética):** apenas `4,8%` dos 21 pares categóricos são associados ($p < 0{,}01$; mediana de $V$ de Cramér = `0,024`) apesar de $N = 4.500$.
  6. **ID Sequencial (Sintética):** `Student_ID` incrementa exatamente de 1 em 1 (`STU_2024000 → STU_2028499`) sem lacunas.
- **Achados Exploratórios (*Post-Hoc*, em seção separada):**
  - `Overall_Impact` é reconstruído em **99,31%** dos 4.369 registros completos pela combinação linear `0,35·(MHI/100) + 0,35·((40−PSS)/40) + 0,30·(GPA/4)` com cortes `[0,50; 0,667]`.
  - Há **82 casos (1,82%)** com `Academic_Level = High School` e `Age > 19` (compatível com sorteio independente sem restrição cruzada).

---

## Estrutura do Repositório

```text
Entrega-estatistica/
├── README.md                                  # Documentação principal do protocolo, critérios e artefatos
├── requirements.txt                           # Dependências Python (numpy, pandas, scipy, matplotlib)
├── cli.py                                     # Ponto de entrada com 2 subcomandos: `referencias` e `avaliar`
├── protocolo/                                 # Pacote Python enxuto com a lógica estatística do PEAC
│   ├── __init__.py                            # Exportações públicas do pacote
│   ├── dados.py                               # Leitura segura de CSV, inferência de tipos, qualidade e posição/dispersão
│   ├── criterios.py                           # Os 6 critérios a priori, testes de hipóteses e parecer graduado
│   ├── posthoc.py                             # Avaliador opcional de regras exploratórias manuais (isolado do parecer)
│   └── relatorio.py                           # Geração dos laudos .md, tabelas .csv e painéis visuais .png
├── configs/                                   # Arquivos JSON construídos MANUALMENTE para documentação do protocolo
│   ├── referencias.json                       # Declaração manual das 4 bases comprovadas (2 reais + 2 sintéticas)
│   └── posthoc_impact_on_life.json            # Regras exploratórias post-hoc opcionais da base alvo
├── dados/                                     # CSVs originais intactos + dados/README.md
├── notebooks/                                 # Análises individuais em Jupyter Notebook + fundamentação teórica
│   ├── Avaliações estatísticas - Projeto.md   # Definições matemáticas e justificativas dos 6 blocos de auditoria
│   ├── Auditoria_smmh_real.ipynb              # Auditoria da referência real 1 (smmh.csv)
│   ├── Auditoria_mental-health-BSOS_real.ipynb          # Auditoria da referência real 2 (UMD)
│   ├── Auditoria_mental-health-indicators_sintetico.ipynb # Auditoria da referência sintética 1
│   └── Auditoria_mental-health-2026-sintetico.ipynb     # Auditoria da referência sintética 2
└── outputs/                                   # Artefatos gerados automaticamente para relatório e apresentação
    ├── referencias_4_bases.md
    ├── referencias_4_bases_metricas.csv
    ├── referencias_4_bases_painel.png
    ├── avaliacao_Social_media_impact_on_life_laudo.md
    ├── avaliacao_Social_media_impact_on_life_metricas.csv
    └── avaliacao_Social_media_impact_on_life_painel.png
```

> **Papel dos arquivos manuais em `configs/`:** os dois arquivos JSON dentro de [`configs/`](configs/) foram **construídos manualmente** como documentação explícita do protocolo: [`referencias.json`](configs/referencias.json) registra quais são as 4 bases comprovadas em `dados/` (usadas como linha de base comparativa), e [`posthoc_impact_on_life.json`](configs/posthoc_impact_on_life.json) documenta as verificações exploratórias *post-hoc* da base alvo. **Eles não são exigidos para executar as 6 regras fixas:** tecnicamente, `python cli.py avaliar --csv outro_arquivo.csv --sem-posthoc` roda sobre qualquer CSV sem configuração manual — porém, fora do nicho de pesquisas em redes sociais e saúde mental, a interpretação válida exige auditar antes bases de referência consolidadas do mesmo nicho.

---

## Artefatos Gerados e Utilidade (`outputs/`)

| Arquivo gerado | Conteúdo e utilidade prática |
| --- | --- |
| [`outputs/referencias_4_bases.md`](outputs/referencias_4_bases.md) | Relatório técnico comparando as 2 bases reais e 2 sintéticas nos 6 critérios *a priori* e explicando a ligação com os notebooks. Útil para a seção de fundamentação do relatório escrito. |
| [`outputs/referencias_4_bases_metricas.csv`](outputs/referencias_4_bases_metricas.csv) | Planilha comparativa com todas as métricas resumidas das 4 referências para consulta rápida ou importação em tabelas. |
| [`outputs/referencias_4_bases_painel.png`](outputs/referencias_4_bases_painel.png) | Painel visual em 4 quadrantes (clipping $\Delta$, Spearman máximo, entrelaçamento categórico e matriz dos 6 critérios) pronto para slides da apresentação. |
| [`outputs/avaliacao_Social_media_impact_on_life_laudo.md`](outputs/avaliacao_Social_media_impact_on_life_laudo.md) | Laudo completo da base alvo: parecer *a priori*, ficha dos 6 critérios com explicações alternativas, tabela de posição/variabilidade, testes de hipóteses ($\chi^2$, MCAR, permutação), seção separada *post-hoc* e limitações. |
| [`outputs/avaliacao_Social_media_impact_on_life_metricas.csv`](outputs/avaliacao_Social_media_impact_on_life_metricas.csv) | Tabela exportada com média, desvio padrão, quartis, IIQ, assimetria, curtose e % de *outliers* de todas as variáveis numéricas do alvo. |
| [`outputs/avaliacao_Social_media_impact_on_life_painel.png`](outputs/avaliacao_Social_media_impact_on_life_painel.png) | Painel visual do alvo pronto para slides: posicionamento frente às 4 referências, matriz dos 6 critérios, gráfico de cauda no teto (`GPA = 4`) e mapa de calor de Spearman. |

---

## Como Executar e Validar o Projeto

### 1. Ambiente e execução do Protocolo via CLI

Requisitos: Python 3.10+ e as bibliotecas em [`requirements.txt`](requirements.txt).

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Etapa 1: gerar a matriz comparativa das 4 bases de referência
python cli.py referencias

# Etapa 2: avaliar a base alvo (usa configs/posthoc_impact_on_life.json na seção separada)
python cli.py avaliar

# Avaliar qualquer outra base CSV de forma puramente a priori (sem regras post-hoc)
python cli.py avaliar --csv caminho/para/outra_base.csv --sem-posthoc
```

### 2. Como testar e validar os resultados

Para validar o funcionamento completo do protocolo após qualquer alteração nos dados ou no código:

1. **Validar as referências:** execute `python cli.py referencias` e confira no terminal que as duas bases reais (`SMMH Real` e `UMD Real`) recebem `sint=0` com parecer compatível com coleta real, enquanto as duas sintéticas (`Sintética Ref.` e `Screentime 2026`) recebem `sint=2` e `sint=4` com `real=0`.
2. **Validar a independência do parecer *a priori*:** rode `python cli.py avaliar` e também `python cli.py avaliar --csv dados/Social_media_impact_on_life.csv --sem-posthoc --output /tmp/check_apriori`. Verifique que o **Parecer *a priori*** (`5 → sintética | 0 → real`) permanece idêntico com ou sem o bloco *post-hoc*.
3. **Conferir os artefatos visuais e tabulares:** inspecione os arquivos gerados em `outputs/` para confirmar a atualização das tabelas Markdown, CSVs e painéis PNG.

---

## Desafios e Limitações Metodológicas

1. **Escopo de nicho e dependência de referências prévias:** os limiares fixos em [`protocolo/criterios.py`](protocolo/criterios.py) foram operacionalizados para bases tabulares de **questionários/pesquisas** no nicho de redes sociais e saúde mental. Em outros domínios (ex.: séries financeiras, telemetria de sensores, experimentos randomizados balanceados), regras como esperar entrelaçamento categórico $\ge 50\%$ ou ausência dependente de perfil podem gerar falsos positivos ou negativos. Estender a metodologia a outro nicho exige auditar previamente um conjunto de referência consolidado daquele domínio (no mínimo 2 bases reais e 2 sintéticas).
2. **Amostra referencial ($n = 4$ bases) e consistência interna (*in-sample*):** embora os arquivos somem dezenas de milhares de linhas, há apenas duas referências reais e duas sintéticas independentes, e elas próprias participaram do refinamento dos limiares operacionais. Logo, a separação correta das 4 referências na tabela comparativa é uma **checagem de consistência interna**, não uma validação estatística externa (*out-of-sample*), e não permite calibrar probabilidades.
3. **Fator de confusão de tamanho amostral ($N$) e heterogeneidade de instrumentos:** nas 4 referências, as duas bases reais têm $N = 481$ e $579$, enquanto as duas sintéticas têm $N = 5.000$ e $7.000$. Como dois gatilhos sintéticos do código — taxa redonda de 0,5% (Critério 1) e independência global (Critério 5) — exigem $N \ge 1.000$, eles nem sequer poderiam disparar nas duas referências reais. Além disso, as bases variam de 15 a 118 colunas e misturam escalas Likert (1–5), escores clínicos (`PHQ-9`/`GAD-7`) e variáveis contínuas simuladas; comparações diretas de métricas como `Máx |r_s|` ou `Máx Δ` entre instrumentos distintos exigem leitura contextualizada.
4. **Assimetria dos critérios e explicações alternativas legítimas:** apenas os Critérios 1, 2 e 5 podem votar `Real`; os Critérios 3, 4 e 6 atuam como detectores assimétricos de anomalia (`Sintética` ou `Neutra`). Nenhum sinal isolado comprova síntese ou autenticidade — campos obrigatórios podem gerar 0% de vazios, escalas acadêmicas ou clínicas têm efeitos piso/teto reais (ex.: GPA 4,0), e exportações anonimizadas podem conter IDs sequenciais. Por isso, o parecer exige **convergência de múltiplos critérios independentes** (um único sinal sintético resulta em parecer inconclusivo).
5. **Limites com geradores avançados:** geradores baseados em cópulas estatísticas, redes adversárias (GANs) ou grandes modelos de linguagem (LLMs) podem preservar dependências entre variáveis demográficas e evitar *clipping* abrupto; por isso, ausência de sinais sintéticos não garante que os dados sejam reais.
6. **Risco de viés *post-hoc*:** regras formuladas após abrir o arquivo alvo (como a reconstrução de `Overall_Impact`) são úteis para documentar inconsistências internas, mas permanecem isoladas em seção separada e não alteram o parecer *a priori*.
