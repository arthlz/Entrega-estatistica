# Matriz Comparativa das 4 Bases de Referência (PEAC)

Este documento consolida a execução das **6 regras heurísticas padronizadas** (pré-fixadas em relação à base alvo) sobre as quatro bases de origem comprovada do nicho de redes sociais e saúde mental (duas reais e duas sintéticas). O conjunto atua como linha de base comparativa para testar empiricamente as hipóteses iniciais do template (`notebooks/Avaliações estatísticas - Projeto.md`) e contextualizar a auditoria da base alvo.

## 1. Quadro Comparativo Geral

| Base | Origem | N | Cols | Cols c/ Ausência | MCAR Puras | Lacunas 0% | Nominais Unif. | Máx Δ Limite (p.p.) | Clippings Fortes | Máx \|Spearman\| | % Cat×Cat Assoc. | Mediana V Cramér | ID Seq. | Critérios (Sint/Real) | Parecer a Priori |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SMMH Real (Kaggle) | Real (comprovada) | 481 | 21 | 1 | 0 | 0 | 0 | 0.21 | 0 | 0.665 | 53.3 | 0.216 | Não | 0 / 3 | Compatível com coleta real (sem indícios fortes de síntese) |
| UMD Real (Acadêmica) | Real (comprovada) | 579 | 118 | 8 | 1 | 0 | 0 | 2 | 0 | 0.474 | 58.1 | 0.197 | Não | 0 / 3 | Compatível com coleta real (sem indícios fortes de síntese) |
| Sintética Ref. (Kaggle) | Sintética (comprovada) | 5000 | 15 | 0 | 0 | 3 | 1 | 0.22 | 0 | 0.999 | 33.3 | 0.028 | Não | 2 / 0 | Indícios moderados de geração sintética |
| Screentime 2026 | Sintética (comprovada) | 7000 | 25 | 2 | 2 | 0 | 0 | 17.76 | 2 | 0.648 | 2.2 | 0.024 | participant_id | 4 / 0 | Forte convergência de indícios sintéticos |

## 2. Das Hipóteses Iniciais do Template à Operacionalização nos Notebooks

- **Critério 1 (Ausências e MCAR):** Partindo da hipótese geral de que padrões de preenchimento revelam o processo de coleta, os levantamentos em `smmh.csv` e na base UMD mostraram omissões ligadas ao perfil (ex.: organização ou serviços de saúde), enquanto `Screentime 2026` exibiu injeção aleatória pura (MCAR) com taxas redondas — motivando a inclusão do teste MCAR com Bonferroni.
- **Critério 2 (Distribuições, Uniformidade χ² e Lacunas):** A hipótese prévia de que distribuições evidenciam picos e lacunas foi testada na `SMMH Real` (teste χ² de aderência à uniforme: 12/13 ordinais rejeitaram uniformidade) e na `Sintética Ref.` (lacunas internas de 0% e uniformidade quase exata em `platform`, H = 0,9999).
- **Critério 3 (Concentração nos Extremos):** O contraste Δ contra 5 vizinhos na resolução δ, formalizado no template inicial, diferenciou na prática o decaimento gradual (UMD PHQ-9/GAD-7) de truncamento algorítmico (`clip` em `Screentime 2026`, Δ = +17,76 p.p.).
- **Critério 4 (Dependência Numérica e Permutação):** Spearman e o teste bilateral por permutação (B = 1.999), previstos no template, evidenciaram fórmulas quase determinísticas na `Sintética Ref.` (|r_s| = 0,999) frente a associações moderadas nas bases reais.
- **Critério 5 (Entrelaçamento Demográfico):** Como extensão operacional para pesquisas com pessoas, verificou-se que as bases reais apresentam variáveis demográficas e comportamentais entrelaçadas (> 50% dos pares associados, V ≈ 0,20), enquanto geradores coluna a coluna mantêm independência mesmo com N elevado.
- **Critério 6 (IDs Sequenciais e Derivações):** O notebook da UMD demonstrou que **bases reais também têm colunas derivadas deterministicamente** (soma PHQ-9 → gravidade), levando o protocolo a registrar derivações por faixa como achado neutro para evitar falsos positivos.

## 3. Detalhamento por Base de Referência

