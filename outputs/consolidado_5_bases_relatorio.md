# Relatório Comparativo de Auditoria Estatística (5 Bases)

Relatório gerado automaticamente pelo motor unificado do **Protocolo v2 (6 blocos + síntese forense)**.

## 1. Matriz Forense Executiva

| Base | Veredito (triagem) | N | Colunas | Cols c/ Vazios | Cols c/ N/A | Inválidos | % Repetição Perfil | Lacunas (Gaps) | Máx Contraste (p.p.) | Máx \|Spearman\| | Alertas Fortes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SMMH Real (Kaggle) | Sem indícios fortes — compatível com dados reais | 481 | 21 | 0 | 1 | 1 | 8.75 | 0 | 0.21 | 0.374 | 0 |
| UMD Real (Acadêmica) | Sem indícios fortes — compatível com dados reais | 579 | 118 | 7 | 3 | 0 | 2.07 | 0 | 2 | 0.378 | 0 |
| Sintética Ref. (Kaggle) | Indício forte de base sintética | 5000 | 15 | 0 | 0 | 0 | 16.22 | 3 | 0.22 | 0.999 | 6 |
| Screentime 2026 | Indício forte de base sintética | 7000 | 25 | 2 | 0 | 0 | 0.03 | 0 | 17.76 | 0.491 | 4 |
| Impact on Life | Indício forte de base sintética | 4500 | 16 | 2 | 0 | 0 | 0 | 0 | 7.55 | 0.796 | 3 |

> **Como ler o veredito:** é uma triagem pela contagem de alertas fortes (≥ 3 fortes = indício forte; 1–2 = indício moderado; 0 = sem indícios fortes). Não é prova de geração sintética: confira a explicação alternativa de cada achado e priorize os Blocos 1–5, que não dependem de fórmulas específicas da base.

## 2. Evidências Forenses e Explicações Alternativas por Base

### SMMH Real (Kaggle) (`smmh.csv` · N = 481)

- Nenhum sinal forte de geração sintética ou defeito estrutural foi disparado pelos limiares automáticos (padrão compatível com coleta humana sob os critérios auditados).

**Resumo do Bloco 6 — Consistência Interna:**

| verificação | n avaliável | divergências | % divergências |
| --- | --- | --- | --- |
| Usa redes == 'No' mas declara plataformas usadas | 3 | 3 | 100 |
| Idade < 45 marcada como Retired | 480 | 3 | 0.625 |

### UMD Real (Acadêmica) (`mental_health2425v8in.csv` · N = 579)

- Nenhum sinal forte de geração sintética ou defeito estrutural foi disparado pelos limiares automáticos (padrão compatível com coleta humana sob os critérios auditados).

**Resumo do Bloco 6 — Consistência Interna:**

| verificação | n avaliável | divergências | % divergências |
| --- | --- | --- | --- |
| PHQ-9: soma dos 9 itens == phq9_COMP | 579 | 0 | 0 |
| PHQ-9: phq9_COMP → phq9_severity | 579 | 0 | 0 |
| GAD-7: soma dos 7 itens == gad7_COMP | 579 | 0 | 0 |
| GAD-7: gad7_COMP → gad7_severity | 579 | 0 | 0 |

### Sintética Ref. (Kaggle) (`mental_health_social_media_dataset.csv` · N = 5,000)

- **[ATENÇÃO · 1. Qualidade · Qualidade/Ruído]** 0 células vazias, 0 códigos N/A e 0 inválidos em 5,000 registros.
  - *Explicação alternativa:* Pode refletir geração sintética limpa, mas também ocorre em formulários digitais com todos os campos obrigatórios e validação estrita na entrada ou pré-filtragem.

- **[FORTE · 2. Distribuições · Uniformidade]** Variável nominal 'Plataforma' (7 categorias) exibe entropia normalizada de 0.9999 (quase perfeitamente uniforme).
  - *Explicação alternativa:* Forte indício de sorteio equiprovável em gerador sintético; alternativamente, poderia ocorrer apenas em coleta estratificada por cotas rigidamente balanceadas.

