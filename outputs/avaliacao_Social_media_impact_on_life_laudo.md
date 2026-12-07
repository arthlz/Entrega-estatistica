# Laudo do Protocolo Estatístico (PEAC) — Impact on Life (alvo)

Arquivo analisado: `Social_media_impact_on_life.csv` · **N = 4.500 registros** · 16 colunas (8 numéricas, 7 categóricas, 1 identificador) · separador `,` · encoding `utf-8-sig`.

## 1. Parecer Graduado (*A Priori*)

**Parecer:** Forte convergência de indícios sintéticos

5 de 6 critérios a priori apontam para geração sintética e nenhum aponta para coleta real.

> *Nota metodológica:* Este parecer resulta **exclusivamente** da aplicação automática dos 6 critérios pré-fixados antes da auditoria formal da base alvo (*a priori* em relação ao alvo — originados das hipóteses do template inicial e refinados operacionalmente nas 4 referências do mesmo nicho), sem regras específicas escritas após inspeção da base alvo.

### Ficha Síntese dos 6 Critérios *A Priori*

| Critério | Ferramenta Estatística | Indício | Evidência Observada |
| --- | --- | --- | --- |
| 1. Integridade e Mecanismo de Ausências | Inventário literal, taxa múltipla de 0,5% e teste MCAR (Mann-Whitney / χ² com Bonferroni) | Sintética | Ausências baixas (≤ 5%) concentradas em 2 coluna(s) sob padrão MCAR puro (0 associações com as demais colunas). |
| 2. Distribuições, Uniformidade (χ²) e Lacunas | Histogramas (lacunas 0%), entropia de Shannon normalizada e teste χ² de aderência à uniforme | Neutra | 0 lacunas internas; 0 categórica(s) uniforme(s); 0 categórica(s) com níveis < 1%. |
| 3. Concentração Artificial nos Extremos (Clipping) | Contraste Δ contra 5 vizinhos na resolução δ (Δ_min / Δ_max) + razão extremo/vizinho | Sintética | 3 extremo(s) com pico isolado compatível com clip(); destaque em 'Academic_Performance_GPA' (teto = 4): 8.0% no limite vs. 0.5% no vizinho (Δ = +7.55 p.p., razão = 15.4×). |
| 4. Estrutura de Dependência Numérica | Correlação de Spearman (r_s) + teste bilateral por permutação (B = 1999) | Sintética | 8 pares distintos atingem \|r_s\| ≥ 0,65 simultaneamente (máximo: Daily_Usage_Hours × Mental_Health_Index, \|r_s\| = 0.796; mediana \|r_s\| = 0.536). |
| 5. Entrelaçamento Demográfico e Independência Global | Qui-quadrado + V de Cramér (Cat×Cat) e Kruskal-Wallis + ε² (Num×Cat) | Sintética | Independência generalizada mesmo com N = 4.500: apenas 4.8% dos 21 pares categóricos são associados (mediana V de Cramér = 0.024) e 23.2% dos numérica×categórica (mediana ε² = 0.0005). |
| 6. Identificadores Sequenciais e Colunas Derivadas | Verificação de sequência contínua ΔID=1 e pureza condicional (≥ 99,5%) dado 1–2 preditores | Sintética | Identificador sequencial perfeito sem lacunas: Student_ID (STU_2024000 → STU_2028499). |

## 2. Comparação com as 4 Bases de Referência (Notebooks)

| Base | Origem | N | Cols | Cols c/ Ausência | MCAR Puras | Lacunas 0% | Nominais Unif. | Máx Δ Limite (p.p.) | Clippings Fortes | Máx \|Spearman\| | % Cat×Cat Assoc. | Mediana V Cramér | ID Seq. | Critérios (Sint/Real) | Parecer a Priori |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SMMH Real (Kaggle) | Real (comprovada) | 481 | 21 | 1 | 0 | 0 | 0 | 0.21 | 0 | 0.665 | 53.3 | 0.216 | Não | 0 / 3 | Compatível com coleta real (sem indícios fortes de síntese) |
| UMD Real (Acadêmica) | Real (comprovada) | 579 | 118 | 8 | 1 | 0 | 0 | 2 | 0 | 0.474 | 58.1 | 0.197 | Não | 0 / 3 | Compatível com coleta real (sem indícios fortes de síntese) |
| Sintética Ref. (Kaggle) | Sintética (comprovada) | 5000 | 15 | 0 | 0 | 3 | 1 | 0.22 | 0 | 0.999 | 33.3 | 0.028 | Não | 2 / 0 | Indícios moderados de geração sintética |
| Screentime 2026 | Sintética (comprovada) | 7000 | 25 | 2 | 2 | 0 | 0 | 17.76 | 2 | 0.648 | 2.2 | 0.024 | participant_id | 4 / 0 | Forte convergência de indícios sintéticos |
| Impact on Life (alvo) | Alvo (não rotulada) | 4500 | 16 | 2 | 2 | 0 | 0 | 7.55 | 3 | 0.796 | 4.8 | 0.024 | Student_ID | 5 / 0 | Forte convergência de indícios sintéticos |

