# Modelagem e metodologia experimental — AcmeTech

## 1. Definição do problema e escopo

O problema consiste na precificação simultânea de uma carteira de cotações industriais B2B, sob incerteza comercial, cambial e de demanda regular, respeitando restrições produtivas e comerciais. O objetivo é maximizar a contribuição econômica esperada da carteira, integrando custo industrial, probabilidade de aceite e capacidade produtiva residual.

Integração de Dados (ID) deverá disponibilizar custos, informações de capacidade e demanda regular de uma fonte externa simulada. Sistemas Distribuídos (SD) deverá servir a regressão logística de aceite. Otimização de Sistemas (OS) deverá escolher conjuntamente os preços. Esta fundamentação é preliminar: não representa modelo treinado, algoritmo implementado ou experimento executado.

A unidade decisória é uma cotação de um SKU, com quantidade fixa e aceite integral ou recusa. Considera-se um horizonte produtivo comum previamente definido, com início, fim e duração registrados. Preços e custos são expressos em BRL por unidade de produto, na mesma base de tributos e descontos, a especificar. Capacidade e demanda devem se referir à mesma máquina, unidade e horizonte.

A carteira é congelada em um instante de decisão. Não se pressupõem parcelamento do aceite, roteamento alternativo, competição entre propostas do mesmo cliente ou reagendamento entre períodos. Esses mecanismos exigiriam extensões da formulação.

## 2. Dados, variáveis e geração sintética

### 2.1. Cadastro preservado

Os dados abaixo correspondem ao [catálogo existente](../pipelines/popular_catalogo.py), sem alterações de SKU, máquina ou parâmetros cadastrados. São valores sintéticos do protótipo, não estimativas industriais validadas.

| SKU | Produto | Máquina | Produtividade nominal (unid./h) | Material (BRL/unid.) | MOD cadastrada (BRL/unid.) | Margem cadastrada |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| SKU-100 | Resina Base Tipo A | M-01 — Extrusora Linha A | 120 | 12,40 | 2,10 | 18% |
| SKU-200 | Composto Polimérico B | M-02 — Misturador Industrial B | 200 | 18,90 | 1,75 | 20% |
| SKU-300 | Solvente Técnico C | M-03 — Envasadora Automática C | 350 | 7,80 | 0,95 | 15% |

As coleções `maquinas` e `custos_sku` contêm o cadastro operacional e o vínculo SKU–máquina. As tarifas existentes são 0,85 BRL/kWh para M-01 e M-02 e 0,82 BRL/kWh para M-03. Cada máquina possui quatro sensores. Os campos de custos ainda não formam um CPV consolidado nem demonstram quais parcelas são incrementais.

### 2.2. Dicionário conceitual

Os nomes matemáticos são conceituais; não definem alterações de esquema nesta etapa.

| Dado | Representação | Unidade ou domínio | Disponibilidade e uso previstos |
| --- | --- | --- | --- |
| Identificador, SKU e máquina | ID da cotação, SKU, máquina | Chaves cadastrais | Rastreabilidade e associação produtiva; SKU/máquina já cadastrados |
| Quantidade cotada | $q_i$ | Unidades do SKU, positiva | Conhecida na emissão; parâmetro fixo |
| Preço unitário ofertado | $p_i$ | BRL/unidade, positivo | Atributo histórico e variável de decisão para novas cotações |
| Segmento do cliente | $s_i$ | Categoria | Conhecido antes da emissão; atributo candidato |
| Histórico de aceite anterior | $h_i$ | Taxa em $[0,1]$ e contagem | Somente propostas com desfecho conhecido antes da cotação |
| Referência de mercado | $p_i^{ref}$ | BRL/unidade, positiva | Fonte sintética com data de referência e regra de comparabilidade |
| Exposição cambial dos insumos | $a_s$, $e_t$ | Fração importada em $[0,1]$; BRL/USD | Planejada por SKU e cenário; usada na estimativa de custo |
| Demanda regular prevista | $\widehat D_{regular,m}$ | Unidades no horizonte por máquina | Fonte externa simulada, independente da carteira em otimização |
| Capacidade nominal e efetiva | $C_{nominal,m}$, $C_{efetiva,m}$ | Unidades no horizonte | Derivadas de produtividade, horas e eficiência |
| Capacidade normal | $Q_{normal,m}$ | Unidades na base temporal do rateio | Referência de produção normal para apropriação contábil |
| Custos industriais | $CPV_{u,i}$, $c_i$ | BRL/unidade | CPV por absorção e custo incremental, identificados separadamente |
| Aceite da cotação | $Y_i$ | $\{0,1\}$ | Variável resposta: 1 para aceite e 0 para recusa após desfecho |

