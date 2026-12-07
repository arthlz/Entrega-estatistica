# Protocolo estatístico para comparar bases reais e sintéticas
## 1. Ausências, validade e repetição

Para a variável $j$, seja $N$ o total de linhas, $a_j$ o número de ausências comuns, $s_j$ o número de saltos de questionário documentados, $m_j=a_j+s_j$ e $v_j$ o número de valores inválidos entre os presentes. As proporções e a contagem válida são

$$
p_{\text{ausentes},j}=\frac{m_j}{N},\qquad
p_{\text{saltos},j}=\frac{s_j}{N},\qquad
p_{\text{inválidos},j}=\frac{v_j}{N-m_j},\qquad
n_j=N-m_j-v_j.
$$

Para as linhas inteiras, $u_{\text{linhas}}$ é o número de linhas distintas, computado sobre o conteúdo tabular lido. Para a repetição substantiva, $n_P$ conta os registros completos nos campos configurados e $u_P$ conta os perfis distintos entre eles. As proporções são

$$
p_{\text{linhas repetidas}}=\frac{N-u_{\text{linhas}}}{N},\qquad
p_{\text{perfis repetidos}}=\frac{n_P-u_P}{n_P}.
$$

A contagem considera apenas ocorrências além da primeira. Campos técnicos, como ID e carimbo de tempo, ficam fora do perfil substantivo. Uma taxa de inválidos ou de perfis com denominador zero fica indisponível.

**Justificativa.** Padrões de preenchimento, códigos fora do domínio e repetição ajudam a identificar como a tabela foi construída ou tratada. Um questionário curto, com poucas categorias, pode produzir perfis idênticos de pessoas diferentes. Para comparar taxas de repetição, use campos, granularidade e tamanhos de conjunto suficientemente próximos. Um mesmo indivíduo também pode aparecer em várias linhas se essa for a unidade do estudo.

## 2. Frequências e distribuições

Para a categoria, o valor ou a classe $k$, use a frequência $f_k$, a proporção empírica $p_k$ e, para ordinais, a frequência relativa acumulada $F_k$.

$$
f_k=\sum_{i=1}^{n}\mathbf 1(x_i\in C_k),\qquad
p_k=\frac{f_k}{n},\qquad
F_k=\sum_{h\leq k}p_h.
$$

O notebook apresenta $100p_k$ em porcentagem. O histograma usa intervalos fechados à esquerda e abertos à direita, salvo o último, que inclui o extremo direito. As barras representam porcentagens por classe. Em uma comparação direta, fixe os mesmos limites de classe na mesma unidade de medida. A tabela inclui também a classe ou categoria mais frequente e o número de valores distintos.

O boxplot mostra a mediana e a caixa entre $Q_1$ e $Q_3$. As cercas para os pontos extremos são $Q_1-1{,}5\,\mathrm{IIQ}$ e $Q_3+1{,}5\,\mathrm{IIQ}$. Os limites dos bigodes são os valores observados mais externos dentro dessas cercas.

**Justificativa.** A distribuição evidencia picos, lacunas, valores arredondados e concentração de respostas. Os gráficos ajudam a decidir quais padrões merecem olhar mais próximo. Faixas de resposta, poucos níveis de uma escala e limites físicos também produzem concentrações esperadas. Por isso, um pico tem de ser interpretado com a resolução do campo e o desenho da medida.

## 3. Posição e variabilidade

Para uma medida quantitativa com $n$ valores válidos, calcule

$$
\bar x=\frac{1}{n}\sum_{i=1}^{n}x_i,\qquad
s=\sqrt{\frac{\sum_{i=1}^{n}(x_i-\bar x)^2}{n-1}}\quad(n\ge2),\qquad
\mathrm{IIQ}=Q_{0,75}-Q_{0,25}.
$$

Com a série quantitativa ordenada e posições a partir de 1, tome $h=1+(n-1)p$, $k=\lfloor h\rfloor$, $\gamma=h-k$ e $Q_p=x_{(k)}+\gamma(x_{(k+1)}-x_{(k)})$. Quando $h$ é inteiro, $Q_p=x_{(h)}$. Use $p=0{,}25$, $0{,}50$ e $0{,}75$ para $Q_1$, mediana e $Q_3$. Para ordinais, o quantil é a primeira categoria cuja proporção acumulada alcança $p$, isto é, $Q_p=\min\{c_k:F_k\ge p\}$, considerando a ordem do instrumento.

**Justificativa.** Média, mediana, quartis e dispersão resumem a forma observada nos gráficos. Dispersão inesperadamente baixa pode indicar pouco ruído, limites impostos, seleção do público ou instrumento de baixa resolução. A média de um escore de ansiedade e a média de um índice de bem-estar só têm comparação substantiva quando medem o mesmo construto em escalas compatíveis. Os quartis das respostas ordinais são reportados como categorias.