### SMMH Real (Kaggle) (`smmh.csv` · real · N = 481)

**Parecer *a priori*:** Compatível com coleta real (sem indícios fortes de síntese) — 3 de 6 critérios a priori apontam para coleta humana e 0 apontam para síntese (lembrando que ausência de indícios não prova autenticidade absoluta).

| Critério | Direção | Achado |
| --- | --- | --- |
| 1. Integridade e Mecanismo de Ausências | Real | 1 de 1 coluna(s) com ausência apresentam associação significativa (p < 0,01/k) com o perfil dos respondentes. |
| 2. Distribuições, Uniformidade (χ²) e Lacunas | Real | 0 lacunas internas; 3/6 categóricas têm níveis raros (< 1%) e 100% rejeitam uniformidade (χ², p < 0,05). |
| 3. Concentração Artificial nos Extremos (Clipping) | Neutra | Nenhum pico abrupto isolado detectado (maior Δ = +0.21 p.p. em '1. What is your age?', razão = 2.0×). |
| 4. Estrutura de Dependência Numérica | Neutra | 78 pares analisados; mediana \|r_s\| = 0.279; máximo em 12. On a scale of 1 to 5, how easily distracted are you? × 14. Do you find it difficult to concentrate on things? (\|r_s\| = 0.665); 1 par(es) ≥ 0,65. |
| 5. Entrelaçamento Demográfico e Independência Global | Real | Forte entrelaçamento entre variáveis: 53.3% dos 15 pares categóricos são associados (p < 0,01; mediana V = 0.216) e 61.5% dos pares numérica×categórica (mediana ε² = 0.0468). |
| 6. Identificadores Sequenciais e Colunas Derivadas | Neutra | Nenhum identificador sequencial perfeito nem derivação categórica exata detectada a priori. |

### UMD Real (Acadêmica) (`mental_health2425v8in.csv` · real · N = 579)

**Parecer *a priori*:** Compatível com coleta real (sem indícios fortes de síntese) — 3 de 6 critérios a priori apontam para coleta humana e 0 apontam para síntese (lembrando que ausência de indícios não prova autenticidade absoluta).

| Critério | Direção | Achado |
| --- | --- | --- |
| 1. Integridade e Mecanismo de Ausências | Real | 7 de 8 coluna(s) com ausência apresentam associação significativa (p < 0,01/k) com o perfil dos respondentes. |
| 2. Distribuições, Uniformidade (χ²) e Lacunas | Real | 0 lacunas internas; 7/62 categóricas têm níveis raros (< 1%) e 98% rejeitam uniformidade (χ², p < 0,05). |
| 3. Concentração Artificial nos Extremos (Clipping) | Neutra | Nenhum pico abrupto isolado detectado (maior Δ = +2.00 p.p. em 'acha_12months_any_comp', razão = 1.1×). |
| 4. Estrutura de Dependência Numérica | Neutra | 6 pares analisados; mediana \|r_s\| = 0.021; máximo em gad7_COMP × acha_12months_any_comp (\|r_s\| = 0.474); 0 par(es) ≥ 0,65. |
| 5. Entrelaçamento Demográfico e Independência Global | Real | Forte entrelaçamento entre variáveis: 58.1% dos 105 pares categóricos são associados (p < 0,01; mediana V = 0.197) e 31.7% dos pares numérica×categórica (mediana ε² = 0.0073). |
| 6. Identificadores Sequenciais e Colunas Derivadas | Neutra | Sem ID sequencial perfeito; 14 coluna(s) categórica(s) derivada(s) por faixas (phq9_1 ← phq9_1NUM, phq9_2 ← phq9_2NUM, phq9_3 ← phq9_3NUM, phq9_4 ← phq9_4NUM (+10 outras)). |

### Sintética Ref. (Kaggle) (`mental_health_social_media_dataset.csv` · sintetica · N = 5.000)

**Parecer *a priori*:** Indícios moderados de geração sintética — 2 de 6 critérios a priori apontam para geração sintética (0 para real); padrão compatível com gerador que não aciona todos os artefatos simultaneamente.