Cotações sem desfecho conhecido não devem ser rotuladas automaticamente como recusas. Registrar emissão, validade e data do desfecho. O histórico de clientes novos requer uma regra de inicialização estimada apenas no treinamento.

### 2.3. Protocolo de geração reproduzível

A geração comercial e industrial adicional deverá ser implementada com sementes registradas, configuração versionada, identificadores estáveis e datas de referência explícitas. As distribuições de quantidades, segmentos, referências de mercado, eficiência, demanda e câmbio serão hipóteses experimentais documentadas; não há valores definitivos para esses parâmetros.

O protocolo deverá registrar tamanho da carteira, horizonte, versões do gerador e das dependências, sementes de cada etapa, critérios de qualidade e separação temporal. Um mecanismo sintético poderá gerar $Y_i$ por uma distribuição de Bernoulli cuja probabilidade dependa negativamente do preço relativo e de atributos comerciais. Seus coeficientes serão premissas do gerador, distintos dos coeficientes estimados pelo modelo. Não se deve fornecer a probabilidade latente como atributo de treinamento.

Além de um cenário compatível com a regressão logística, deverão ser previstos cenários de especificação imperfeita e dependência entre aceites. Isso permite investigar a sensibilidade a hipóteses favoráveis ao estimador, sem alegar representatividade comercial real.

O simulador de telemetria atual utiliza aleatoriedade sem semente configurável e probabilidade de anomalia fixa em `0.05`. A geração reproduzível descrita é um requisito futuro. Permanecem pendentes a validação da idempotência da Bronze e a parametrização da taxa de anomalias.

## 3. Modelagem de custos industriais

### 3.1. CPV unitário preliminar

Como aproximação unitária do custo industrial por absorção dos produtos vendidos, considera-se:

$$
CPV_u = MP_u + MOD_u + Energia_u + CIF_u.
$$

$MP_u$ representa matéria-prima; $MOD_u$, mão de obra direta; $Energia_u$, energia apropriada; e $CIF_u$, custos indiretos de fabricação. Cada parcela deve ter origem, período e critério de apropriação identificados, evitando incluir energia ou mão de obra novamente em CIF. Despesas comerciais e financeiras não são automaticamente custos de fabricação.

A componente fixa dos custos indiretos será apropriada preliminarmente por:

$$
CIF_u = \frac{CIF_{fixo}}{Q_{normal}}, \qquad Q_{normal}>0.
$$