## 4. Concentração no piso e no teto

Para um extremo $L$, calcule $p(L)=f(L)/n$. Use o limite declarado no dicionário quando existir e identifique explicitamente um extremo calculado do arquivo como observado. Para uma variável quantitativa, use cinco posições vizinhas determinadas pela resolução conhecida $\delta$, incluindo posições com frequência zero.

$$
\Delta_{\max}=p(L)-\frac{1}{5}\sum_{j=1}^{5}p(L-j\delta),\qquad
\Delta_{\min}=p(L)-\frac{1}{5}\sum_{j=1}^{5}p(L+j\delta).
$$

O notebook multiplica os contrastes por 100 para expressá-los em pontos percentuais. O contraste fica indisponível quando falta a resolução ou quando as cinco posições extrapolariam o intervalo. Para ordinais, são calculadas apenas as frequências na primeira e na última categoria da escala.

**Justificativa.** Quando um processo empurra valores acima de um limite para o próprio limite, pode surgir um salto local de frequência. Um salto também pode vir da forma do questionário, de arredondamento ou de uma edição posterior. Por exemplo, se 12% dos valores estão no teto e cada um dos cinco vizinhos tem 2%, o contraste é de 10 pontos percentuais. O resultado descreve o tamanho do salto e orienta a consulta ao dicionário.

## 5. Associação entre uso e saúde mental

Use pares completos de variáveis quantitativas ou ordinais. Seja $R_i$ o posto de $x_i$ e $S_i$ o posto de $y_i$, com média dos postos nos empates. O coeficiente de Spearman é

$$
r_s=\frac{\sum_{i=1}^{n}(R_i-\bar R)(S_i-\bar S)}
{\sqrt{\sum_{i=1}^{n}(R_i-\bar R)^2\sum_{i=1}^{n}(S_i-\bar S)^2}}.
$$

O protocolo exige pelo menos três pares válidos e variação em ambas as medidas. O gráfico de dispersão mostra dois quantitativos, e o boxplot por faixa mostra a variação da medida quantitativa em cada categoria ordinal. Para duas ordinais, a tabela cruzada mostra contagens $f_{k\ell}$ e proporções por linha $p_{\ell\mid k}=f_{k\ell}/\sum_j f_{kj}$, quando há observações na linha.

**Justificativa.** Spearman mede direção e intensidade da associação monotônica e permite incluir respostas ordenadas sem supor distâncias iguais entre as categorias. Uma associação muito forte ou quase regular pode decorrer de uma regra de geração, de um indicador calculado com os próprios preditores ou de um padrão observado no público. Antes da comparação, confira se as escalas têm direção equivalente, se há muitos empates e se o indicador é independente em sua construção.

## 6. Teste bilateral por permutação (opcional)

Escolha previamente um par, por exemplo tempo de uso × estresse. A hipótese nula é de independência entre as duas medidas, sob um desenho que permite permutar os valores de uma delas entre as linhas. Preserve os valores marginais e embaralhe apenas o pareamento $B=1\,999$ vezes, usando semente fixa. Calcule

$$
p=\frac{1+\sum_{b=1}^{B}\mathbf 1\!\left(|r_s^{(b)}|\ge|r_s^{\mathrm{obs}}|\right)}{B+1}.
$$

**Justificativa.** O teste avalia quão extremo é o coeficiente observado frente aos pareamentos gerados sob a hipótese nula. Interprete $p$ com o coeficiente e o número de pares válidos. Dados com registros repetidos da mesma pessoa ou dependência entre linhas exigem um desenho que preserve essa estrutura. Se a permutabilidade estiver indefinida, use a análise descritiva. O valor-p se refere à hipótese de associação interna à base. [Orientação da American Statistical Association sobre valores-p](https://www.amstat.org/asa/files/pdfs/p-valuestatement.pdf)

## Como reunir os resultados

Monte um quadro por referência e compare cada sinal pelo tipo de variável e de instrumento. Registre quais padrões aparecem nas duas bases de cada origem, quais aparecem em apenas uma e quais admitem uma explicação ligada à medição. Descreva as exceções e as análises indisponíveis. Correlações, concentrações e frequências correlatas podem refletir a mesma característica e devem ser discutidas em conjunto.

Quatro referências dão suporte a uma comparação exploratória. Milhares de linhas aumentam a informação sobre cada arquivo, enquanto o número de referências independentes permanece quatro. Uma probabilidade calibrada de classificação exigiria mais bases e validação externa. Na etapa posterior, fixe os critérios antes da aplicação formal e registre que o alvo já passou por uma exploração preliminar.
