# Laudo de Verificação — Impact on Life (alvo)

Arquivo: `Social_media_impact_on_life.csv` · N = 4.500 linhas · 16 colunas (7 categorica, 4 inteira, 4 decimal, 1 identificador) · separador `,` · encoding `utf-8-sig`.

## 1. Veredito

**Veredito: FALSA (sintética)** — P(sintética) = 0.999 (faixa de 95% das janelas: 0.998–0.999), confiança alta. 100.0% das 120 janelas de 300 linhas foram classificadas como sintéticas. 4 de 4 linhas de evidência independentes concordam com o veredito.

| linha de evidência | resultado | voto |
| --- | --- | --- |
| 1. Modelo aprendido (regressão logística) | P(sintética) = 0.999 | FALSA (sintética) |
| 2. Centroide mais próximo (não paramétrico) | 100.0% das janelas mais perto das bases sintéticas | FALSA (sintética) |
| 3. Testes de base inteira | 6 → sintética, 0 → real, 2 neutras | FALSA (sintética) |
| 4. Protocolo v2 (6 blocos) | 3 alertas fortes, 2 de atenção | FALSA (sintética) |

Modelo treinado com: SMMH Real (Kaggle) (verdadeira), UMD Real (Acadêmica) (verdadeira), Sintética Ref. (Kaggle) (falsa), Screentime 2026 (falsa).

## 2. Por que o modelo decidiu assim

Cada atributo é calculado em janelas contíguas e comparado com o perfil médio das bases de treino. A contribuição é `peso × valor padronizado`; valores positivos empurram para **sintética**, negativos para **real**. A soma das contribuições mais o intercepto (-0.04) é o logit da probabilidade.

| atributo | valor na base | média reais | média sintéticas | mais próximo de | contribuição (logit) | fora da faixa do treino |
| --- | --- | --- | --- | --- | --- | --- |
| Colunas decimais | 0.5 | 0 | 0.121 | sintética | 4.403 | sim |
| Associação categórica | 0.05 | 0.673 | 0.151 | sintética | 0.544 |  |
| Empilhamento nos extremos | 2.277 | 0.451 | 1.077 | sintética | 0.369 | sim |
| Identificador sequencial | 1 | 0 | 0.5 | sintética | 0.348 |  |
| Ausência pontual | 0.131 | 0.006 | 0.04 | sintética | 0.346 | sim |
| Colinearidade máxima | 0.801 | 0.572 | 0.821 | sintética | 0.322 |  |
| Forma gaussiana | 0.371 | 0.006 | 0.326 | sintética | 0.192 |  |
| Uniformidade categórica | 0.727 | 0.599 | 0.762 | sintética | 0.116 |  |
| Categorias raras | 0.111 | 0.404 | 0.227 | sintética | 0.053 |  |
| Variantes de grafia | 0 | 0.071 | 0 | sintética | 0 |  |
| Arredondamento humano | 0.016 | 0.015 | 0.006 | real | 0 |  |
| Ausência estruturada | 0 | 0.036 | 0 | sintética | 0 |  |
| Respostas múltiplas | 0 | 0.143 | 0 | sintética | 0 |  |
| Pares independentes | 0.315 | 0.349 | 0.167 | real | 0 |  |
| Correlação mediana | 0.536 | 0.169 | 0.443 | sintética | 0 |  |
| Uniformidade discreta | 0 | 0.28 | 0 | sintética | 0 |  |
| Dependência da ordem | 0.005 | 0.07 | 0.246 | real | 0 |  |

Atributo a atributo, a base fica mais perto do perfil sintético em 14 e do perfil real em 3 dos 17 atributos.

Atributos fora da faixa vista no treino (extrapolação; leia com cautela): Ausência pontual = 0.131, Colunas decimais = 0.500, Empilhamento nos extremos = 2.277.

### Interpretação dos atributos mais influentes

- **Colunas decimais** (Fração das colunas numéricas com valores fracionários.) — valor 0.500 vs. reais 0.000 / sintéticas 0.121. Geradores produzem floats contínuos (horas, escores) com 1–2 casas decimais.

- **Associação categórica** (Fração dos pares de colunas categóricas associados (qui-quadrado, p < 0,01).) — valor 0.050 vs. reais 0.673 / sintéticas 0.151. Geradores sorteiam categorias de forma independente entre si.

- **Empilhamento nos extremos** (Maior log-razão entre a massa no mínimo/máximo e a massa do valor vizinho.) — valor 2.277 vs. reais 0.451 / sintéticas 1.077. np.clip após um sorteio empilha massa artificial no limite (pico isolado).