| Critério | Direção | Achado |
| --- | --- | --- |
| 1. Integridade e Mecanismo de Ausências | Neutra | Sem colunas com ≥5 ausências testáveis (N = 5.000; 0 linhas duplicadas). |
| 2. Distribuições, Uniformidade (χ²) e Lacunas | Sintética | 3 variável(is) com lacuna interna de 0%: daily_screen_time_min ([292, 311)); sleep_hours (7.5); physical_activity_min ([29, 31]); 1 categórica(s) quase perfeitamente uniforme(s) (H ≥ 0,99; χ² não rejeita): platform. |
| 3. Concentração Artificial nos Extremos (Clipping) | Neutra | Nenhum pico abrupto isolado detectado (maior Δ = +0.22 p.p. em 'age', razão = 1.3×). |
| 4. Estrutura de Dependência Numérica | Sintética | 3 par(es) com colinearidade quase determinística (\|r_s\| ≥ 0,95); máximo em daily_screen_time_min × physical_activity_min (\|r_s\| = 0.999, p_perm = 0,0005). |
| 5. Entrelaçamento Demográfico e Independência Global | Neutra | Categórica×categórica: 33.3% associados (mediana V = 0.028). |
| 6. Identificadores Sequenciais e Colunas Derivadas | Neutra | Sem ID sequencial perfeito; 1 coluna(s) categórica(s) derivada(s) por faixas (mental_state ← physical_activity_min + anxiety_level). |

### Screentime 2026 (`social_media_screentime_mental_health_2026.csv` · sintetica · N = 7.000)

**Parecer *a priori*:** Forte convergência de indícios sintéticos — 4 de 6 critérios a priori apontam para geração sintética e nenhum aponta para coleta real.

| Critério | Direção | Achado |
| --- | --- | --- |
| 1. Integridade e Mecanismo de Ausências | Sintética | 2 coluna(s) com ausências são 100% MCAR (0 associações após Bonferroni) e 2 tem taxa exatamente múltipla de 0,5% (P ao acaso ≈ 8.16e-04). |
| 2. Distribuições, Uniformidade (χ²) e Lacunas | Neutra | 0 lacunas internas; 0 categórica(s) uniforme(s); 0 categórica(s) com níveis < 1%. |
| 3. Concentração Artificial nos Extremos (Clipping) | Sintética | 2 extremo(s) com pico isolado compatível com clip(); destaque em 'low_mood_score_0to27' (piso = 0): 26.31% no limite vs. 7.89% no vizinho (Δ = +17.76 p.p., razão = 3.3×). |
| 4. Estrutura de Dependência Numérica | Neutra | 91 pares analisados; mediana \|r_s\| = 0.093; máximo em daily_screen_hours × daily_notifications (\|r_s\| = 0.648); 0 par(es) ≥ 0,65. |
| 5. Entrelaçamento Demográfico e Independência Global | Sintética | Independência generalizada mesmo com N = 7.000: apenas 2.2% dos 45 pares categóricos são associados (mediana V de Cramér = 0.024) e 11.4% dos numérica×categórica (mediana ε² = 0.0006). |
| 6. Identificadores Sequenciais e Colunas Derivadas | Sintética | Identificador sequencial perfeito sem lacunas: participant_id (P300000 → P306999). Além disso, 1 coluna(s) categórica(s) é(são) derivada(s) deterministicamente. |

## 4. Desafios e Limitações Comparativas

- **Consistência interna (*in-sample*), não validação externa:** As 4 referências ajudaram a refinar os limiares operacionais do pacote `protocolo/`; portanto, o acerto sobre elas verifica consistência interna, não desempenho fora da amostra.
- **Fator de confusão de tamanho amostral ($N$):** As referências reais têm $N = 481$ e $579$, enquanto as sintéticas têm $N = 5.000$ e $7.000$. Como os gatilhos sintéticos de taxa redonda (Critério 1) e independência global (Critério 5) exigem $N \ge 1.000$, eles nem poderiam disparar nas duas referências reais.
- **Heterogeneidade de instrumentos e escopo de nicho:** As bases variam de 15 a 118 colunas e misturam escalas Likert, instrumentos clínicos (PHQ-9/GAD-7) e variáveis contínuas simuladas. Aplicar a metodologia a outro domínio exige auditar previamente bases consolidadas daquele nicho (mínimo 2 reais + 2 sintéticas).
