# Laudo de Verificação — Screentime 2026

Arquivo: `social_media_screentime_mental_health_2026.csv` · N = 7.000 linhas · 25 colunas (12 inteira, 10 categorica, 2 decimal, 1 identificador) · separador `,` · encoding `utf-8-sig`.

## 1. Veredito

**Veredito: FALSA (sintética)** — P(sintética) = 0.968 (faixa de 95% das janelas: 0.957–0.976), confiança alta. 100.0% das 120 janelas de 300 linhas foram classificadas como sintéticas. 4 de 4 linhas de evidência independentes concordam com o veredito.

| linha de evidência | resultado | voto |
| --- | --- | --- |
| 1. Modelo aprendido (regressão logística) | P(sintética) = 0.968 | FALSA (sintética) |
| 2. Centroide mais próximo (não paramétrico) | 100.0% das janelas mais perto das bases sintéticas | FALSA (sintética) |
| 3. Testes de base inteira | 9 → sintética, 0 → real, 1 neutras | FALSA (sintética) |
| 4. Protocolo v2 (6 blocos) | 4 alertas fortes, 1 de atenção | FALSA (sintética) |

Modelo treinado com: SMMH Real (Kaggle) (verdadeira), UMD Real (Acadêmica) (verdadeira), Sintética Ref. (Kaggle) (falsa), Impact on Life (falsa).

## 2. Por que o modelo decidiu assim

Cada atributo é calculado em janelas contíguas e comparado com o perfil médio das bases de treino. A contribuição é `peso × valor padronizado`; valores positivos empurram para **sintética**, negativos para **real**. A soma das contribuições mais o intercepto (0.42) é o logit da probabilidade.

| atributo | valor na base | média reais | média sintéticas | mais próximo de | contribuição (logit) | fora da faixa do treino |
| --- | --- | --- | --- | --- | --- | --- |
| Uniformidade categórica | 0.867 | 0.599 | 0.692 | sintética | 1.334 | sim |
| Associação categórica | 0.013 | 0.673 | 0.167 | sintética | 0.67 |  |
| Forma gaussiana | 0.662 | 0.006 | 0.177 | sintética | 0.461 | sim |
| Identificador sequencial | 1 | 0 | 0.5 | sintética | 0.298 |  |
| Colinearidade máxima | 0.656 | 0.572 | 0.899 | real | -0.286 |  |
| Colunas decimais | 0.143 | 0 | 0.3 | real | 0.188 |  |
| Ausência pontual | 0.081 | 0.006 | 0.066 | sintética | 0.135 |  |
| Empilhamento nos extremos | 1.634 | 0.451 | 1.389 | sintética | 0.132 |  |
| Categorias raras | 0.04 | 0.404 | 0.263 | sintética | 0.062 | sim |
| Variantes de grafia | 0 | 0.071 | 0 | sintética | 0 |  |
| Arredondamento humano | 0.003 | 0.015 | 0.014 | sintética | 0 |  |
| Ausência estruturada | 0 | 0.036 | 0 | sintética | 0 |  |
| Respostas múltiplas | 0 | 0.143 | 0 | sintética | 0 |  |
| Pares independentes | 0.334 | 0.349 | 0.152 | real | 0 |  |
| Correlação mediana | 0.091 | 0.169 | 0.664 | real | 0 |  |
| Uniformidade discreta | 0 | 0.28 | 0 | sintética | 0 |  |
| Dependência da ordem | 0.014 | 0.07 | 0.247 | real | 0 |  |

Atributo a atributo, a base fica mais perto do perfil sintético em 12 e do perfil real em 5 dos 17 atributos.

Atributos fora da faixa vista no treino (extrapolação; leia com cautela): Forma gaussiana = 0.662, Uniformidade categórica = 0.867, Categorias raras = 0.040.

### Interpretação dos atributos mais influentes

- **Uniformidade categórica** (Entropia normalizada média das colunas categóricas (1 = equiprovável).) — valor 0.867 vs. reais 0.599 / sintéticas 0.692. Sorteios com probabilidades fixas produzem distribuições muito equilibradas.