- **Identificador sequencial** (1 se alguma coluna é um identificador que incrementa exatamente de 1 em 1 na ordem do arquivo.) — valor 1.000 vs. reais 0.000 / sintéticas 0.500. Geradores numeram linhas com range(N) (P300000, P300001, ...).

- **Ausência pontual** (Fração das colunas com ausência baixa e isolada (0% < ausência ≤ 5%).) — valor 0.131 vs. reais 0.006 / sintéticas 0.040. Poucas colunas com 1–2% de vazios é a assinatura de injeção aleatória de NaN por gerador.

- **Colinearidade máxima** (Maior |ρ de Spearman| entre pares numéricos (≥ 5 níveis).) — valor 0.801 vs. reais 0.572 / sintéticas 0.821. |ρ| ≈ 1 entre medidas distintas denuncia fórmula determinística.

- **Forma gaussiana** (Fração das colunas numéricas ricas (≥ 8 valores) com |assimetria| < 0,5 e |curtose| < 0,75.) — valor 0.371 vs. reais 0.006 / sintéticas 0.326. Sorteios de np.random.normal geram simetria e curtose praticamente nulas.

- **Uniformidade categórica** (Entropia normalizada média das colunas categóricas (1 = equiprovável).) — valor 0.727 vs. reais 0.599 / sintéticas 0.762. Sorteios com probabilidades fixas produzem distribuições muito equilibradas.

## 3. Testes forenses na base inteira

Testes com todas as linhas, que apontam colunas e valores concretos. Cada um traz o lado para o qual pesa e uma explicação alternativa, porque nenhum achado isolado prova síntese.

### 3.1 Ausência completamente aleatória (MCAR) — pesa para: **sintética**

Em todas as 2 coluna(s) com vazios, a ausência não se associa a nenhuma outra coluna (Mann-Whitney / qui-quadrado com correção de Bonferroni).

*Explicação alternativa:* Ausência MCAR genuína existe (falha técnica aleatória), mas em questionários a omissão costuma depender do perfil (idade, sintomas, tema sensível).

| coluna | ausentes | % ausência | taxa redonda (múltiplo de 0,5%) | colunas associadas à ausência | colunas testadas |
| --- | --- | --- | --- | --- | --- |
| Perceived_Stress_Score | 46 | 1.022 | False | 0 | 14 |
| Academic_Performance_GPA | 85 | 1.889 | False | 0 | 14 |

### 3.2 Identificador sequencial perfeito — pesa para: **sintética**

Coluna(s) incrementando de 1 em 1 em toda a base: Student_ID (STU_2024000 → STU_2028499).

*Explicação alternativa:* Sistemas reais também numeram registros, mas costumam ter lacunas (exclusões, testes) e não começam em números redondos.

### 3.3 Empilhamento artificial nos limites (clipping) — pesa para: **sintética**

4 limite(s) com pico isolado; o maior é 'Daily_Usage_Hours' (teto = 14): 1.22% no limite contra 0.04% no valor vizinho.

*Explicação alternativa:* Efeito piso/teto real (ex.: nenhum sintoma, nota máxima) também concentra massa, mas costuma decair gradualmente nos valores vizinhos.

| coluna | limite | % no limite | % no vizinho | razão |
| --- | --- | --- | --- | --- |
| Daily_Usage_Hours | teto = 14 | 1.22 | 0.04 | 18.7 |
| Academic_Performance_GPA | teto = 4 | 8 | 0.5 | 15.4 |
| Mental_Health_Index | teto = 98 | 7.24 | 1.38 | 5.2 |
| Perceived_Stress_Score | piso = 0 | 1.95 | 0.97 | 2 |

### 3.4 Formato das distribuições numéricas — pesa para: **neutra**

2 de 7 coluna(s) numéricas ricas têm assimetria e curtose ≈ 0 (formato de sorteio normal): Weekend_Extra_Hours, Sleep_Duration_Hours.

*Explicação alternativa:* Somas de muitos itens tendem à normal pelo Teorema Central do Limite; medidas brutas de autorrelato raramente são simétricas.

| coluna | assimetria | curtose (excesso) | gaussiana |
| --- | --- | --- | --- |
| Age | 0.688 | 0.941 | False |
| Daily_Usage_Hours | 1.135 | 1.178 | False |
| Weekend_Extra_Hours | 0.023 | -0.113 | True |
| Sleep_Duration_Hours | -0.343 | 0.082 | True |
| Perceived_Stress_Score | 0.582 | 0.42 | False |
| Mental_Health_Index | -0.81 | 0.46 | False |
| Academic_Performance_GPA | -0.633 | 0.211 | False |

### 3.5 Equilíbrio e cauda das categorias — pesa para: **neutra**

