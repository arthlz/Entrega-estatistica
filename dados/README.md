# Bases de dados do estudo

Os cinco arquivos CSV usados pelo estudo ficam nesta pasta. Os caminhos em
`configs/*.json` e `configs/treino/manifesto.json` referenciam apenas o nome do arquivo; o motor procura o CSV no
diretório indicado por `--data-dir`, na pasta `dados/` do repositório e no
diretório atual.

| Arquivo | Papel no estudo | N | Rótulo |
| --- | --- | --- | --- |
| `smmh.csv` | *Social Media and Mental Health* (survey do Kaggle, autoria souvikahmed071) | 481 | Treino — **verdadeira** |
| `mental_health2425v8in.csv` | Base acadêmica UMD com PHQ-9 / GAD-7 | 579 | Treino — **verdadeira** |
| `mental_health_social_media_dataset.csv` | Base de referência sabidamente sintética | 5.000 | Treino — **falsa** |
| `social_media_screentime_mental_health_2026.csv` | Base de *screentime* e saúde mental 2026 | 7.000 | Treino — **falsa** |
| `Social_media_impact_on_life.csv` | Base de impacto das redes sociais na vida | 4.500 | **Alvo** — classificada como falsa (P = 0,999) |

As quatro primeiras bases estão rotuladas em `configs/treino/manifesto.json` e são
as únicas que o verificador usa para aprender. A base alvo
(`Social_media_impact_on_life.csv`) não participa do treino: o veredito sobre ela vem
do modelo, dos testes forenses e do Protocolo v2 (laudo em
`outputs/verificacao_Social_media_impact_on_life_laudo.md`).

Os arquivos foram preservados exatamente como recebidos; nenhuma limpeza ou
imputação é feita antes da leitura. A ingestão usa `dtype="string"` e
`keep_default_na=False` para distinguir `""` de `"N/A"` e de códigos de
ausência declarados.