- **Associação categórica** (Fração dos pares de colunas categóricas associados (qui-quadrado, p < 0,01).) — valor 0.013 vs. reais 0.673 / sintéticas 0.167. Geradores sorteiam categorias de forma independente entre si.

- **Forma gaussiana** (Fração das colunas numéricas ricas (≥ 8 valores) com |assimetria| < 0,5 e |curtose| < 0,75.) — valor 0.662 vs. reais 0.006 / sintéticas 0.177. Sorteios de np.random.normal geram simetria e curtose praticamente nulas.

- **Identificador sequencial** (1 se alguma coluna é um identificador que incrementa exatamente de 1 em 1 na ordem do arquivo.) — valor 1.000 vs. reais 0.000 / sintéticas 0.500. Geradores numeram linhas com range(N) (P300000, P300001, ...).

- **Colinearidade máxima** (Maior |ρ de Spearman| entre pares numéricos (≥ 5 níveis).) — valor 0.656 vs. reais 0.572 / sintéticas 0.899. Também ocorre em escores compostos reais (soma de itens), por isso é ambíguo.

- **Colunas decimais** (Fração das colunas numéricas com valores fracionários.) — valor 0.143 vs. reais 0.000 / sintéticas 0.300. Geradores produzem floats contínuos (horas, escores) com 1–2 casas decimais.

- **Ausência pontual** (Fração das colunas com ausência baixa e isolada (0% < ausência ≤ 5%).) — valor 0.081 vs. reais 0.006 / sintéticas 0.066. Poucas colunas com 1–2% de vazios é a assinatura de injeção aleatória de NaN por gerador.

- **Empilhamento nos extremos** (Maior log-razão entre a massa no mínimo/máximo e a massa do valor vizinho.) — valor 1.634 vs. reais 0.451 / sintéticas 1.389. np.clip após um sorteio empilha massa artificial no limite (pico isolado).

## 3. Testes forenses na base inteira

Testes com todas as linhas, que apontam colunas e valores concretos. Cada um traz o lado para o qual pesa e uma explicação alternativa, porque nenhum achado isolado prova síntese.

### 3.1 Taxas de ausência 'redondas' — pesa para: **sintética**

2 de 2 coluna(s) com ausência têm taxa exatamente múltipla de 0,5% (chance ao acaso ≈ 8.16e-04 para N = 7.000).

*Explicação alternativa:* Um pipeline real pode descartar respostas até atingir uma cota exata, mas isso é incomum.

| coluna | ausentes | % ausência | taxa redonda (múltiplo de 0,5%) | colunas associadas à ausência | colunas testadas |
| --- | --- | --- | --- | --- | --- |
| gender | 70 | 1 | True | 0 | 23 |
| avg_sleep_hours | 105 | 1.5 | True | 0 | 23 |

### 3.2 Ausência completamente aleatória (MCAR) — pesa para: **sintética**

Em todas as 2 coluna(s) com vazios, a ausência não se associa a nenhuma outra coluna (Mann-Whitney / qui-quadrado com correção de Bonferroni).

*Explicação alternativa:* Ausência MCAR genuína existe (falha técnica aleatória), mas em questionários a omissão costuma depender do perfil (idade, sintomas, tema sensível).

| coluna | ausentes | % ausência | taxa redonda (múltiplo de 0,5%) | colunas associadas à ausência | colunas testadas |
| --- | --- | --- | --- | --- | --- |
| gender | 70 | 1 | True | 0 | 23 |
| avg_sleep_hours | 105 | 1.5 | True | 0 | 23 |

### 3.3 Identificador sequencial perfeito — pesa para: **sintética**

Coluna(s) incrementando de 1 em 1 em toda a base: participant_id (P300000 → P306999).

*Explicação alternativa:* Sistemas reais também numeram registros, mas costumam ter lacunas (exclusões, testes) e não começam em números redondos.

### 3.4 Empilhamento artificial nos limites (clipping) — pesa para: **sintética**