## 3. Medidas de Posição, Variabilidade e Frequências

### 3.1 Variáveis Numéricas (Posição, Dispersão e Formato)

| variavel | n | media | desvio_padrao | minimo | Q1 | mediana | Q3 | IIQ | maximo | assimetria | curtose | outliers_iqr_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Age | 4500 | 18.7 | 1.981 | 15 | 17 | 19 | 20 | 3 | 26 | 0.688 | 0.941 | 1.13 |
| Daily_Usage_Hours | 4500 | 5.296 | 2.604 | 0.9 | 3.4 | 4.7 | 6.6 | 3.2 | 14 | 1.135 | 1.178 | 3.6 |
| Weekend_Extra_Hours | 4500 | 1.797 | 0.6992 | 0 | 1.3 | 1.8 | 2.3 | 1 | 4.5 | 0.023 | -0.113 | 0.22 |
| Sleep_Duration_Hours | 4500 | 6.701 | 1.19 | 3 | 6 | 6.8 | 7.5 | 1.5 | 10.5 | -0.343 | 0.082 | 1.6 |
| Sleep_Quality_Score | 4500 | 2.472 | 1.03 | 1 | 2 | 3 | 3 | 1 | 5 | 0.162 | -0.699 | 2.02 |
| Perceived_Stress_Score | 4454 | 13.51 | 7.073 | 0 | 9 | 13 | 18 | 9 | 40 | 0.582 | 0.42 | 1.68 |
| Mental_Health_Index | 4500 | 79.87 | 12.88 | 32 | 72 | 82 | 89 | 17 | 98 | -0.81 | 0.46 | 1.89 |
| Academic_Performance_GPA | 4415 | 3.429 | 0.3927 | 1.9 | 3.2 | 3.46 | 3.72 | 0.52 | 4 | -0.633 | 0.211 | 1.54 |

### 3.2 Variáveis Categóricas (Frequências, Entropia e Aderência χ² à Uniforme)

| variavel | n | niveis | moda | moda_pct | menor_nivel | menor_nivel_pct | niveis_abaixo_1pct | entropia_norm | chi2_uniforme | p_uniforme |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gender | 4500 | 4 | Female | 49.64 | Prefer not to say | 2.07 | 0 | 0.6375 | 3696 | 0 |
| Academic_Level | 4500 | 3 | Undergraduate | 61.71 | Postgraduate | 5.47 | 0 | 0.7486 | 2136 | 0 |
| Primary_Platform | 4500 | 7 | Instagram | 32.29 | LinkedIn | 2.13 | 0 | 0.8431 | 2672 | 0 |
| Device_Type | 4500 | 3 | Smartphone | 83.89 | Tablet | 2.87 | 0 | 0.4705 | 5248 | 0 |
| Late_Night_Usage | 4500 | 2 | True | 58.76 | False | 41.24 | 0 | 0.9778 | 138 | 7.333e-32 |
| Social_Comparison_Frequency | 4500 | 5 | Sometimes | 35.42 | Never | 5.78 | 0 | 0.9103 | 1225 | 7.481e-264 |
| Overall_Impact | 4500 | 3 | Beneficial | 81.8 | Negative | 3.67 | 0 | 0.5151 | 4836 | 0 |

## 4. Detalhamento dos 6 Critérios e Explicações Alternativas

### 4.1 Integridade e Mecanismo de Ausências — Indício: **Sintética**

- **Ferramenta:** Inventário literal, taxa múltipla de 0,5% e teste MCAR (Mann-Whitney / χ² com Bonferroni)

- **Evidência:** Ausências baixas (≤ 5%) concentradas em 2 coluna(s) sob padrão MCAR puro (0 associações com as demais colunas).

- **Explicação alternativa (limitação/medição):** Injeção aleatória de NaN gera MCAR puro (e às vezes taxas redondas); em surveys reais, omissões costumam depender do perfil (idade, gravidade, saltos), embora falhas técnicas também gerem MCAR.

