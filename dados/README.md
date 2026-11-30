# Bases de dados do estudo

Os cinco arquivos CSV usados pelo estudo ficam nesta pasta. Os caminhos em
`configs/*.json` referenciam apenas o nome do arquivo; o motor procura o CSV no
diretório indicado por `--data-dir`, na pasta `dados/` do repositório e no
diretório atual.

| Arquivo | Papel no estudo | N | Natureza declarada |
| --- | --- | --- | --- |
| `smmh.csv` | *Social Media and Mental Health* (survey do Kaggle, autoria souvikahmed071) | 481 | Real (coleta por formulário) |
| `mental_health2425v8in.csv` | Base acadêmica UMD com PHQ-9 / GAD-7 | 579 | Real (instrumentos clínicos validados) |
| `mental_health_social_media_dataset.csv` | Base de referência sabidamente sintética | 5.000 | Sintética |
| `social_media_screentime_mental_health_2026.csv` | Base de *screentime* e saúde mental 2026 | 7.000 | Em auditoria |
| `Social_media_impact_on_life.csv` | Base de impacto das redes sociais na vida | 4.500 | Em auditoria |

As duas últimas bases são as que o auditor precisa classificar sem rótulo
prévio. A natureza "Em auditoria" é intencional: o veredito é produzido pelos
achados forenses, não pela configuração.

Os arquivos foram preservados exatamente como recebidos; nenhuma limpeza ou
imputação é feita antes da leitura. A ingestão usa `dtype="string"` e
`keep_default_na=False` para distinguir `""` de `"N/A"` e de códigos de
ausência declarados.