Entropia normalizada média = 0.729; 0 de 7 coluna(s) têm algum nível com menos de 1% das respostas.

*Explicação alternativa:* Listas fechadas em formulários reais também evitam cauda longa; a evidência pesa mais quando somada à alta uniformidade.

| coluna | níveis | entropia normalizada | menor nível (%) | níveis < 1% |
| --- | --- | --- | --- | --- |
| Gender | 4 | 0.637 | 2.07 | 0 |
| Academic_Level | 3 | 0.749 | 5.47 | 0 |
| Primary_Platform | 7 | 0.843 | 2.13 | 0 |
| Device_Type | 3 | 0.471 | 2.87 | 0 |
| Late_Night_Usage | 2 | 0.978 | 41.24 | 0 |
| Social_Comparison_Frequency | 5 | 0.91 | 5.78 | 0 |
| Overall_Impact | 3 | 0.515 | 3.67 | 0 |

### 3.6 Estrutura de correlações numéricas — pesa para: **sintética**

28 pares; 46.4% com |ρ| abaixo do ruído amostral (0.038); 0 par(es) quase determinísticos (|ρ| ≥ 0,98); mediana |ρ| = 0.536.

*Explicação alternativa:* Bases reais com muitas colunas não relacionadas também têm pares nulos; |ρ| ≈ 1 em escores compostos (item × soma) é esperado.

| par | ρ |
| --- | --- |
| Daily_Usage_Hours × Mental_Health_Index | -0.796 |
| Sleep_Duration_Hours × Sleep_Quality_Score | 0.752 |
| Sleep_Duration_Hours × Mental_Health_Index | 0.741 |
| Perceived_Stress_Score × Mental_Health_Index | -0.724 |
| Daily_Usage_Hours × Perceived_Stress_Score | 0.698 |
| Daily_Usage_Hours × Sleep_Quality_Score | -0.69 |
| Daily_Usage_Hours × Sleep_Duration_Hours | -0.665 |
| Sleep_Quality_Score × Mental_Health_Index | 0.661 |
| Daily_Usage_Hours × Academic_Performance_GPA | -0.65 |
| Sleep_Duration_Hours × Perceived_Stress_Score | -0.613 |
| Perceived_Stress_Score × Academic_Performance_GPA | -0.598 |
| Mental_Health_Index × Academic_Performance_GPA | 0.598 |

### 3.7 Independência entre colunas categóricas — pesa para: **sintética**

4.8% de 21 pares são associados (p < 0,01) com N = 4.500; KS dos p-valores contra U(0,1): p = 0.002 (p alto = p-valores uniformes, como sob independência total).

*Explicação alternativa:* Variáveis realmente não relacionadas existem, mas demografia e comportamento reais quase sempre se entrelaçam (ex.: idade × ocupação). Independência generalizada é típica de sorteio coluna a coluna.

| par | V de Cramér | p |
| --- | --- | --- |
| Device_Type × Social_Comparison_Frequency | 0.015 | 0.981 |
| Gender × Device_Type | 0.013 | 0.958 |
| Primary_Platform × Device_Type | 0.024 | 0.955 |
| Late_Night_Usage × Social_Comparison_Frequency | 0.014 | 0.935 |
| Academic_Level × Overall_Impact | 0.011 | 0.897 |
| Primary_Platform × Late_Night_Usage | 0.024 | 0.866 |
| Device_Type × Late_Night_Usage | 0.009 | 0.836 |
| Device_Type × Overall_Impact | 0.016 | 0.692 |
| Gender × Academic_Level | 0.023 | 0.587 |
| Social_Comparison_Frequency × Overall_Impact | 0.028 | 0.543 |
| Gender × Late_Night_Usage | 0.022 | 0.536 |
| Academic_Level × Primary_Platform | 0.035 | 0.52 |
| Primary_Platform × Overall_Impact | 0.036 | 0.498 |
| Primary_Platform × Social_Comparison_Frequency | 0.036 | 0.494 |
| Academic_Level × Social_Comparison_Frequency | 0.029 | 0.492 |

### 3.8 Independência entre colunas numéricas e categóricas — pesa para: **sintética**

23.2% de 56 pares são associados (p < 0,01) com N = 4.500; KS dos p-valores contra U(0,1): p = 0.004 (p alto = p-valores uniformes, como sob independência total).

*Explicação alternativa:* Variáveis realmente não relacionadas existem, mas demografia e comportamento reais quase sempre se entrelaçam (ex.: idade × ocupação). Independência generalizada é típica de sorteio coluna a coluna.

