# Dossiê de Treino do Verificador Universal

Janela = 300 linhas contíguas · 60 janelas por base · regularização C = 0.03 · semente = 42.

## 1. Bases rotuladas

| base | arquivo | rótulo | janelas | P(sintética) no treino | evidências → sintética | evidências → real |
| --- | --- | --- | --- | --- | --- | --- |
| SMMH Real (Kaggle) | smmh.csv | VERDADEIRA (coleta real) | 60 | 0.087 | 0 | 4 |
| UMD Real (Acadêmica) | mental_health2425v8in.csv | VERDADEIRA (coleta real) | 60 | 0.089 | 0 | 2 |
| Sintética Ref. (Kaggle) | mental_health_social_media_dataset.csv | FALSA (sintética) | 60 | 0.86 | 1 | 0 |
| Screentime 2026 | social_media_screentime_mental_health_2026.csv | FALSA (sintética) | 60 | 0.964 | 9 | 0 |

## 2. O que o modelo aprendeu

Pesos da regressão logística sobre atributos padronizados (divididos pelo desvio-padrão do treino). O sinal de cada peso é restrito à direção prevista pela teoria forense; peso 0 significa que os dados de treino não sustentaram aquele atributo na direção teórica.

| atributo | direção teórica | peso aprendido |
| --- | --- | --- |
| Colinearidade máxima | ↑ sintética | 0.588 |
| Colunas decimais | ↑ sintética | 0.551 |
| Associação categórica | ↑ real | -0.453 |
| Variantes de grafia | ↑ real | -0.361 |
| Ausência estruturada | ↑ real | -0.361 |
| Respostas múltiplas | ↑ real | -0.361 |
| Uniformidade categórica | ↑ sintética | 0.283 |
| Identificador sequencial | ↑ sintética | 0.151 |
| Empilhamento nos extremos | ↑ sintética | 0.15 |
| Forma gaussiana | ↑ sintética | 0.145 |
| Ausência pontual | ↑ sintética | 0.092 |
| Categorias raras | ↑ real | -0.066 |
| Arredondamento humano | descritivo | 0 |
| Pares independentes | ↑ sintética | 0 |
| Correlação mediana | descritivo | 0 |
| Uniformidade discreta | ↑ sintética | 0 |
| Dependência da ordem | ↑ real | 0 |

Intercepto: -0.037.

## 3. Perfil médio de cada base (média das janelas)

| atributo | SMMH Real (Kaggle) | UMD Real (Acadêmica) | Sintética Ref. (Kaggle) | Screentime 2026 |
| --- | --- | --- | --- | --- |
| Ausência pontual | 0.008 | 0.004 | 0 | 0.08 |
| Ausência estruturada | 0 | 0.072 | 0 | 0 |
| Colunas decimais | 0 | 0 | 0.1 | 0.143 |
| Forma gaussiana | 0 | 0.012 | 0.003 | 0.649 |
| Empilhamento nos extremos | 0.221 | 0.681 | 0.538 | 1.615 |
| Arredondamento humano | -0.014 | 0.045 | 0.009 | 0.003 |
| Uniformidade categórica | 0.614 | 0.584 | 0.659 | 0.866 |
| Categorias raras | 0.641 | 0.168 | 0.411 | 0.043 |
| Variantes de grafia | 0.143 | 0 | 0 | 0 |
| Respostas múltiplas | 0.286 | 0 | 0 | 0 |
| Correlação mediana | 0.298 | 0.041 | 0.798 | 0.087 |
| Pares independentes | 0.101 | 0.597 | 0 | 0.334 |
| Colinearidade máxima | 0.668 | 0.476 | 0.999 | 0.643 |
| Dependência da ordem | 0.11 | 0.03 | 0.488 | 0.004 |
| Uniformidade discreta | 0.501 | 0.058 | 0 | 0 |
| Identificador sequencial | 0 | 0 | 0 | 1 |
| Associação categórica | 0.546 | 0.8 | 0.289 | 0.013 |

## 4. Validação cruzada leave-one-dataset-out

O modelo é reajustado sem uma base inteira e precisa classificar essa base inédita. Com apenas duas bases por classe, cada rodada treina com **uma** base daquela classe, então o teste é severo: ele mede se o padrão de uma base basta para reconhecer a outra.

| base retirada | rótulo real | P(sintética) | acerto por janela | % janelas → centroide sintético | previsto | acertou |
| --- | --- | --- | --- | --- | --- | --- |
| SMMH Real (Kaggle) | real | 0.429 | 1 | 0 | real | True |
| UMD Real (Acadêmica) | real | 0.366 | 1 | 1 | real | True |
| Sintética Ref. (Kaggle) | sintetica | 0.138 | 0 | 0 | real | False |
| Screentime 2026 | sintetica | 0.985 | 1 | 1 | sintetica | True |

Acerto leave-one-dataset-out: **3/4**. Erros aqui indicam que uma base usa uma assinatura que a outra base da mesma classe não tem (ex.: um gerador com fórmulas determinísticas e outro com ruído gaussiano). Por isso o laudo de verificação não depende só do modelo: ele cruza o modelo com as evidências de base inteira e com o Protocolo v2.