- **[FORTE · 2. Distribuições · Lacunas (Gaps)]** Lacuna(s) interna(s) com 0% de frequência em 3 variável(is): Tempo diário de tela: [292, 311); Sono: [7.445, 7.54); Atividade física: [28.9, 30.8).
  - *Explicação alternativa:* Assinatura típica de amostragem por regimes separados ou regra condicional em gerador; em dados reais, exigiria um critério explícito de exclusão de faixa na seleção amostral.

- **[FORTE · 5. Associação · Fórmulas/Colinearidade]** Colinearidade quase determinística (|ρ| ≥ 0,95): Tempo diário de tela × Sono (ρ=-0.998); Tempo diário de tela × Atividade física (ρ=-0.999).
  - *Explicação alternativa:* Indica relação funcional direta entre variáveis geradas por equação com ruído mínimo; em bases reais, só ocorreria se duas colunas medissem a mesma grandeza em unidades distintas.

- **[FORTE · 6. Consistência · Fórmulas/Colinearidade]** Regra funcional exata confirmada: 'Fórmula exata: physical_activity_min == round(60 − 0,1 × tela)' (0/5000 divergências; 0.00%).
  - *Explicação alternativa:* Comprova dependência determinística entre colunas (típico de dataset sintético ou de colunas calculadas a partir de uma única fonte no pré-processamento).

- **[FORTE · 6. Consistência · Fórmulas/Colinearidade]** Regra funcional exata confirmada: 'Fórmula exata: |sleep_hours − round(9 − 0,005 × tela, 1)| ≤ 0,1' (0/5000 divergências; 0.00%).
  - *Explicação alternativa:* Comprova dependência determinística entre colunas (típico de dataset sintético ou de colunas calculadas a partir de uma única fonte no pré-processamento).

- **[FORTE · 6. Consistência · Fórmulas/Colinearidade]** Regra funcional exata confirmada: 'Razão fixa por plataforma: |redes − round(k_plat × tela)| ≤ 1' (0/5000 divergências; 0.00%).
  - *Explicação alternativa:* Comprova dependência determinística entre colunas (típico de dataset sintético ou de colunas calculadas a partir de uma única fonte no pré-processamento).

**Resumo do Bloco 6 — Consistência Interna:**

| verificação | n avaliável | divergências | % divergências |
| --- | --- | --- | --- |
| Fórmula exata: physical_activity_min == round(60 − 0,1 × tela) | 5000 | 0 | 0 |
| Fórmula exata: \|sleep_hours − round(9 − 0,005 × tela, 1)\| ≤ 0,1 | 5000 | 0 | 0 |
| Razão fixa por plataforma: \|redes − round(k_plat × tela)\| ≤ 1 | 5000 | 0 | 0 |
| Plausibilidade física: tela/60 + sono ≤ 24h | 5000 | 0 | 0 |

### Screentime 2026 (`social_media_screentime_mental_health_2026.csv` · N = 7,000)

- **[ATENÇÃO · 1. Qualidade · Qualidade/Ruído]** Ausências concentradas em apenas 2 campo(s) (Gênero: 1.00%, Sono médio: 1.50%).
  - *Explicação alternativa:* Compatível com injeção probabilística de NaN em base sintética, mas também pode resultar de perguntas sensíveis opcionais em um questionário com demais campos obrigatórios.

- **[FORTE · 4. Limites · Clipping Extremos]** Empilhamento acentuado nos extremos: Idade (piso=13): 6.27% (+4.53 p.p.); Escore de baixo humor (piso=0): 26.31% (+17.76 p.p.).
  - *Explicação alternativa:* Característico de truncamento algorítmico (clip) de distribuições simuladas; em escalas reais, parte do pico pode refletir efeito piso/teto natural (ex.: GPA 4,0 ou 0 sintomas).

- **[FORTE · 5. Associação · Sinal/Alvo]** Inversão de sinal em relação à direção esperada: Tempo diário de tela × Escore de baixo humor (ρ=-0.367, esperado: positive); Escore de ansiedade × Escore de baixo humor (ρ=-0.208, esperado: positive).
  - *Explicação alternativa:* Sugere erro de sinal na equação do gerador sintético ou codificação invertida não documentada na variável de desfecho.