3 limite(s) com pico isolado; o maior é 'age' (piso = 13): 6.27% no limite contra 1.27% no valor vizinho.

*Explicação alternativa:* Efeito piso/teto real (ex.: nenhum sintoma, nota máxima) também concentra massa, mas costuma decair gradualmente nos valores vizinhos.

| coluna | limite | % no limite | % no vizinho | razão |
| --- | --- | --- | --- | --- |
| age | piso = 13 | 6.27 | 1.27 | 4.9 |
| daily_notifications | piso = 5 | 2.59 | 0.61 | 4.1 |
| low_mood_score_0to27 | piso = 0 | 26.31 | 7.89 | 3.3 |

### 3.5 Formato das distribuições numéricas — pesa para: **sintética**

9 de 14 coluna(s) numéricas ricas têm assimetria e curtose ≈ 0 (formato de sorteio normal): age, avg_sleep_hours, anxiety_score_0to27, life_satisfaction_1to10, loneliness_1to10, self_esteem_1to10, fomo_1to10, social_comparison_1to10.

*Explicação alternativa:* Somas de muitos itens tendem à normal pelo Teorema Central do Limite; medidas brutas de autorrelato raramente são simétricas.

| coluna | assimetria | curtose (excesso) | gaussiana |
| --- | --- | --- | --- |
| age | 0.261 | -0.276 | True |
| platforms_used_count | 0.505 | -0.335 | False |
| daily_screen_hours | 1.054 | 1.473 | False |
| daily_notifications | 2.081 | 6.287 | False |
| minutes_to_first_check_after_waking | 1.37 | 2.663 | False |
| avg_sleep_hours | -0.054 | -0.065 | True |
| anxiety_score_0to27 | 0.197 | -0.043 | True |
| low_mood_score_0to27 | 0.751 | -0.037 | False |
| life_satisfaction_1to10 | -0.204 | -0.236 | True |
| loneliness_1to10 | 0.208 | -0.418 | True |
| self_esteem_1to10 | -0.105 | -0.262 | True |
| fomo_1to10 | 0.242 | -0.451 | True |
| social_comparison_1to10 | 0.039 | -0.492 | True |
| physical_activity_days_per_week | 0.17 | -0.217 | True |

### 3.6 Equilíbrio e cauda das categorias — pesa para: **sintética**

Entropia normalizada média = 0.872; 0 de 10 coluna(s) têm algum nível com menos de 1% das respostas.

*Explicação alternativa:* Listas fechadas em formulários reais também evitam cauda longa; a evidência pesa mais quando somada à alta uniformidade.

| coluna | níveis | entropia normalizada | menor nível (%) | níveis < 1% |
| --- | --- | --- | --- | --- |
| gender | 4 | 0.666 | 2.21 | 0 |
| occupation | 6 | 0.819 | 3.21 | 0 |
| region | 6 | 0.881 | 3.86 | 0 |
| most_used_platform | 8 | 0.906 | 3.91 | 0 |
| night_time_use | 4 | 0.95 | 13.57 | 0 |
| primary_purpose | 6 | 0.945 | 7.93 | 0 |
| uses_screen_time_limits | 2 | 0.896 | 31.27 | 0 |
| attempted_digital_detox | 3 | 0.916 | 16.03 | 0 |
| seeks_mental_health_support | 3 | 0.851 | 17.96 | 0 |
| wellbeing_band | 3 | 0.886 | 13.91 | 0 |

### 3.7 Estrutura de correlações numéricas — pesa para: **sintética**

91 pares; 49.5% com |ρ| abaixo do ruído amostral (0.031); 0 par(es) quase determinísticos (|ρ| ≥ 0,98); mediana |ρ| = 0.093.

*Explicação alternativa:* Bases reais com muitas colunas não relacionadas também têm pares nulos; |ρ| ≈ 1 em escores compostos (item × soma) é esperado.