| par | ε² (Kruskal) | p |
| --- | --- | --- |
| Academic_Performance_GPA × Primary_Platform | 0 | 0.979 |
| Mental_Health_Index × Device_Type | 0 | 0.972 |
| Weekend_Extra_Hours × Academic_Level | 0 | 0.964 |
| Academic_Performance_GPA × Device_Type | 0 | 0.961 |
| Sleep_Quality_Score × Social_Comparison_Frequency | 0 | 0.954 |
| Age × Gender | 0 | 0.943 |
| Perceived_Stress_Score × Device_Type | 0 | 0.94 |
| Daily_Usage_Hours × Social_Comparison_Frequency | 0 | 0.913 |
| Perceived_Stress_Score × Social_Comparison_Frequency | 0 | 0.897 |
| Daily_Usage_Hours × Primary_Platform | 0.001 | 0.875 |
| Sleep_Duration_Hours × Device_Type | 0 | 0.816 |
| Sleep_Duration_Hours × Social_Comparison_Frequency | 0 | 0.799 |
| Daily_Usage_Hours × Device_Type | 0 | 0.797 |
| Weekend_Extra_Hours × Social_Comparison_Frequency | 0 | 0.784 |
| Perceived_Stress_Score × Academic_Level | 0 | 0.773 |

## 4. Protocolo v2 (auditoria por blocos)

Executado com configuração declarada `05_impact_on_life.json`. Veredito de triagem: **Indício forte de base sintética** (3 fortes, 2 de atenção).

- **[ATENCAO · 1. Qualidade]** Ausências concentradas em apenas 2 campo(s) (Estresse percebido: 1.02%, Desempenho acadêmico (GPA): 1.89%).
  - *Explicação alternativa:* Compatível com injeção probabilística de NaN em base sintética, mas também pode resultar de perguntas sensíveis opcionais em um questionário com demais campos obrigatórios.

- **[FORTE · 4. Limites]** Empilhamento acentuado nos extremos: Índice de saúde mental (teto=98): 7.24% (+5.34 p.p.); Desempenho acadêmico (GPA) (teto=4): 8.00% (+7.55 p.p.).
  - *Explicação alternativa:* Característico de truncamento algorítmico (clip) de distribuições simuladas; em escalas reais, parte do pico pode refletir efeito piso/teto natural (ex.: GPA 4,0 ou 0 sintomas).

- **[FORTE · 5. Associação]** 5 pares distintos atingem |Spearman| ≥ 0,65 (máximo: Uso diário × Índice de saúde mental, |ρ|=0.796).
  - *Explicação alternativa:* Padrão típico de gerador estrutural em cadeia com baixo ruído; em estudos observacionais reais, correlações simultâneas tão altas exigiriam estratos extremos.

- **[FORTE · 6. Consistência]** Alvo reconstruído em 99.31% por fórmula linear composta: 'Overall_Impact ≈ 0,35 MHI/100 + 0,35 (40−PSS)/40 + 0,30 GPA/4 [0,50; 0,667]' (30/4369 bordas).
  - *Explicação alternativa:* Indica que o rótulo-alvo foi derivado diretamente das variáveis preditoras (risco de vazamento de alvo em ML), seja no gerador sintético ou no pós-processamento.

- **[ATENCAO · 6. Consistência]** Inconsistência demográfica moderada: 'Plausibilidade demográfica: High School com Idade > 19' em 82/4500 casos (1.82% da base).
  - *Explicação alternativa:* Pode refletir alunos com atraso escolar/educação de adultos ou cauda de distribuição simulada sem truncamento por faixa etária.

| verificação | tipo_regra | n avaliável | divergências | % divergências |
| --- | --- | --- | --- | --- |
| Overall_Impact ≈ 0,35 MHI/100 + 0,35 (40−PSS)/40 + 0,30 GPA/4 [0,50; 0,667] | linear_composite_cut | 4369 | 30 | 0.687 |
| Plausibilidade demográfica: High School com Idade > 19 | condition_violation | 4500 | 82 | 1.822 |
| Plausibilidade física: Uso diário + Duração do sono ≤ 24h | physical_sum_max | 4500 | 0 | 0 |

## 5. Limites desta conclusão

- O modelo aprendeu com quatro bases (duas reais, duas sintéticas); a validação leave-one-dataset-out está no dossiê de treino e mostra que uma base isolada não cobre todos os tipos de gerador.
- O veredito é forte quando as linhas de evidência independentes concordam; se discordarem, trate a base como inconclusiva e inspecione os testes da seção 3.
- Um gerador sofisticado (cópulas, GANs, LLMs) pode imitar parte destes padrões; ausência de sinais sintéticos não prova autenticidade.