| coluna | ausentes | % ausencia | taxa_redonda | cols_associadas | cols_testadas |
| --- | --- | --- | --- | --- | --- |
| Perceived_Stress_Score | 46 | 1.022 | False | 0 | 14 |
| Academic_Performance_GPA | 85 | 1.889 | False | 0 | 14 |

### 4.2 Distribuições, Uniformidade (χ²) e Lacunas — Indício: **Neutra**

- **Ferramenta:** Histogramas (lacunas 0%), entropia de Shannon normalizada e teste χ² de aderência à uniforme

- **Evidência:** 0 lacunas internas; 0 categórica(s) uniforme(s); 0 categórica(s) com níveis < 1%.

- **Explicação alternativa (limitação/medição):** Lacunas internas e uniformidade quase exata surgem em sorteios por regimes separados ou equiprováveis; contudo, listas fechadas curtas em formulários reais também podem evitar cauda rara (< 1%).

| variavel | niveis | entropia_norm | p_uniforme | menor_nivel_pct | niveis_abaixo_1pct |
| --- | --- | --- | --- | --- | --- |
| Gender | 4 | 0.6375 | 0 | 2.07 | 0 |
| Academic_Level | 3 | 0.7486 | 0 | 5.47 | 0 |
| Primary_Platform | 7 | 0.8431 | 0 | 2.13 | 0 |
| Device_Type | 3 | 0.4705 | 0 | 2.87 | 0 |
| Late_Night_Usage | 2 | 0.9778 | 7.333e-32 | 41.24 | 0 |
| Social_Comparison_Frequency | 5 | 0.9103 | 7.481e-264 | 5.78 | 0 |
| Overall_Impact | 3 | 0.5151 | 0 | 3.67 | 0 |

### 4.3 Concentração Artificial nos Extremos (Clipping) — Indício: **Sintética**

- **Ferramenta:** Contraste Δ contra 5 vizinhos na resolução δ (Δ_min / Δ_max) + razão extremo/vizinho

- **Evidência:** 3 extremo(s) com pico isolado compatível com clip(); destaque em 'Academic_Performance_GPA' (teto = 4): 8.0% no limite vs. 0.5% no vizinho (Δ = +7.55 p.p., razão = 15.4×).

- **Explicação alternativa (limitação/medição):** Truncamento algorítmico (clip) produz salto abrupto do vizinho para o limite; efeitos piso/teto reais (ex.: 0 sintomas ou GPA máximo) também existem, mas costumam decair gradualmente nos vizinhos.

| variavel | extremo | valor | passo_delta | pct_extremo | pct_vizinho1 | contraste_5v_pp | razao_vizinho1 | sinal_clip |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Academic_Performance_GPA | teto | 4 | 0.01 | 8 | 0.5 | 7.55 | 15.4 | True |
| Mental_Health_Index | teto | 98 | 1 | 7.24 | 1.38 | 5.34 | 5.2 | True |
| Daily_Usage_Hours | teto | 14 | 0.1 | 1.22 | 0.04 | 1.19 | 18.7 | True |
| Weekend_Extra_Hours | piso | 0 | 0.1 | 0.78 | 0.16 | 0.19 | 4.5 | False |
| Sleep_Duration_Hours | piso | 3 | 0.1 | 0.24 | 0.07 | 0.12 | 3 | False |
| Perceived_Stress_Score | teto | 40 | 1 | 0.18 | 0.02 | 0.06 | 4.5 | False |
| Perceived_Stress_Score | piso | 0 | 1 | 1.95 | 0.97 | 0.05 | 2 | False |
| Academic_Performance_GPA | piso | 1.9 | 0.01 | 0.02 | 0 | 0.02 | 2 | False |
| Weekend_Extra_Hours | teto | 4.5 | 0.1 | 0.02 | 0 | 0 | 2 | False |
| Sleep_Duration_Hours | teto | 10.5 | 0.1 | 0.02 | 0.02 | -0 | 1 | False |
| Mental_Health_Index | piso | 32 | 1 | 0.04 | 0.04 | -0.03 | 1 | False |
| Daily_Usage_Hours | piso | 0.9 | 0.1 | 0.02 | 0.04 | -0.17 | 0.7 | False |

### 4.4 Estrutura de Dependência Numérica — Indício: **Sintética**

- **Ferramenta:** Correlação de Spearman (r_s) + teste bilateral por permutação (B = 1999)