- **[FORTE · 6. Consistência · Plausibilidade Demográfica]** Violação sistemática de plausibilidade: 'Plausibilidade demográfica: Idade < 16 com Full-time employed' em 221/7000 casos (3.16% do escopo; 3.16% da base).
  - *Explicação alternativa:* Forte indício de amostragem independente de colunas demográficas em gerador; em pesquisas humanas, erros de preenchimento costumam ser raros e dispersos.

- **[FORTE · 6. Consistência · Plausibilidade Demográfica]** Violação sistemática de plausibilidade: 'Plausibilidade demográfica: Idade < 45 marcada como Retired' em 212/7000 casos (3.03% do escopo; 3.03% da base).
  - *Explicação alternativa:* Forte indício de amostragem independente de colunas demográficas em gerador; em pesquisas humanas, erros de preenchimento costumam ser raros e dispersos.

**Resumo do Bloco 6 — Consistência Interna:**

| verificação | n avaliável | divergências | % divergências |
| --- | --- | --- | --- |
| wellbeing_band == faixas de max(ansiedade, baixo humor) [≤9, 10–16, ≥17] | 7000 | 0 | 0 |
| Plausibilidade demográfica: Idade < 16 com Full-time employed | 7000 | 221 | 3.157 |
| Plausibilidade demográfica: Idade < 45 marcada como Retired | 7000 | 212 | 3.029 |
| Plausibilidade física: daily_screen_hours + avg_sleep_hours ≤ 24h | 6895 | 0 | 0 |

### Impact on Life (`Social_media_impact_on_life.csv` · N = 4,500)

- **[ATENÇÃO · 1. Qualidade · Qualidade/Ruído]** Ausências concentradas em apenas 2 campo(s) (Estresse percebido: 1.02%, Desempenho acadêmico (GPA): 1.89%).
  - *Explicação alternativa:* Compatível com injeção probabilística de NaN em base sintética, mas também pode resultar de perguntas sensíveis opcionais em um questionário com demais campos obrigatórios.

- **[FORTE · 4. Limites · Clipping Extremos]** Empilhamento acentuado nos extremos: Índice de saúde mental (teto=98): 7.24% (+5.34 p.p.); Desempenho acadêmico (GPA) (teto=4): 8.00% (+7.55 p.p.).
  - *Explicação alternativa:* Característico de truncamento algorítmico (clip) de distribuições simuladas; em escalas reais, parte do pico pode refletir efeito piso/teto natural (ex.: GPA 4,0 ou 0 sintomas).

- **[FORTE · 5. Associação · Fórmulas/Colinearidade]** 5 pares distintos atingem |Spearman| ≥ 0,65 (máximo: Uso diário × Índice de saúde mental, |ρ|=0.796).
  - *Explicação alternativa:* Padrão típico de gerador estrutural em cadeia com baixo ruído; em estudos observacionais reais, correlações simultâneas tão altas exigiriam estratos extremos.

- **[FORTE · 6. Consistência · Sinal/Alvo]** Alvo reconstruído em 99.31% por fórmula linear composta: 'Overall_Impact ≈ 0,35 MHI/100 + 0,35 (40−PSS)/40 + 0,30 GPA/4 [0,50; 0,667]' (30/4369 bordas).
  - *Explicação alternativa:* Indica que o rótulo-alvo foi derivado diretamente das variáveis preditoras (risco de vazamento de alvo em ML), seja no gerador sintético ou no pós-processamento.

- **[ATENÇÃO · 6. Consistência · Plausibilidade Demográfica]** Inconsistência demográfica moderada: 'Plausibilidade demográfica: High School com Idade > 19' em 82/4500 casos (1.82% da base).
  - *Explicação alternativa:* Pode refletir alunos com atraso escolar/educação de adultos ou cauda de distribuição simulada sem truncamento por faixa etária.

**Resumo do Bloco 6 — Consistência Interna:**

| verificação | n avaliável | divergências | % divergências |
| --- | --- | --- | --- |
| Overall_Impact ≈ 0,35 MHI/100 + 0,35 (40−PSS)/40 + 0,30 GPA/4 [0,50; 0,667] | 4369 | 30 | 0.687 |
| Plausibilidade demográfica: High School com Idade > 19 | 4500 | 82 | 1.822 |
| Plausibilidade física: Uso diário + Duração do sono ≤ 24h | 4500 | 0 | 0 |