| par | ρ |
| --- | --- |
| daily_screen_hours × daily_notifications | 0.648 |
| daily_screen_hours × anxiety_score_0to27 | 0.491 |
| daily_screen_hours × fomo_1to10 | 0.396 |
| daily_screen_hours × low_mood_score_0to27 | -0.367 |
| daily_screen_hours × avg_sleep_hours | -0.357 |
| daily_screen_hours × life_satisfaction_1to10 | -0.33 |
| daily_notifications × anxiety_score_0to27 | 0.325 |
| daily_screen_hours × social_comparison_1to10 | 0.323 |
| daily_screen_hours × loneliness_1to10 | 0.314 |
| daily_screen_hours × self_esteem_1to10 | -0.274 |
| avg_sleep_hours × life_satisfaction_1to10 | 0.255 |
| daily_notifications × fomo_1to10 | 0.247 |

### 3.8 Colunas categóricas derivadas deterministicamente — pesa para: **neutra**

'wellbeing_band' é função exata de anxiety_score_0to27 + low_mood_score_0to27.

*Explicação alternativa:* Escalas clínicas reais também derivam faixas de escores (ex.: PHQ-9 → gravidade); o achado mostra que a coluna não traz informação nova, não prova síntese por si só.

| coluna derivada | determinada por | pureza | acerto do palpite majoritário |
| --- | --- | --- | --- |
| wellbeing_band | anxiety_score_0to27 + low_mood_score_0to27 | 1 | 0.538 |

### 3.9 Independência entre colunas categóricas — pesa para: **sintética**

2.2% de 45 pares são associados (p < 0,01) com N = 7.000; KS dos p-valores contra U(0,1): p = 0.213 (p alto = p-valores uniformes, como sob independência total).

*Explicação alternativa:* Variáveis realmente não relacionadas existem, mas demografia e comportamento reais quase sempre se entrelaçam (ex.: idade × ocupação). Independência generalizada é típica de sorteio coluna a coluna.

| par | V de Cramér | p |
| --- | --- | --- |
| gender × attempted_digital_detox | 0.007 | 0.994 |
| gender × primary_purpose | 0.017 | 0.974 |
| uses_screen_time_limits × wellbeing_band | 0.004 | 0.947 |
| night_time_use × primary_purpose | 0.019 | 0.927 |
| region × attempted_digital_detox | 0.018 | 0.92 |
| region × wellbeing_band | 0.019 | 0.885 |
| region × primary_purpose | 0.023 | 0.845 |
| most_used_platform × night_time_use | 0.027 | 0.818 |
| gender × wellbeing_band | 0.015 | 0.807 |
| region × uses_screen_time_limits | 0.019 | 0.789 |
| night_time_use × uses_screen_time_limits | 0.012 | 0.779 |
| most_used_platform × wellbeing_band | 0.026 | 0.777 |
| occupation × attempted_digital_detox | 0.022 | 0.765 |
| uses_screen_time_limits × attempted_digital_detox | 0.009 | 0.765 |
| occupation × region | 0.024 | 0.743 |

### 3.10 Independência entre colunas numéricas e categóricas — pesa para: **sintética**

11.4% de 140 pares são associados (p < 0,01) com N = 7.000; KS dos p-valores contra U(0,1): p = 0.000 (p alto = p-valores uniformes, como sob independência total).

*Explicação alternativa:* Variáveis realmente não relacionadas existem, mas demografia e comportamento reais quase sempre se entrelaçam (ex.: idade × ocupação). Independência generalizada é típica de sorteio coluna a coluna.

