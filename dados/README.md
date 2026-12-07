# Bases de Dados do Estudo

Os cinco arquivos CSV originais utilizados no projeto ficam preservados nesta pasta sem qualquer modificação, limpeza ou imputação prévia. A leitura é feita preservando strings literais (`dtype="string"` e `keep_default_na=False`) para distinguir células vazias (`""`), códigos `"N/A"` e valores inválidos.

| Arquivo | Papel no protocolo | N | Origem comprovada / situação |
| --- | --- | ---: | --- |
| `smmh.csv` | Referência 1 — *Social Media and Mental Health* (Kaggle, souvikahmed071) | 481 | **Real** (pesquisa online com humanos) |
| `mental_health2425v8in.csv` | Referência 2 — Base acadêmica UMD com instrumentos clínicos PHQ-9 / GAD-7 | 579 | **Real** (coleta universitária nos EUA) |
| `mental_health_social_media_dataset.csv` | Referência 3 — Base tabular sintética com relações determinísticas | 5.000 | **Sintética** (gerador por regras) |
| `social_media_screentime_mental_health_2026.csv` | Referência 4 — Base sintética de *screentime* e saúde mental 2026 | 7.000 | **Sintética** (gerador independente + clipping) |
| `Social_media_impact_on_life.csv` | **Base alvo** a ser diagnosticada pelo protocolo automatizado | 4.500 | **Alvo** (avaliada pelos 6 critérios *a priori*) |

As quatro primeiras bases estão listadas manualmente em [`configs/referencias.json`](../configs/referencias.json) e possuem análises estatísticas individuais completas nos notebooks em [`notebooks/`](../notebooks/). A quinta base (`Social_media_impact_on_life.csv`) é mantida como conjunto alvo para aplicação do protocolo automatizado (`python cli.py avaliar`).