- **Evidência:** 8 pares distintos atingem |r_s| ≥ 0,65 simultaneamente (máximo: Daily_Usage_Hours × Mental_Health_Index, |r_s| = 0.796; mediana |r_s| = 0.536).

- **Explicação alternativa (limitação/medição):** Relações |r_s| ≥ 0,95 ou cadeias simultâneas ≥ 0,65 com baixo ruído são assinatura de fórmulas de gerador; em dados reais só ocorrem entre itens e seu escore total ou medidas redundantes.

| par | n | spearman | p_permutacao |
| --- | --- | --- | --- |
| Daily_Usage_Hours × Mental_Health_Index | 4500 | -0.7958 | 0.0005 |
| Sleep_Duration_Hours × Sleep_Quality_Score | 4500 | 0.7518 | 0.0005 |
| Sleep_Duration_Hours × Mental_Health_Index | 4500 | 0.7408 | 0.0005 |
| Perceived_Stress_Score × Mental_Health_Index | 4454 | -0.7236 | 0.0005 |
| Daily_Usage_Hours × Perceived_Stress_Score | 4454 | 0.6981 | 0.0005 |

### 4.5 Entrelaçamento Demográfico e Independência Global — Indício: **Sintética**

- **Ferramenta:** Qui-quadrado + V de Cramér (Cat×Cat) e Kruskal-Wallis + ε² (Num×Cat)

- **Evidência:** Independência generalizada mesmo com N = 4.500: apenas 4.8% dos 21 pares categóricos são associados (mediana V de Cramér = 0.024) e 23.2% dos numérica×categórica (mediana ε² = 0.0005).

- **Explicação alternativa (limitação/medição):** Demografia e hábitos reais costumam se entrelaçar (ex.: idade × ocupação). Baixa associação generalizada com N grande sugere sorteio independente coluna a coluna.

| bloco | par | efeito | p_valor |
| --- | --- | --- | --- |
| Num×Cat | Academic_Performance_GPA × Overall_Impact | 0.3301 | 0 |
| Num×Cat | Mental_Health_Index × Overall_Impact | 0.4047 | 0 |
| Num×Cat | Perceived_Stress_Score × Overall_Impact | 0.4113 | 0 |
| Num×Cat | Daily_Usage_Hours × Overall_Impact | 0.3747 | 0 |
| Num×Cat | Age × Academic_Level | 0.5705 | 0 |
| Num×Cat | Sleep_Duration_Hours × Overall_Impact | 0.3024 | 3.355e-296 |
| Num×Cat | Sleep_Quality_Score × Overall_Impact | 0.2719 | 2.263e-266 |
| Num×Cat | Daily_Usage_Hours × Late_Night_Usage | 0.1422 | 3.474e-141 |
| Num×Cat | Mental_Health_Index × Late_Night_Usage | 0.0981 | 4.927e-98 |
| Num×Cat | Perceived_Stress_Score × Late_Night_Usage | 0.0826 | 5.092e-82 |
| Num×Cat | Sleep_Duration_Hours × Late_Night_Usage | 0.0796 | 6.989e-80 |
| Num×Cat | Sleep_Quality_Score × Late_Night_Usage | 0.0773 | 1.266e-77 |

### 4.6 Identificadores Sequenciais e Colunas Derivadas — Indício: **Sintética**

- **Ferramenta:** Verificação de sequência contínua ΔID=1 e pureza condicional (≥ 99,5%) dado 1–2 preditores

- **Evidência:** Identificador sequencial perfeito sem lacunas: Student_ID (STU_2024000 → STU_2028499).

- **Explicação alternativa (limitação/medição):** IDs sequenciais perfeitos com prefixo fixo vêm de range(N) em geradores, embora exportações reais anonimizadas também possam renumerar linhas. Colunas categóricas derivadas ocorrem tanto em geradores quanto em faixas clínicas reais (ex.: PHQ-9 → gravidade).

### 4.7 Teste Bilateral por Permutação (Spearman, B = 1.999)

| par | n | spearman | p_permutacao |
| --- | --- | --- | --- |
| Daily_Usage_Hours × Mental_Health_Index | 4500 | -0.7958 | 0.0005 |
| Sleep_Duration_Hours × Sleep_Quality_Score | 4500 | 0.7518 | 0.0005 |
| Sleep_Duration_Hours × Mental_Health_Index | 4500 | 0.7408 | 0.0005 |
| Perceived_Stress_Score × Mental_Health_Index | 4454 | -0.7236 | 0.0005 |
| Daily_Usage_Hours × Perceived_Stress_Score | 4454 | 0.6981 | 0.0005 |