Numerador e denominador devem cobrir a mesma base temporal e centro de custo. A capacidade normal corresponde à produção média esperada em condições normais, considerando manutenção planejada. A ociosidade não justifica elevar o custo fixo unitário por redução arbitrária do denominador; custos fixos não alocados devem ser identificados separadamente. Essa distinção segue o tratamento de custos de transformação e capacidade normal dos parágrafos 12–13 da [NZ IAS 2, equivalente à IAS 2, publicada pelo XRB](https://standards.xrb.govt.nz/standards-navigator/nz-ias-2/).

A fórmula isola CIF fixo como simplificação do projeto. Caso se incluam CIF variáveis, sua apropriação deverá ser definida separadamente. O vínculo atual de um SKU por máquina permite uma aproximação por centro; futuros produtos compartilhando recursos exigirão direcionadores de rateio coerentes.

### 3.2. Energia e custo incremental

A telemetria `consumo_kw` mede potência. A estimação energética deverá integrar potência no tempo, por exemplo:

$$
E_{m,t} \approx \sum_k P_{m,k}\Delta h_k,
\qquad
Energia_{u,m,t}=\frac{E_{m,t}\,T_{m,t}}{Q_{produzida,m,t}},
$$

com $P$ em kW, $\Delta h$ em horas, $E$ em kWh, tarifa $T$ em BRL/kWh e produção positiva em unidades. Amostragem, lacunas, anomalias e alinhamento temporal precisam ser tratados. Produção nula impede a divisão e deve gerar tratamento de qualidade, não custo unitário arbitrário.

O **CPV contábil** representa o custo apropriado por absorção. O **custo incremental relevante**, $c_i$, corresponde ao custo adicional decorrente do aceite da cotação no horizonte, com critério de evitabilidade documentado. Custos fixos já comprometidos, inclusive salários fixos e CIF apropriados, não são automaticamente variáveis evitáveis. Energia adicional, matéria-prima e eventuais horas extras devem ser avaliadas conforme suas hipóteses econômicas.

A função objetivo utilizará $c_i$, não o CPV integral por substituição automática. O CPV continuará disponível para análise contábil e definição de pisos comerciais. Custos adicionais por degraus, preparação de máquina ou horas extras podem invalidar a hipótese de $c_i$ unitário constante e exigem outra formulação. O valor otimizado não representa lucro líquido contábil.

### 3.3. Exposição cambial

Como hipótese de sensibilidade, a parcela importada da matéria-prima de um SKU $s$ poderá ser atualizada por:

$$
MP_{u,s}(e_t)=MP_{u,s}^{0}
\left[(1-a_s)+a_s\frac{e_t}{e_0}\right],
\qquad 0\leq a_s\leq1,\quad e_t,e_0>0.
$$

$a_s$ é a fração do custo-base exposta ao dólar; $e_t$ e $e_0$ são taxas em BRL/USD. A expressão pressupõe preço externo constante e repasse cambial proporcional apenas sobre essa parcela. Tributos, frete, estoques e proteção cambial não estão modelados implicitamente.

Serão avaliados cenários de apreciação, referência e depreciação cambial, com amplitudes a definir e registrar. Não se exige um modelo próprio de previsão do dólar. Na formulação inicial, cada cenário fixa o custo antes da otimização; uma combinação ponderada exigirá probabilidades de cenário justificadas.

## 4. Capacidade produtiva e demanda regular

### 4.1. Definições e unidades

| Conceito | Definição operacional | Uso |
| --- | --- | --- |
| Nominal | Potencial teórico na produtividade nominal e nas horas programadas, antes das perdas: $C_{nominal}=rH$ | Referência física |
| Efetiva | Produção factível após perdas representadas por eficiência: $C_{efetiva}=rH\eta$ | Orçamento produtivo do horizonte |
| Normal | Produção média esperada sob condições normais em uma base temporal compatível com CIF fixo | Denominador de apropriação contábil |
| Residual | Capacidade efetiva descontada da demanda regular prevista | Limite disponível para a carteira de cotações |

Para cada máquina $m$ e período:

$$
C_{efetiva,m}=r_m\,H_m\,\eta_m,
\qquad
C_{residual,m}=C_{efetiva,m}-\widehat D_{regular,m},
$$

em que $r_m$ está em unidades/hora, $H_m$ em horas programadas e $\eta_m\in[0,1]$ é o fator de eficiência. Horas e eficiência ainda precisam ser especificadas; a produtividade nominal já consta no cadastro. Não se deve descontar duas vezes a mesma perda em $H_m$ e $\eta_m$. A capacidade residual **não será denominador do CPV**.

A demanda regular prevista será inicialmente obtida de uma fonte externa simulada. Sua produção não requer desenvolver forecasting. O conjunto de cotações em otimização deve ser excluído dessa previsão, inclusive quando uma cotação mudar de estado para pedido firme entre execuções. Registrar a composição da previsão e o instante da carteira evita dupla contagem. XGBoost permanece como extensão opcional, sem compromisso de implementação.

### 4.2. Déficits e heterogeneidade

Se $C_{residual,m}<0$, há déficit anterior à carteira; ele deve ser registrado e encaminhado para decisão de capacidade ou compromissos, sem truncamento silencioso para zero. Se $C_{residual,m}=0$, uma carteira com quantidades positivas e probabilidades logísticas estritamente positivas pode ser inviável mesmo nos preços máximos.

A formulação inicial soma unidades apenas dentro de cada máquina, preservando o vínculo atual de um SKU por máquina. Não se somam unidades de SKUs distintos como se fossem intercambiáveis entre máquinas. Se uma máquina produzir itens com tempos diferentes, será necessário converter a restrição para horas ou unidades equivalentes, com coeficientes técnicos explícitos.

## 5. Modelagem preditiva do aceite

### 5.1. Regressão logística multivariada

A variável resposta é $Y_i\in\{0,1\}$. Uma especificação candidata usa preço relativo $\rho_i=p_i/p_i^{ref}$ e contexto $x_i$ conhecido na emissão:

$$
z_i=\beta_0+\beta_p\rho_i+\boldsymbol\beta_x^\top\phi(x_i),
\qquad
\widehat P_i(p_i,x_i)=\sigma(z_i)=\frac{1}{1+e^{-z_i}}.
$$

Quantidade, SKU, segmento e histórico de aceite são atributos candidatos; a referência de mercado permite comparar preços relativos. A exposição cambial atua inicialmente no custo; sua inclusão preditiva ou a da capacidade requer justificativa de informação disponível ao cliente e avaliação experimental. A regressão logística estima probabilidades condicionais por uma transformação sigmoide do preditor linear, conforme a [documentação oficial de modelos lineares do scikit-learn](https://scikit-learn.org/stable/modules/linear_model.html#logistic-regression).

Variáveis categóricas deverão receber codificação apropriada, como one-hot com categoria de referência e tratamento de categorias desconhecidas. Imputação, transformação de quantidade, padronização e regularização serão avaliadas no conjunto de desenvolvimento. O pipeline de treinamento deverá ser o mesmo utilizado na inferência.

### 5.2. Relação entre preço e aceite

Na especificação acima, mantendo $x_i$ e $p_i^{ref}>0$ constantes:

$$
\frac{\partial\widehat P_i}{\partial p_i}
=\frac{\beta_p}{p_i^{ref}}\widehat P_i(1-\widehat P_i).
$$

Espera-se $\beta_p<0$. A propriedade deverá ser verificada pelo coeficiente estimado e por varreduras de preço no domínio comercial, por SKU e segmento. Interações ou outras transformações do preço exigirão verificar a derivada completa. A regressão logística irrestrita não impõe automaticamente esse sinal; sinal incompatível deve motivar diagnóstico, revisão de especificação ou estimação com restrições justificadas.

Uma relação estimada em dados observacionais não demonstra elasticidade causal de preço. Mesmo em dados sintéticos, o otimizador não deve explorar preços fora do domínio de suporte avaliado sem reportar extrapolação.

### 5.3. Vazamento, avaliação e reprodutibilidade

Separar treinamento, validação e teste por tempo de emissão, respeitando a disponibilidade do desfecho em cada corte. O histórico de aceite deverá usar apenas observações com resultado já conhecido; não poderá incorporar o próprio $Y_i$ ou informações futuras. Duplicatas e versões da mesma proposta não devem atravessar os cortes. Preprocessamento e seleção de atributos devem ser ajustados somente no treinamento; pipelines ajudam a preservar essa separação. Essas práticas seguem a [documentação oficial sobre vazamento de dados do scikit-learn](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage).

Registrar partições, sementes, atributos, versões do estimador e configuração. Ajustar hiperparâmetros e eventual calibração sem reutilizar o teste final. A avaliação incluirá log loss, Brier Score, ROC-AUC e curvas de calibração, globalmente e por grupos com amostra suficiente. Boa discriminação não implica probabilidades calibradas; Brier Score e log loss também refletem aspectos além da calibração. A comparação por faixas de probabilidade deve acompanhar esses escores, conforme a [documentação oficial de calibração do scikit-learn](https://scikit-learn.org/stable/modules/calibration.html).

## 6. Formulação matemática preliminar

### 6.1. Notação

O índice temporal é omitido nas equações abaixo porque cada execução corresponde a um único horizonte e cenário de custo. Execuções de períodos diferentes devem manter suas próprias entradas e versões.

| Símbolo | Natureza | Definição e unidade |
| --- | --- | --- |
| $i\in I=\{1,\ldots,n\}$ | Índice | Cotação da carteira congelada |
| $m\in M$; $I_m\subseteq I$ | Índice e conjunto | Máquina e cotações associadas a ela |
| $q_i>0$ | Parâmetro | Quantidade fixa, em unidades do SKU |
| $p_i>0$; $\mathbf p$ | Decisão | Preço unitário e vetor de preços, em BRL/unidade |
| $c_i$ | Parâmetro | Custo incremental unitário no cenário, em BRL/unidade |
| $b_i$ | Parâmetro | Base de custo do piso de margem comercial, em BRL/unidade |
| $\mu_i\in[0,1)$ | Parâmetro | Margem mínima sobre receita |
| $\underline p_i$, $\overline p_i$ | Parâmetros | Limites comerciais unitários, em BRL/unidade |
| $x_i$; $\widehat P_i(p_i,x_i)$ | Contexto e função | Atributos fixos e probabilidade de aceite do modelo versionado |
| $C_{residual,m}$ | Parâmetro | Unidades disponíveis da máquina no horizonte |
| $Y_i$ | Variável aleatória | Aceite integral (1) ou recusa (0) |

Para distinguir critérios econômicos, $c_i$ será usado na contribuição incremental. Como referência preliminar do piso comercial, $b_i$ poderá ser o CPV unitário; a base escolhida deverá ser registrada e validada. O parâmetro `margem_minima_pct` existente fornece os percentuais sintéticos, mas seu uso como margem **sobre receita** é uma hipótese documental a validar, sem alteração do cadastro. Se $b_i=CPV_{u,i}$, o piso não transforma CIF fixo em custo incremental.

### 6.2. Objetivo e restrições

$$
\max_{\mathbf p}\;F(\mathbf p)
=\sum_{i=1}^{n}q_i(p_i-c_i)\widehat P_i(p_i,x_i)
$$

sujeito a:

$$
\sum_{i\in I_m}q_i\widehat P_i(p_i,x_i)
\leq C_{residual,m}, \qquad \forall m\in M,
$$

$$
\frac{p_i-b_i}{p_i}\geq\mu_i,
\qquad
\underline p_i\leq p_i\leq\overline p_i,
\qquad p_i>0,\qquad\forall i\in I.
$$

$F$ é medido em BRL por carteira/horizonte; cada restrição produtiva é medida em unidades da respectiva máquina. Para $0\leq\mu_i<1$, o piso equivale a $p_i\geq b_i/(1-\mu_i)$. Margem sobre receita não se confunde com markup sobre custo, que utiliza outro denominador.

A expressão de contribuição pressupõe custo incremental unitário constante no cenário e contribuição incremental nula em caso de recusa. A receita e os custos da demanda regular estão fora da soma porque são tratados como compromissos fixos da comparação. Custos fixos comuns não alteram a ordenação das alternativas, mas devem ser apresentados separadamente na análise contábil.

### 6.3. Interpretação probabilística e inviabilidade

O consumo esperado de capacidade é $\mathbb E[\sum_{i\in I_m}q_iY_i]=\sum_{i\in I_m}q_i\widehat P_i$. A linearidade da esperança não requer independência dos aceites, mas pressupõe probabilidades marginais apropriadas ao contexto. Dependência e correlação influenciam a dispersão e o risco de sobrecarga.

A restrição é estabelecida **em expectativa**: não garante atendimento de todas as propostas aceitas em cada realização. Além disso, a demanda regular é uma previsão sujeita a erro. Garantias probabilísticas, reservas de segurança, formulações robustas e restrições por cenários seriam extensões a avaliar, não funcionalidades implementadas.

Antes da solução, validar quantidades, unidades, horizonte, probabilidades, bases de margem e limites. Se $\max(\underline p_i,b_i/(1-\mu_i))>\overline p_i$, a cotação não possui preço admissível. Déficit de capacidade e probabilidade positiva mesmo no preço máximo também podem tornar a carteira inviável.

Se cada probabilidade depender apenas do seu próprio preço e for não crescente, avaliar o consumo nos preços máximos fornece um teste de viabilidade produtiva dentro dos limites: esse vetor minimiza o consumo esperado. Essa conclusão não se aplica automaticamente a efeitos cruzados ou a modelos não monotônicos. Falha numérica de um algoritmo local, isoladamente, não prova inviabilidade matemática.

Inviabilidade deverá ser reportada com máquina, déficit e restrição responsável, quando identificáveis. Rejeitar cotações, renegociar prazo, ampliar capacidade ou flexibilizar limites exige uma política explícita. A formulação atual não possui variável binária de seleção; não se deve simular rejeição por preço infinito ou por probabilidade artificialmente nula.

## 7. Métodos de solução em avaliação

Programação não linear é uma classe de formulações, enquanto métodos de gradiente são possíveis estratégias de solução. A escolha definitiva permanece em aberto e deverá ser compatível com o conteúdo de OS e as propriedades verificadas do problema.

Para probabilidades suaves, uma derivada útil à análise é:

$$
\frac{\partial F}{\partial p_i}
=q_i\left[\widehat P_i+(p_i-c_i)
\frac{\partial\widehat P_i}{\partial p_i}\right].
$$

O produto entre contribuição e probabilidade logística não assegura concavidade global no domínio. As restrições produtivas acoplam os preços de uma mesma máquina; seus subníveis podem ser não convexos. Logo, o conjunto viável não é apenas uma caixa de limites comerciais.

| Alternativa | Aspecto a investigar | Limitação ou verificação necessária |
| --- | --- | --- |
| Programação não linear restrita, como SQP ou pontos interiores | Tratamento explícito de capacidade e margem | Inicialização, derivadas, escalonamento, tolerâncias e solução local |
| Métodos de gradiente com penalidades ou tratamento explícito de restrições | Custo computacional e comportamento iterativo | Penalização não garante viabilidade; conferir restrições originais |
| Gradiente projetado | Viabilidade de calcular a projeção no conjunto completo | Projeção pode exigir outro problema não linear e não ser única; limitar preços isoladamente é insuficiente |
| Busca em grade e métodos sem derivadas | Referências em carteiras pequenas e diagnóstico | Custo crescente com a dimensão; ausência de garantia global sem condições adicionais |
| Múltiplas inicializações | Sensibilidade a ótimos locais | Comparar soluções viáveis e registrar critérios de parada |

Gradiente projetado não é uma decisão adotada. Sua avaliação requer estudar geometria do conjunto viável, diferenciabilidade, cálculo da projeção e tamanho de passo. Comparações deverão utilizar o mesmo orçamento computacional ou reportar suas diferenças, sem atribuir ótimo global a uma solução apenas convergida.

## 8. Delineamento experimental planejado

### 8.1. Estratégias de comparação

| Estratégia | Definição | Tratamento de capacidade |
| --- | --- | --- |
| Markup fixo | Preço obtido de base de custo e percentual previamente registrados | Avaliar posteriormente a viabilidade; qualquer ajuste comercial deve ser reportado |
| Otimização individual | Maximizar a contribuição de cada cotação isoladamente com os mesmos limites e pisos | Não coordena o uso simultâneo da capacidade; reportar violações agregadas |
| Otimização conjunta | Maximizar a contribuição da carteira com restrições por máquina | Avaliar simultaneamente capacidade esperada, margem e limites comerciais |

A base de custo do markup deverá ser declarada, pois markup sobre CPV e markup sobre custo incremental representam políticas distintas. Não se deve corrigir silenciosamente uma referência inviável nem comparar seu valor irrestrito como se fosse uma alternativa operacionalmente admissível.

### 8.2. Cenários e protocolo

| Dimensão | Cenários planejados | Elementos mantidos ou alterados |
| --- | --- | --- |
| Capacidade | Ociosa, saturada, residual nula e déficit prévio | Horas, eficiência e demanda regular com premissas registradas |
| Câmbio | Apreciação, referência e depreciação | Fração importada e custo-base constantes na comparação controlada |
| Demanda regular | Nível de referência e erros de previsão alternativos | Fonte simulada e exclusão das cotações da carteira |
| Aceite | Diferentes sensibilidades a preço, calibração e dependência entre clientes | Mesmo catálogo e mecanismos sintéticos versionados |

1. Definir configurações e sementes antes da execução, preservando os três SKUs e máquinas.
2. Gerar histórico, demanda regular e carteiras com cortes temporais e parâmetros rastreáveis.
3. Treinar e avaliar a regressão logística, sem selecionar modelo pelo desempenho no teste final.
4. Congelar modelo, custos, horizonte, restrições e carteira; executar as três estratégias sobre as mesmas instâncias.
5. Registrar viabilidade, contribuição, tempo e diagnóstico de solução; usar referências em grade somente em dimensões pequenas.
6. Simular realizações de aceites e erros da demanda regular, com réplicas e sementes separadas das de treinamento; estimar frequência e magnitude de sobrecarga sem confundi-las com a restrição em expectativa.
7. Reportar dispersão e diferenças pareadas entre estratégias, declarando número de réplicas e tratamento de falhas. Comparações entre cenários devem separar efeito cambial, produtivo e preditivo.

Número de observações, amplitudes de cenários, sementes, algoritmos finais, orçamento e tolerâncias ainda serão definidos. Não há resultados empíricos nesta etapa.

## 9. Métricas de avaliação

### 9.1. Modelo preditivo

Para $N$ observações de teste e probabilidade $\widehat P_j$:

$$
\operatorname{LogLoss}
=-\frac{1}{N}\sum_{j=1}^{N}
\left[y_j\log\widehat P_j+(1-y_j)\log(1-\widehat P_j)\right],
$$

$$
\operatorname{Brier}=\frac{1}{N}\sum_{j=1}^{N}(\widehat P_j-y_j)^2.
$$

| Métrica | Interpretação e cuidado |
| --- | --- |
| Log loss | Menor é melhor; penaliza probabilidades confiantes e incorretas; registrar estabilização numérica |
| Brier Score | Menor é melhor; erro quadrático das probabilidades binárias |
| ROC-AUC | Avalia ordenação discriminativa; não mede calibração; requer ambas as classes no recorte |
| Calibração | Comparar frequência observada e probabilidade média por faixa, com contagens e incerteza |

Definições e condições das métricas estão na [documentação oficial de avaliação do scikit-learn](https://scikit-learn.org/stable/modules/model_evaluation.html). Não substituir avaliação probabilística por acurácia ou por um único limiar de classificação.

### 9.2. Otimização e risco produtivo

| Métrica | Definição ou registro |
| --- | --- |
| Contribuição esperada | $F(\mathbf p)$ em BRL e diferença em relação às referências, com viabilidade identificada |
| Violação de capacidade | $v_m=\max(0,\sum_{i\in I_m}q_i\widehat P_i-C_{residual,m})$, em unidades |
| Viabilidade | Verificar capacidade, margem e limites com tolerâncias registradas; distinguir inviabilidade de falha numérica |
| Utilização residual esperada | $U_m=\sum_{i\in I_m}q_i\widehat P_i/C_{residual,m}$, somente para residual positiva |
| Utilização efetiva esperada | $(\widehat D_{regular,m}+\sum_{i\in I_m}q_i\widehat P_i)/C_{efetiva,m}$, somente para capacidade efetiva positiva |
| Tempo computacional | Tempo do solver e tempo total incluindo inferência e comunicação, com hardware e orçamento registrados |
| Sensibilidade | Variação de preços, contribuição e viabilidade diante de custo, câmbio, eficiência, demanda e parâmetros do modelo |
| Sobrecarga simulada | Frequência e magnitude de excesso de demanda realizada sobre capacidade, por máquina e cenário |

Razões com denominador nulo ou negativo devem ser reportadas como não aplicáveis, acompanhadas do diagnóstico de capacidade. Resultados não foram calculados; a tabela define o protocolo futuro.

## 10. Limitações e integração

Os dados são sintéticos e não há validação comercial real. O comportamento do gerador não demonstra comportamento de clientes industriais, e ganhos simulados não constituem evidência de ganho financeiro em operação.

A regressão logística pode não representar efeitos não lineares, mudanças temporais, endogeneidade do preço ou correlações entre propostas. Calibração não elimina erro de especificação nem assegura validade causal. A otimização pode explorar erros preditivos e extrapolações; os limites comerciais e o domínio de validação devem restringir essa exposição.

A capacidade em expectativa não garante atendimento em todas as realizações, e a previsão regular também contém incerteza. O modelo preliminar não representa sequenciamento, estoques, preparações, múltiplos estágios, seleção de propostas ou decisões de capacidade. Cenários cambiais são análises de sensibilidade, não previsões próprias do dólar.

| Disciplina | Contrato planejado | Validação necessária |
| --- | --- | --- |
| ID | SKU/máquina, CPV, custo incremental, câmbio, horas, eficiência, demanda regular e capacidade residual por horizonte | Unidades, rateios, evitabilidade, exclusão de cotações e qualidade |
| SD | Cotação, preço candidato, contexto, probabilidade e versão do modelo/pipeline | Contrato, sinal da sensibilidade a preço, calibração e rastreabilidade |
| OS | Carteira, preços conjuntos, contribuição esperada, uso de capacidade e diagnóstico de viabilidade | Restrições originais, cenários, tolerâncias e reprodutibilidade |

Os [diagramas D2](diagramas/arquitetura.d2) permanecem como representação conceitual da integração ID–SD–OS; os contratos detalhados de custo e capacidade são definidos neste documento. A [Fundação](diagramas/fundacao.d2) continua representando apenas a base existente. Nenhum componente planejado passa a implementado por esta evolução documental.

O [roadmap](roadmap.md) registra as atividades e critérios de validação. Referências por disciplina: [Integração de Dados](disciplinas/integracao-de-dados.md), [Sistemas Distribuídos](disciplinas/sistemas-distribuidos.md) e [Otimização de Sistemas](disciplinas/otimizacao-de-sistemas.md). Implementação dos geradores adicionais, custo consolidado, modelo preditivo, solver e experimentos permanece pendente.