| par | ε² (Kruskal) | p |
| --- | --- | --- |
| loneliness_1to10 × attempted_digital_detox | 0 | 0.988 |
| low_mood_score_0to27 × uses_screen_time_limits | 0 | 0.951 |
| fomo_1to10 × gender | 0 | 0.943 |
| physical_activity_days_per_week × wellbeing_band | 0 | 0.933 |
| anxiety_score_0to27 × most_used_platform | 0 | 0.928 |
| self_esteem_1to10 × primary_purpose | 0 | 0.922 |
| physical_activity_days_per_week × primary_purpose | 0 | 0.909 |
| age × region | 0 | 0.906 |
| platforms_used_count × attempted_digital_detox | 0 | 0.903 |
| avg_sleep_hours × primary_purpose | 0 | 0.89 |
| social_comparison_1to10 × night_time_use | 0 | 0.887 |
| avg_sleep_hours × occupation | 0 | 0.88 |
| daily_screen_hours × attempted_digital_detox | 0 | 0.853 |
| platforms_used_count × most_used_platform | 0.001 | 0.842 |
| low_mood_score_0to27 × primary_purpose | 0 | 0.841 |

## 4. Protocolo v2 (auditoria por blocos)

Executado com configuração declarada `04_screentime_2026.json`. Veredito de triagem: **Indício forte de base sintética** (4 fortes, 1 de atenção).

- **[ATENCAO · 1. Qualidade]** Ausências concentradas em apenas 2 campo(s) (Gênero: 1.00%, Sono médio: 1.50%).
  - *Explicação alternativa:* Compatível com injeção probabilística de NaN em base sintética, mas também pode resultar de perguntas sensíveis opcionais em um questionário com demais campos obrigatórios.

- **[FORTE · 4. Limites]** Empilhamento acentuado nos extremos: Idade (piso=13): 6.27% (+4.53 p.p.); Escore de baixo humor (piso=0): 26.31% (+17.76 p.p.).
  - *Explicação alternativa:* Característico de truncamento algorítmico (clip) de distribuições simuladas; em escalas reais, parte do pico pode refletir efeito piso/teto natural (ex.: GPA 4,0 ou 0 sintomas).

- **[FORTE · 5. Associação]** Inversão de sinal em relação à direção esperada: Tempo diário de tela × Escore de baixo humor (ρ=-0.367, esperado: positive); Escore de ansiedade × Escore de baixo humor (ρ=-0.208, esperado: positive).
  - *Explicação alternativa:* Sugere erro de sinal na equação do gerador sintético ou codificação invertida não documentada na variável de desfecho.

- **[FORTE · 6. Consistência]** Violação sistemática de plausibilidade: 'Plausibilidade demográfica: Idade < 16 com Full-time employed' em 221/7000 casos (3.16% do escopo; 3.16% da base).
  - *Explicação alternativa:* Forte indício de amostragem independente de colunas demográficas em gerador; em pesquisas humanas, erros de preenchimento costumam ser raros e dispersos.

- **[FORTE · 6. Consistência]** Violação sistemática de plausibilidade: 'Plausibilidade demográfica: Idade < 45 marcada como Retired' em 212/7000 casos (3.03% do escopo; 3.03% da base).
  - *Explicação alternativa:* Forte indício de amostragem independente de colunas demográficas em gerador; em pesquisas humanas, erros de preenchimento costumam ser raros e dispersos.

| verificação | tipo_regra | n avaliável | divergências | % divergências |
| --- | --- | --- | --- | --- |
| wellbeing_band == faixas de max(ansiedade, baixo humor) [≤9, 10–16, ≥17] | cut_equals | 7000 | 0 | 0 |
| Plausibilidade demográfica: Idade < 16 com Full-time employed | condition_violation | 7000 | 221 | 3.157 |
| Plausibilidade demográfica: Idade < 45 marcada como Retired | condition_violation | 7000 | 212 | 3.029 |
| Plausibilidade física: daily_screen_hours + avg_sleep_hours ≤ 24h | physical_sum_max | 6895 | 0 | 0 |

## 5. Limites desta conclusão

- O modelo aprendeu com quatro bases (duas reais, duas sintéticas); a validação leave-one-dataset-out está no dossiê de treino e mostra que uma base isolada não cobre todos os tipos de gerador.
- O veredito é forte quando as linhas de evidência independentes concordam; se discordarem, trate a base como inconclusiva e inspecione os testes da seção 3.
- Um gerador sofisticado (cópulas, GANs, LLMs) pode imitar parte destes padrões; ausência de sinais sintéticos não prova autenticidade.