## 5. Verificações Exploratórias (*Post-Hoc*) — Seção Separada

As verificações abaixo foram documentadas manualmente em `configs/posthoc_impact_on_life.json` **após** a exploração inicial do arquivo alvo. Elas complementam o diagnóstico estrutural, mas **não integram** o parecer *a priori* da Seção 1.

| Regra Exploratória | Severidade | n avaliável | Divergências | Resultado |
| --- | --- | --- | --- | --- |
| Overall_Impact ≈ 0,35·(MHI/100) + 0,35·((40−PSS)/40) + 0,30·(GPA/4) com cortes [0,50; 0,667] | FORTE | 4369 | 30 | Alvo reconstruído em 99.31% (4339/4369 registros; 30 divergências de borda). |
| Plausibilidade demográfica: High School com Age > 19 | ATENCAO | 4500 | 82 | 82 casos observados em 4500 avaliáveis (1.82%). |
| Plausibilidade física: Daily_Usage_Hours + Sleep_Duration_Hours ≤ 24h | INFO | 4500 | 0 | 0 violações físicas em 4500 registros avaliáveis (0.00%). |

- **Overall_Impact ≈ 0,35·(MHI/100) + 0,35·((40−PSS)/40) + 0,30·(GPA/4) com cortes [0,50; 0,667]** — Alvo reconstruído em 99.31% (4339/4369 registros; 30 divergências de borda). *Explicação alternativa:* Indica que o rótulo categórico Overall_Impact foi reconstruído diretamente a partir de três variáveis numéricas internas da tabela (vazamento de alvo em eventual modelagem ou regra algorítmica de geração).

- **Plausibilidade demográfica: High School com Age > 19** — 82 casos observados em 4500 avaliáveis (1.82%). *Explicação alternativa:* Pode refletir alunos com atraso escolar/educação de adultos ou sorteio independente de nível acadêmico e idade sem restrição cruzada.

- **Plausibilidade física: Daily_Usage_Hours + Sleep_Duration_Hours ≤ 24h** — 0 violações físicas em 4500 registros avaliáveis (0.00%). *Explicação alternativa:* Verifica compatibilidade aritmética básica entre uso diário e duração de sono dentro de um dia de 24 horas.

## 6. Desafios e Limitações Metodológicas

- **Escopo de nicho e exigência de referências:** Embora o CLI processe qualquer CSV, os limiares fixos do pacote `protocolo/` foram operacionalizados para pesquisas/questionários no nicho de redes sociais e saúde mental. Aplicar a metodologia com validade em outro domínio exige primeiro auditar um conjunto de referência consolidado daquele nicho (mínimo 2 bases reais + 2 sintéticas) para verificar se as hipóteses e limiares se sustentam.
- **Papel das 4 referências e consistência *in-sample*:** As 4 bases de referência não treinam modelo nem calibram limiares dinamicamente; elas passam pelas mesmas regras fixas que a base alvo como linha de base comparativa. Com apenas $n = 4$ bases independentes usadas no refinamento operacional, o acerto nas referências é checagem de consistência interna, não validação estatística externa.
- **Fator de confusão de tamanho amostral ($N$) e instrumentos:** As referências reais ($N = 481$ e $579$) são bem menores que as sintéticas ($N = 5.000$ e $7.000$) e os gatilhos sintéticos de taxa redonda (Critério 1) e independência global (Critério 5) exigem $N \ge 1.000$. Além disso, a heterogeneidade de colunas (15 a 118) e escalas (Likert, PHQ-9/GAD-7, contínuas) impede comparações mecânicas sem leitura de domínio.
- **Assimetria dos critérios e explicações alternativas:** Apenas os Critérios 1, 2 e 5 podem votar `Real`; os Critérios 3, 4 e 6 atuam como detectores assimétricos de anomalia (`Sintética` ou `Neutra`). Nenhum sinal isolado comprova síntese ou autenticidade — picos de extremo podem ocorrer em notas máximas reais (GPA 4,0), campos obrigatórios geram 0% de vazios e exportações anonimizadas podem usar IDs sequenciais.
- **Geradores sofisticados:** Modelos baseados em cópulas, GANs ou LLMs podem preservar correlações demográficas e evitar picos artificiais; portanto, ausência de sinais sintéticos não comprova coleta humana.
