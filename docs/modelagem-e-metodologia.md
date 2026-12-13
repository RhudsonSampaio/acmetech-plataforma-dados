# Modelagem e metodologia experimental — AcmeTech

## 1. Definição do problema e escopo

O problema consiste na precificação simultânea de uma carteira de cotações industriais B2B, sob incerteza comercial, cambial e de demanda regular, respeitando restrições produtivas e comerciais. O objetivo é maximizar a contribuição econômica esperada da carteira, integrando custo industrial, probabilidade de aceite e capacidade produtiva residual.

Integração de Dados (ID) deverá disponibilizar custos, informações de capacidade e demanda regular de uma fonte externa simulada. Sistemas Distribuídos (SD) deverá servir a regressão logística de aceite. Otimização de Sistemas (OS) deverá escolher conjuntamente os preços. A formulação econômica foi implementada para o cenário sintético da seção 15. A geração comercial, o treinamento e a avaliação offline de aceite foram implementados na primeira etapa de SD; inferência HTTP e lotes comerciais Kafka também estão validados no Checkpoint 2. A evolução industrial de ID está implementada e validada em cenário sintético; a otimização foi integrada na seção 15 e os experimentos Kubernetes de SD estão registrados na seção 16. As evidências estão nas seções 12 a 15.

A unidade decisória é uma cotação de um SKU, com quantidade fixa e aceite integral ou recusa. Considera-se um horizonte produtivo comum previamente definido, com início, fim e duração registrados. Preços e custos são expressos em BRL por unidade de produto, na mesma base de tributos e descontos, a especificar. Capacidade e demanda devem se referir à mesma unidade fabril, recurso produtivo, unidade de medida e horizonte.

A precificação comercial será centralizada para a matriz e as duas filiais. A unidade de atendimento de cada cotação será definida e validada antes da otimização; o preço continuará sendo a única variável de decisão. Não se otimizará conjuntamente a escolha da fábrica e do preço nesta versão.

A carteira é congelada em um instante de decisão. Não se pressupõem parcelamento do aceite, roteamento alternativo, competição entre propostas do mesmo cliente ou reagendamento entre períodos. Esses mecanismos exigiriam extensões da formulação.

## 2. Dados, variáveis e geração sintética

### 2.1. Cadastro preservado

Os dados abaixo correspondem ao [catálogo existente](../pipelines/popular_catalogo.py), sem alterações de SKU, máquina ou parâmetros cadastrados. São valores sintéticos do protótipo, não estimativas industriais validadas. A Entrega 1 permanece limitada às três máquinas e aos três SKUs originais; a expansão das unidades é uma evolução implementada na Entrega 2 e não altera retroativamente essa entrega.

| SKU | Produto | Máquina | Produtividade nominal (unid./h) | Material (BRL/unid.) | MOD cadastrada (BRL/unid.) | Margem cadastrada |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| SKU-100 | Resina Base Tipo A | M-01 — Extrusora Linha A | 120 | 12,40 | 2,10 | 18% |
| SKU-200 | Composto Polimérico B | M-02 — Misturador Industrial B | 200 | 18,90 | 1,75 | 20% |
| SKU-300 | Solvente Técnico C | M-03 — Envasadora Automática C | 350 | 7,80 | 0,95 | 15% |

As coleções `maquinas` e `custos_sku` contêm o cadastro operacional e o vínculo SKU–máquina. As tarifas existentes são 0,85 BRL/kWh para M-01 e M-02 e 0,82 BRL/kWh para M-03. Cada máquina possui quatro sensores. Esses campos legados isolados não formam um CPV consolidado nem demonstram quais parcelas são incrementais; a Entrega 2 calcula essas informações em contratos separados, descritos na seção 14.

### 2.2. Dicionário conceitual

Os nomes matemáticos são conceituais. Os campos implementados para custos e capacidade estão definidos no [contrato Gold versionado](../contratos/gold-industrial-v1.schema.json), sem modificar os contratos comerciais v1.

| Dado | Representação | Unidade ou domínio | Disponibilidade e uso previstos |
| --- | --- | --- | --- |
| Identificador, SKU e recurso | ID da cotação, SKU, unidade fabril e máquina/recurso | Chaves cadastrais e identificadores estáveis | Rastreabilidade; unidades e recursos cadastrados em snapshots industriais separados do legado |
| Unidade de atendimento | $f_i$ | Matriz, Filial 01 ou Filial 02 | Parâmetro definido antes da otimização, compatível com o SKU |
| Cliente e segmento | $k_i$, $g_i$ | 5.000 clientes e cinco segmentos no cenário proposto | Identificação estável, com ACME Corporation incluída na base |
| Quantidade cotada | $q_i$ | Unidades do SKU, positiva | Conhecida na emissão; parâmetro fixo |
| Preço unitário ofertado | $p_i$ | BRL/unidade, positivo | Atributo histórico e variável de decisão para novas cotações |
| Histórico de aceite anterior | $h_i$ | Taxa em $[0,1]$ e contagem | Somente propostas com desfecho conhecido antes da cotação |
| Referência de mercado | $p_i^{ref}$ | BRL/unidade, positiva | Fonte sintética com data de referência e regra de comparabilidade |
| Exposição cambial dos insumos | $a_{s,f}$, $e_t$ | Fração importada em $[0,1]$; BRL/USD | Parametrizada por SKU/fábrica e cenário sintético; usada na estimativa de custo |
| Demanda regular prevista e carga | $\widehat D_{regular,s,f}$, $\widehat L_{regular,f,m}$ | Unidades do SKU por fábrica e horas por recurso no horizonte | Fonte externa simulada, independente da carteira em otimização |
| Capacidade nominal e efetiva | $C_{nominal,f,m}$, $C_{efetiva,f,m}$, $B_{efetiva,f,m}$ | Unidades homogêneas ou horas produtivas no horizonte | Derivadas de produtividade, horas e eficiência |
| Capacidade normal | $Q_{normal,f,m}$ | Unidades na base temporal do rateio | Referência de produção normal para apropriação contábil |
| Custos industriais | $CPV_{u,s,f}$, $c_{s,f}$, $c_i$ | BRL/unidade de produto | CPV e custo incremental por SKU/fábrica, com parcelas rastreáveis por recurso |
| Aceite da cotação | $Y_i$ | $\{0,1\}$ | Variável resposta: 1 para aceite e 0 para recusa após desfecho |

Cotações sem desfecho conhecido não devem ser rotuladas automaticamente como recusas. Registrar emissão, validade e data do desfecho. O histórico de clientes novos requer uma regra de inicialização estimada apenas no treinamento.

### 2.3. Protocolo de geração reproduzível

A geração comercial v1 utiliza sementes registradas, configuração versionada, identificadores estáveis e datas de referência explícitas. A geração industrial adicional está implementada em `industrial/`, com configuração versionada e evidência na seção 14. As distribuições de quantidades, segmentos, referências de mercado, eficiência, demanda e câmbio serão hipóteses experimentais documentadas; a configuração v1 fixa uma hipótese reproduzível para o experimento offline, sem estabelecer parâmetros industriais definitivos.

O protocolo deverá registrar tamanho da carteira, horizonte, versões do gerador e das dependências, sementes de cada etapa, critérios de qualidade e separação temporal. Um mecanismo sintético poderá gerar $Y_i$ por uma distribuição de Bernoulli cuja probabilidade dependa negativamente do preço relativo e de atributos comerciais. Os coeficientes do gerador v1 são premissas configuradas, distintos dos coeficientes estimados pelo modelo. Não se deve fornecer a probabilidade latente como atributo de treinamento.

Além de um cenário compatível com a regressão logística, deverão ser previstos cenários de especificação imperfeita e dependência entre aceites. Isso permite investigar a sensibilidade a hipóteses favoráveis ao estimador, sem alegar representatividade comercial real.

O simulador legado de telemetria utiliza aleatoriedade sem semente configurável e probabilidade fixa em `0.05`, preservadas para reprodução da Entrega 1. A Entrega 2 acrescenta geração industrial por semente, taxa parametrizável e Bronze imutável por dataset, com reexecução e extremos de anomalias validados. Os lotes anteriores não são alterados retroativamente.

### 2.4. Estrutura industrial parametrizada

| Unidade fabril | Linhas previstas | SKUs elegíveis | Situação |
| --- | --- | --- | --- |
| Matriz | Resinas, polímeros e solventes | SKU-100, SKU-200 e SKU-300 | M-01 a M-03 vinculadas à matriz no snapshot industrial; cadastro legado preservado |
| Filial 01 | Resinas e polímeros | SKU-100 e SKU-200 | Recursos e capacidades sintéticas parametrizados na Entrega 2 |
| Filial 02 | Polímeros e solventes | SKU-200 e SKU-300 | Recursos e capacidades sintéticas parametrizados na Entrega 2 |

Os identificadores M-01, M-02 e M-03, seus parâmetros e os três SKUs serão preservados. A associação à matriz foi implementada no novo snapshot industrial, sem alteração do cadastro legado. M-04 a M-07 possuem identificadores próprios e parâmetros sintéticos explícitos; não são cópias implícitas de capacidade.

O parque industrial da Entrega 2 é parametrizável por unidade, quantidade de recursos, elegibilidade de SKU e roteiro produtivo fixo. Produtividade, horas, eficiência, tarifas energéticas, matéria-prima, mão de obra e custos indiretos poderão variar entre fábricas e recursos. Seus valores estão registrados em `configs/industrial-v1.json` como hipóteses sintéticas. A validação do pipeline não demonstra capacidade industrial real.

### 2.5. Estrutura comercial e escalas de dados

A base comercial proposta contém **5.000 clientes, cinco segmentos e 36 meses de histórico sintético**. Os cinco segmentos serão categorias experimentais, com nomes e proporções a registrar na configuração; a condição de Key Account é um atributo adicional, não um sexto segmento. Clientes cadastrados podem permanecer inativos em parte dos períodos; não se exige compra mensal de todos eles.

A **ACME Corporation** será o principal cliente, incluído entre os 5.000, com participação de aproximadamente **20% no faturamento como hipótese experimental**. Frequência de compra, quantidades e condições comerciais serão calibradas para representar esse cenário. A participação realizada dependerá de preços, mix e aceites; não será restrição obrigatória da otimização nem resultado a ser forçado após os experimentos.

Para transações históricas sintéticas com desfecho observado, a concentração poderá ser medida por:

$$
S_{ACME}=
\frac{\sum_{i:\,k_i=ACME}q_i p_iY_i}
{\sum_i q_i p_iY_i}.
$$

A receita deverá cobrir o mesmo intervalo de 36 meses e a mesma base monetária. Incluir a receita regular quando representada por transações separadas, sem contar novamente pedidos originados de cotações aceitas. Denominador nulo torna a métrica não aplicável. Registrar desvio em relação à hipótese e participação dos demais clientes, sem ajustar artificialmente os resultados para obter exatamente 20%.

| Perfil do gerador v1 | Volume de cotações | Finalidade |
| --- | ---: | --- |
| Desenvolvimento | 10.000 | Depuração, validação de contratos e experimentos pequenos |
| Experimentação | 500.000 | Avaliação estatística e comparação de cenários |
| Escalabilidade | 5.000.000 | Testes de armazenamento, processamento, inferência e vazão |

Os perfis já são parâmetros do gerador comercial implementado: desenvolvimento e experimental foram executados; o de 5 milhões está configurado, mas não foi executado. A janela comercial de referência será de 36 meses anteriores ao instante da decisão; datas de corte, atividade dos clientes e divisão em carteiras por horizonte serão registradas. O número de linhas do histórico não equivale ao número de variáveis de um único problema de otimização. Uma base de 5 milhões de cotações não implica otimizar simultaneamente 5 milhões de propostas.

**Plausibilidade industrial:** calibrar conjuntamente quantidades, frequências de compra, taxas de aceite e demanda regular por fábrica/recurso/período. A carga esperada deve ser compatível com horas, produtividade e eficiência do parque parametrizado, salvo cenários explicitamente saturados ou inviáveis. Não se devem reduzir probabilidades após observar o teste para esconder sobrecarga.

**Carga computacional:** quando o volume exceder uma operação plausível em 36 meses, gerar partições de cenário independentes ou reproduzir lotes identificados como carga de teste. Réplicas não são novas vendas da mesma indústria no mesmo período e não devem ser somadas à demanda ou ao faturamento econômico. Registrar perfil, instância, semente, horizonte e indicação de validação econômica de cada conjunto. Separar relatórios de desempenho computacional e resultados econômicos.

## 3. Modelagem de custos industriais

### 3.1. CPV unitário preliminar

Como aproximação unitária do custo industrial por absorção dos produtos vendidos, considera-se:

$$
CPV_{u,s,f}=MP_{u,s,f}+\sum_{m\in R_{s,f}}\left(MOD_{u,s,f,m}+Energia_{u,s,f,m}+CIF_{u,s,f,m}\right).
$$

$s$ identifica o SKU, $f$ a fábrica e $R_{s,f}$ o roteiro fixo de recursos. $MP_u$ representa matéria-prima; $MOD_u$, mão de obra direta; $Energia_u$, energia apropriada; e $CIF_u$, custos indiretos de fabricação. Cada parcela deve ter origem, período e critério de apropriação identificados, evitando incluir energia ou mão de obra novamente em CIF. Despesas comerciais e financeiras não são automaticamente custos de fabricação.

A componente fixa dos custos indiretos será apropriada preliminarmente por:

$$
CIF_{u,s,f,m}=\frac{CIF_{fixo,f,m}}{Q_{normal,f,m}}, \qquad Q_{normal,f,m}>0.
$$

Numerador e denominador devem cobrir a mesma base temporal e centro de custo. A capacidade normal corresponde à produção média esperada em condições normais, considerando manutenção planejada. A ociosidade não justifica elevar o custo fixo unitário por redução arbitrária do denominador; custos fixos não alocados devem ser identificados separadamente. Essa distinção segue o tratamento de custos de transformação e capacidade normal dos parágrafos 12–13 da [NZ IAS 2, equivalente à IAS 2, publicada pelo XRB](https://standards.xrb.govt.nz/standards-navigator/nz-ias-2/).

A fórmula de CIF por unidade aplica-se diretamente a um recurso dedicado a um SKU. Unidades equivalentes exigem fatores de conversão explícitos por produto. A fórmula isola CIF fixo como simplificação; CIF variáveis exigem apropriação separada. O vínculo atual de um SKU por máquina permite essa aproximação por centro. Para recursos compartilhados por produtos heterogêneos, poderá ser utilizado um direcionador em horas normais:

$$
CIF_{u,s,f,m}=\frac{CIF_{fixo,f,m}}{H_{normal,f,m}}\,\tau_{s,f,m},
\qquad H_{normal,f,m}>0.
$$

$\tau_{s,f,m}$ é o tempo técnico em horas por unidade do SKU no recurso e $H_{normal,f,m}$ é a base normal de horas do rateio no período. A parcela resultante é medida em BRL/unidade de produto. O custo industrial final agregará as parcelas dos recursos do roteiro, sem repetir o custo integral da fábrica em cada máquina. Bases normais de rateio e capacidades residuais da decisão continuam distintas.

### 3.2. Energia e custo incremental

A telemetria `consumo_kw` mede potência. A estimação energética deverá integrar potência no tempo, por exemplo:

$$
E_{f,m,t} \approx \sum_k P_{f,m,k}\Delta h_k,
\qquad
Energia_{u,s,f,m,t}=\frac{E_{f,m,t}\,T_{f,m,t}}{Q_{produzida,s,f,m,t}},
$$

com $P$ em kW, $\Delta h$ em horas, $E$ em kWh, tarifa $T$ em BRL/kWh e produção positiva em unidades. Amostragem, lacunas, anomalias e alinhamento temporal precisam ser tratados. A expressão energética pressupõe recurso dedicado ou rateio prévio da energia por SKU quando compartilhado. Tarifas e perfis de consumo poderão diferir entre fábricas e recursos. Produção nula impede a divisão e deve gerar tratamento de qualidade, não custo unitário arbitrário.

O **CPV contábil** representa o custo apropriado por absorção. O **custo incremental relevante**, $c_{s,f}$, será apurado por SKU e fábrica, com parcelas identificadas por recurso do roteiro fixo. Para a cotação, $c_i=c_{s_i,f_i}$ corresponde ao custo adicional decorrente do aceite da cotação no horizonte, com critério de evitabilidade documentado. Custos fixos já comprometidos, inclusive salários fixos e CIF apropriados, não são automaticamente variáveis evitáveis. Energia adicional, matéria-prima e eventuais horas extras devem ser avaliadas conforme suas hipóteses econômicas.

Uma decomposição rastreável do custo incremental será:

$$
c_{s,f}=MP^{inc}_{u,s,f}+\sum_{m\in R_{s,f}}c^{inc}_{u,s,f,m}.
$$

A parcela $c^{inc}_{u,s,f,m}$ reúne apenas custos adicionais atribuíveis ao recurso, como energia e mão de obra efetivamente incrementais, sem repetir matéria-prima ou CIF fixo já apropriado. O horizonte de evitabilidade e o critério de cada parcela deverão acompanhar os dados publicados.

A função objetivo utilizará $c_i$, não o CPV integral por substituição automática. O CPV continuará disponível para análise contábil e definição de pisos comerciais. Custos adicionais por degraus, preparação de máquina ou horas extras podem invalidar a hipótese de $c_i$ unitário constante e exigem outra formulação. O valor otimizado não representa lucro líquido contábil.

### 3.3. Exposição cambial

Como hipótese de sensibilidade, a parcela importada da matéria-prima de um SKU $s$ poderá ser atualizada por:

$$
MP_{u,s,f}(e_t)=MP_{u,s,f}^{0}
\left[(1-a_{s,f})+a_{s,f}\frac{e_t}{e_0}\right],
\qquad 0\leq a_{s,f}\leq1,\quad e_t,e_0>0.
$$

$a_{s,f}$ é a fração do custo-base exposta ao dólar; $e_t$ e $e_0$ são taxas em BRL/USD. A expressão pressupõe preço externo constante e repasse cambial proporcional apenas sobre essa parcela. Tributos, frete, estoques e proteção cambial não estão modelados implicitamente.

Serão avaliados cenários de apreciação, referência e depreciação cambial, com amplitudes a definir e registrar. Não se exige um modelo próprio de previsão do dólar. Na formulação inicial, cada cenário fixa o custo antes da otimização; uma combinação ponderada exigirá probabilidades de cenário justificadas.

## 4. Capacidade produtiva e demanda regular

### 4.1. Definições e unidades

| Conceito | Definição operacional por fábrica/recurso | Uso |
| --- | --- | --- |
| Nominal | Potencial teórico na produtividade nominal e nas horas programadas: $C_{nominal,f,m}=r_{f,m}H_{f,m}$ | Referência física em unidades homogêneas |
| Efetiva | Produção após perdas: $C_{efetiva,f,m}=r_{f,m}H_{f,m}\eta_{f,m}$ | Orçamento produtivo do horizonte |
| Normal | Produção média esperada sob condições normais, em unidades homogêneas/equivalentes ou horas normais | Denominador de apropriação contábil |
| Residual | Capacidade efetiva descontada da carga regular prevista | Limite disponível para a carteira |

Para recurso dedicado a um SKU, preserva-se a representação em unidades de produto:

$$
C_{efetiva,f,m}=r_{f,m}\,H_{f,m}\,\eta_{f,m},
\qquad
C_{residual,f,m}=C_{efetiva,f,m}-\widehat D_{regular,f,m}.
$$

$r_{f,m}$ está em unidades/hora, $H_{f,m}$ em horas programadas e $\eta_{f,m}\in[0,1]$ é a eficiência. Produtividade e eficiência podem diferir entre unidades. Não se deve descontar duas vezes a mesma perda em horas e eficiência, nem usar capacidade residual como denominador do CPV.

Para permitir produtos heterogêneos ou vários recursos no roteiro, a formulação da seção 6 adotará **horas produtivas equivalentes por fábrica/recurso**:

$$
B_{efetiva,f,m}=H_{f,m}\eta_{f,m},
\qquad
B_{residual,f,m}=B_{efetiva,f,m}-\widehat L_{regular,f,m},
$$

$$
\widehat L_{regular,f,m}
=\sum_{s:\,m\in R_{s,f}}\tau_{s,f,m}\widehat D_{regular,s,f}.
$$

$\widehat L_{regular,f,m}$ é a carga regular prevista em horas e $\widehat D_{regular,s,f}$ a demanda regular em unidades por SKU/fábrica. A elegibilidade e o roteiro são fixos. Para recurso homogêneo, $\tau_{s,f,m}=1/r_{f,m}$; nesse caso, $B_{residual,f,m}=C_{residual,f,m}/r_{f,m}$ quando $r_{f,m}>0$. A equivalência permite manter a Fundação como caso particular sem somar quantidades de produtos incompatíveis.

A demanda regular será fornecida inicialmente por fonte externa simulada, sem exigir forecasting próprio. Sua fábrica de atendimento deverá estar definida antes do cálculo das cargas. Excluir todas as cotações da carteira em otimização e registrar alterações de estado para pedido firme, evitando dupla contagem. XGBoost permanece uma extensão opcional.

### 4.2. Déficits, gargalos e atendimento fixo

Se $B_{residual,f,m}<0$, há déficit anterior à carteira, que deve ser registrado sem truncamento silencioso. Se o residual for zero e houver carga esperada estritamente positiva, o problema poderá ser inviável mesmo nos preços máximos. Uma fábrica sem recurso elegível não poderá receber cotações de um SKU apenas por constar na estrutura industrial proposta.

A atribuição de atendimento deverá validar SKU elegível, unidade, roteiro, tempos técnicos e horizonte. Um gargalo da Filial 01 não será compensado automaticamente pela capacidade da matriz ou da Filial 02. Cenários com outra atribuição serão instâncias distintas, definidas antes da otimização e comparadas com transparência; não haverá transferência, seleção de fábrica ou roteamento decidido pelo solver.

## 5. Modelagem preditiva do aceite

### 5.1. Regressão logística multivariada

A variável resposta é $Y_i\in\{0,1\}$. Uma especificação candidata usa preço relativo $\rho_i=p_i/p_i^{ref}$ e contexto $x_i$ conhecido na emissão:

$$
z_i=\beta_0+\beta_p\rho_i+\boldsymbol\beta_x^\top\phi(x_i),
\qquad
\widehat P_i(p_i,x_i)=\sigma(z_i)=\frac{1}{1+e^{-z_i}}.
$$

Quantidade, SKU, segmento e histórico de aceite são atributos candidatos; o atendimento fabril já fixado e o indicador de Key Account só serão incluídos se houver justificativa e validação. O identificador bruto de cliente não deverá funcionar como substituto indevido do histórico anterior; a referência de mercado permite comparar preços relativos. A exposição cambial atua inicialmente no custo; sua inclusão preditiva ou a da capacidade requer justificativa de informação disponível ao cliente e avaliação experimental. A regressão logística estima probabilidades condicionais por uma transformação sigmoide do preditor linear, conforme a [documentação oficial de modelos lineares do scikit-learn](https://scikit-learn.org/stable/modules/linear_model.html#logistic-regression).

Variáveis categóricas deverão receber codificação apropriada, como one-hot com categoria de referência e tratamento de categorias desconhecidas. Imputação, transformação de quantidade, padronização e regularização serão avaliadas no conjunto de desenvolvimento. O pipeline de treinamento deverá ser o mesmo utilizado na inferência.

### 5.2. Relação entre preço e aceite

Na especificação acima, mantendo $x_i$ e $p_i^{ref}>0$ constantes:

$$
\frac{\partial\widehat P_i}{\partial p_i}
=\frac{\beta_p}{p_i^{ref}}\widehat P_i(1-\widehat P_i).
$$

Espera-se $\beta_p<0$. A propriedade deverá ser verificada pelo coeficiente estimado e por varreduras de preço no domínio comercial, por SKU, segmento e Key Account, com fábrica fixada. Interações ou outras transformações do preço exigirão verificar a derivada completa. A regressão logística irrestrita não impõe automaticamente esse sinal; sinal incompatível deve motivar diagnóstico, revisão de especificação ou estimação com restrições justificadas.

Uma relação estimada em dados observacionais não demonstra elasticidade causal de preço. Mesmo em dados sintéticos, o otimizador não deve explorar preços fora do domínio de suporte avaliado sem reportar extrapolação.

### 5.3. Vazamento, avaliação e reprodutibilidade

Separar treinamento, validação e teste por tempo de emissão, respeitando a disponibilidade do desfecho em cada corte. O histórico de aceite deverá usar apenas observações com resultado já conhecido; não poderá incorporar o próprio $Y_i$ ou informações futuras. Duplicatas e versões da mesma proposta não devem atravessar os cortes. Preprocessamento e seleção de atributos devem ser ajustados somente no treinamento; pipelines ajudam a preservar essa separação. Essas práticas seguem a [documentação oficial sobre vazamento de dados do scikit-learn](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage).

Registrar partições, sementes, atributos, versões do estimador e configuração. Ajustar hiperparâmetros e eventual calibração sem reutilizar o teste final. A avaliação incluirá log loss, Brier Score, ROC-AUC e curvas de calibração, globalmente, por segmento, fábrica e condição de Key Account, com amostra suficiente. Métricas agregadas deverão ser acompanhadas do desempenho dos demais clientes para detectar concentração da avaliação na ACME Corporation. Boa discriminação não implica probabilidades calibradas; Brier Score e log loss também refletem aspectos além da calibração. A comparação por faixas de probabilidade deve acompanhar esses escores, conforme a [documentação oficial de calibração do scikit-learn](https://scikit-learn.org/stable/modules/calibration.html).

## 6. Formulação matemática

### 6.1. Notação

Cada execução corresponde a uma carteira de um horizonte e cenário de custo. O histórico de 36 meses fornecerá diferentes carteiras e cortes temporais, não uma única capacidade agregada para todas as datas. O índice temporal é omitido abaixo; cada entrada preservará seu período e sua versão.

| Símbolo | Natureza | Definição e unidade |
| --- | --- | --- |
| $i\in I=\{1,\ldots,n\}$ | Índice | Cotação da carteira congelada |
| $f\in F$ | Índice | Matriz, Filial 01 ou Filial 02 |
| $m\in M_f$ | Índice | Recurso produtivo da fábrica $f$ |
| $s_i$, $k_i$, $g_i$ | Parâmetros | SKU, cliente e segmento da cotação |
| $f_i\in F$ | Parâmetro | Unidade de atendimento definida antes da otimização |
| $R_i\subseteq M_{f_i}$ | Parâmetro | Roteiro fixo de recursos elegíveis para o SKU na fábrica atribuída |
| $I_{f,m}$ | Conjunto fixo | Cotações com $f_i=f$ e $m\in R_i$ |
| $\tau_{i,f,m}>0$ no roteiro | Parâmetro | Horas técnicas do recurso por unidade de produto; nulas fora do roteiro |
| $q_i>0$ | Parâmetro | Quantidade fixa, em unidades do SKU |
| $p_i>0$; $\mathbf p$ | Única decisão | Preço unitário e vetor de preços, em BRL/unidade |
| $CPV_{u,s,f}$; $c_{s,f}$ | Parâmetros | CPV e custo incremental por SKU/fábrica, rastreáveis por recurso, em BRL/unidade |
| $c_i=c_{s_i,f_i}$ | Parâmetro | Custo incremental da cotação na fábrica atribuída |
| $b_i$ | Parâmetro | Base do piso de margem na fábrica atribuída, em BRL/unidade |
| $\mu_i\in[0,1)$ | Parâmetro | Margem mínima sobre receita |
| $\underline p_i$, $\overline p_i$ | Parâmetros | Limites comerciais unitários, em BRL/unidade |
| $x_i$; $\widehat P_i(p_i,x_i)$ | Contexto e função | Contexto comercial fixo e probabilidade do modelo versionado |
| $B_{residual,f,m}$ | Parâmetro | Horas produtivas equivalentes disponíveis da fábrica/recurso no horizonte |
| $Y_i$ | Variável aleatória | Aceite integral (1) ou recusa (0) |

A precificação é comercialmente centralizada; unidades fabris não escolhem preços separadamente. A fábrica $f_i$, o roteiro $R_i=R_{s_i,f_i}$, os tempos técnicos e os custos associados são entradas congeladas. Adota-se $\tau_{i,f,m}=\tau_{s_i,f_i,m}$ no roteiro previamente definido. **Não há variável de seleção de fábrica, divisão de quantidade entre fábricas ou otimização conjunta fábrica–preço nesta versão.**

$c_i$ será usado na contribuição incremental. A implementação utiliza $b_i=CPV_{u,s_i,f_i}$, o CPV unitário da fábrica de atendimento. `margem_minima_pct` preserva os percentuais sintéticos, adotados como margem sobre receita nesta política experimental. Incluir CIF fixo no piso não o transforma em custo incremental.

### 6.2. Objetivo e restrições

$$
\max_{\mathbf p}\;F(\mathbf p)
=\sum_{i=1}^{n}q_i\left(p_i-c_{s_i,f_i}\right)\widehat P_i(p_i,x_i)
$$

sujeito a capacidade por unidade fabril e recurso:

$$
\sum_{i\in I_{f,m}}\tau_{i,f,m}q_i\widehat P_i(p_i,x_i)
\leq B_{residual,f,m},
\qquad\forall f\in F,\quad\forall m\in M_f,
$$

além de margem e limites comerciais:

$$
\frac{p_i-b_i}{p_i}\geq\mu_i,
\qquad
\underline p_i\leq p_i\leq\overline p_i,
\qquad p_i>0,\qquad\forall i\in I.
$$

$F$ está em BRL por carteira/horizonte; as restrições produtivas estão em horas, pois $\tau q\widehat P$ é a carga esperada de cada recurso. Não se agregam capacidades de fábricas distintas para ocultar um gargalo. No caso homogêneo de uma máquina por SKU, multiplicar a restrição por $r_{f,m}$ recupera a representação em unidades de produto da formulação anterior.

Para $0\leq\mu_i<1$, o piso equivale a $p_i\geq b_i/(1-\mu_i)$. Margem sobre receita não se confunde com markup sobre custo. A participação de aproximadamente 20% da ACME Corporation é hipótese de geração, não restrição deste problema.

A função objetivo pressupõe custo incremental unitário constante no cenário e contribuição incremental nula em caso de recusa. Receita e custos da demanda regular são compromissos externos à carteira. Custos fixos comuns deverão aparecer separadamente na análise contábil. Cenários com custos diferentes entre fábricas manterão a atribuição de atendimento registrada, sem incluir sua seleção nas decisões do solver.

### 6.3. Interpretação probabilística e inviabilidade

A carga esperada do recurso é:

$$
\mathbb E\left[\sum_{i\in I_{f,m}}\tau_{i,f,m}q_iY_i\right]
=\sum_{i\in I_{f,m}}\tau_{i,f,m}q_i\widehat P_i.
$$

A linearidade da esperança não exige independência dos aceites; correlações, especialmente entre compras de um mesmo Key Account, alteram a dispersão e o risco de sobrecarga. A capacidade é restrita **em expectativa**, sem garantir atendimento em todas as realizações. A previsão regular também está sujeita a erro. Reservas, restrições probabilísticas e formulações robustas permanecem extensões, sem implementação declarada.

Antes da solução, validar fábrica/SKU elegíveis, roteiro, coeficientes técnicos, unidades, horizonte, custos, probabilidades e limites. Se $\max(\underline p_i,b_i/(1-\mu_i))>\overline p_i$, a cotação não possui preço admissível. Déficit prévio de qualquer fábrica/recurso ou carga positiva em residual nulo também pode tornar a instância inviável.

Se cada probabilidade depender somente do próprio preço e for não crescente, o vetor de preços máximos minimiza todas as cargas esperadas com coeficientes técnicos não negativos, fornecendo um teste de viabilidade produtiva dentro dos limites. Essa conclusão não vale automaticamente com efeitos cruzados ou modelos não monotônicos. Falha numérica local, isoladamente, não prova inviabilidade matemática.

Reportar fábrica, recurso, déficit e restrições responsáveis, quando identificáveis. Reatribuir fábrica, rejeitar cotações, fracionar pedidos ou renegociar prazo requer política externa explícita e nova instância. Não haverá redistribuição automática de carga pelo solver nem rejeição simulada por preço infinito ou probabilidade artificialmente nula.

## 7. Métodos de solução implementados

A formulação é de programação não linear. O método principal é gradiente com penalidades quadráticas progressivas e busca linear de Armijo; Simulated Annealing é comparativo. O [ADR-005](adr/005-otimizacao-comercial-com-penalidades.md) registra a decisão. SLSQP com diferenças finitas e grade bidimensional são referências de verificação, sem substituir os métodos implementados.

A derivada da contribuição por preço é:

$$
\frac{\partial F}{\partial p_i}=q_i\left[\widehat P_i+(p_i-c_i)\frac{\partial\widehat P_i}{\partial p_i}\right].
$$

A probabilidade usa o coeficiente efetivo após o preprocessing do pipeline. A seção 15 explicita derivada, normalizações, penalidade e tolerâncias. Probabilidades são comparadas ao pipeline e ao serviço HTTP; derivadas são verificadas por diferenças finitas.

O produto entre contribuição e probabilidade não assegura concavidade global no domínio. Limitar cada preço à caixa comercial não projeta a carteira no conjunto produtivo completo. A convergência penalizada e a viabilidade nas restrições originais são verificações distintas. Não se declara ótimo global.

## 8. Delineamento experimental planejado

### 8.1. Estratégias de comparação

| Estratégia | Definição | Tratamento de capacidade |
| --- | --- | --- |
| Markup fixo | Preço obtido de base de custo e percentual previamente registrados | Avaliar posteriormente a viabilidade; qualquer ajuste comercial deve ser reportado |
| Otimização individual | Maximizar a contribuição de cada cotação isoladamente com os mesmos limites e pisos | Não coordena o uso simultâneo da capacidade; reportar violações agregadas |
| Otimização conjunta | Maximizar a contribuição da carteira com restrições por fábrica/recurso | Avaliar simultaneamente capacidade esperada, margem e limites comerciais |

A base de custo do markup deverá ser declarada, pois markup sobre CPV e markup sobre custo incremental representam políticas distintas. Não se deve corrigir silenciosamente uma referência inviável nem comparar seu valor irrestrito como se fosse uma alternativa operacionalmente admissível.

### 8.2. Cenários e protocolo

| Dimensão | Cenários planejados | Elementos controlados |
| --- | --- | --- |
| Capacidade e gargalos | Ociosidade, saturação, residual nulo e déficit em recursos de unidades distintas | Horas, produtividade, eficiência, demanda regular e atribuição de fábrica |
| Custos entre fábricas | Diferenças de tarifa, produtividade, insumos, MOD e CIF por SKU/fábrica | Mesmo contexto comercial e mapa de atendimento; mudanças de fábrica só em instâncias previamente definidas |
| Câmbio | Apreciação, referência e depreciação | Fração importada e custo-base por SKU/fábrica |
| Demanda regular | Nível de referência e erros de previsão alternativos por unidade | Fonte simulada e exclusão da carteira |
| Concentração comercial | Cenário com ACME Corporation próxima de 20% do faturamento e alternativas de menor/maior concentração | Mix, quantidades, frequências e dependência de aceites, sem impor a participação como resultado |
| Aceite | Sensibilidade a preço, calibração e dependência entre clientes/Key Account | Cadastro e mecanismos sintéticos versionados |
| Escalabilidade | Perfis de 10 mil, 500 mil e 5 milhões de cotações | Base proposta de 5.000 clientes, cinco segmentos e 36 meses; distinguir instância econômica e réplica computacional |

1. Definir configurações, sementes e parque industrial por unidade, preservando SKUs e máquinas originais. Verificar elegibilidade antes de atribuir atendimento.
2. Gerar histórico de 36 meses e carteiras por horizonte; calibrar quantidades, frequência e aceite com a capacidade e registrar a participação realizada da ACME Corporation. Contar receita de vendas realizadas, sem dupla contagem.
3. Treinar e avaliar regressão logística com cortes temporais, métricas por segmento e Key Account e teste final reservado.
4. Congelar fábrica e roteiro de cada cotação, custos, modelo, horizonte e restrições; aplicar markup, otimização individual e conjunta às mesmas instâncias.
5. Registrar viabilidade, contribuição e uso de cada recurso/unidade; utilizar busca em grade apenas para carteiras pequenas. O volume de histórico não define automaticamente a dimensão da carteira otimizada.
6. Simular aceites e erros da demanda regular, com sementes separadas; medir sobrecarga por fábrica/recurso e dependência de clientes concentrados.
7. Medir processamento, armazenamento, inferência e vazão nos três perfis. Para OS, informar separadamente o número de cotações por carteira e o custo do solver. Partições ou repetições de carga não representam demanda adicional da mesma indústria.
8. Reportar dispersão e diferenças pareadas entre estratégias, número de réplicas, falhas e tolerâncias. Separar efeitos de custo fabril, gargalo, câmbio, concentração e volume computacional.

As escalas de dados e a estrutura comercial são hipóteses propostas. Permanecem a definir parâmetros de cada fábrica, distribuições, atividade dos clientes, tolerância da participação experimental próxima de 20%, sementes, algoritmos e orçamento computacional. O protocolo implementado de OS, com parâmetros congelados e 90 carteiras, está na seção 15. As dimensões adicionais de câmbio, correlação e escala permanecem futuras. A avaliação comercial offline está na seção 12; nenhum experimento sintético demonstra validação industrial real.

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
| Violação de capacidade | $v_{f,m}=\max(0,\sum_{i\in I_{f,m}}\tau_{i,f,m}q_i\widehat P_i-B_{residual,f,m})$, em horas |
| Viabilidade | Verificar capacidade, margem e limites com tolerâncias registradas; distinguir inviabilidade de falha numérica |
| Utilização residual esperada | $U_{f,m}=\sum_{i\in I_{f,m}}\tau_{i,f,m}q_i\widehat P_i/B_{residual,f,m}$, somente para residual positiva |
| Utilização efetiva esperada | $(\widehat L_{regular,f,m}+\sum_{i\in I_{f,m}}\tau_{i,f,m}q_i\widehat P_i)/B_{efetiva,f,m}$, somente para capacidade efetiva positiva |
| Concentração comercial | Participação realizada da ACME Corporation e dos demais clientes no faturamento do mesmo período; comparar com a hipótese aproximada de 20% |
| Escalabilidade | Vazão, memória e tempo por perfil de geração; distinguir linhas históricas, requisições de teste e dimensão das carteiras |
| Tempo computacional | Tempo do solver e tempo total incluindo inferência e comunicação, com hardware e orçamento registrados |
| Sensibilidade | Variação de preços, contribuição e viabilidade diante de custo, câmbio, eficiência, demanda e parâmetros do modelo |
| Sobrecarga simulada | Frequência e magnitude de excesso de demanda realizada sobre capacidade, por fábrica/recurso e cenário |

Razões com denominador nulo ou negativo devem ser reportadas como não aplicáveis, acompanhadas do diagnóstico de capacidade. Os resultados implementados estão na seção 15; dimensões não executadas permanecem identificadas como futuras.

## 10. Limitações e integração

Os dados são sintéticos e não há validação comercial real. O comportamento do gerador não demonstra comportamento de clientes industriais, e ganhos simulados não constituem evidência de ganho financeiro em operação.

A regressão logística pode não representar efeitos não lineares, mudanças temporais, endogeneidade do preço ou correlações entre propostas. Calibração não elimina erro de especificação nem assegura validade causal. A otimização pode explorar erros preditivos e extrapolações; os limites comerciais e o domínio de validação devem restringir essa exposição.

A capacidade em expectativa não garante atendimento em todas as realizações, e a previsão regular também contém incerteza. A unidade e o roteiro de atendimento são parâmetros prévios. Não se otimiza a escolha da fábrica nem se representa sequenciamento, estoques, preparações, seleção de propostas ou decisões de capacidade. Coeficientes de carga em vários recursos não representam um escalonamento temporal da produção. Cenários cambiais são análises de sensibilidade, não previsões próprias do dólar.

| Disciplina | Contrato planejado | Validação necessária |
| --- | --- | --- |
| ID | SKU/fábrica/recurso, elegibilidade, roteiro fixo, CPV, custo incremental, câmbio, produtividade, horas, eficiência, demanda regular e capacidade residual por horizonte | Unidades, rateios, evitabilidade, exclusão de cotações e qualidade |
| SD | Cotação, cliente/segmento/Key Account, fábrica atribuída, preço candidato, contexto, probabilidade e versão do modelo/pipeline | Contrato, sinal da sensibilidade a preço, calibração e rastreabilidade |
| OS | Carteira com atendimento fixo, preços conjuntos centralizados, contribuição esperada, carga por fábrica/recurso e diagnóstico de viabilidade | Restrições originais, cenários, tolerâncias e reprodutibilidade |

O [diagrama integrado D2](diagramas/arquitetura.d2) distingue a Fundação, a expansão industrial implementada e as integrações futuras; os contratos detalhados de custo e capacidade são definidos neste documento. A [Fundação](diagramas/fundacao.d2) continua representando apenas a base existente. Nenhum componente planejado passa a implementado por esta evolução documental.

O [roadmap](roadmap.md) registra as atividades e critérios de validação. Referências por disciplina: [Integração de Dados](disciplinas/integracao-de-dados.md), [Sistemas Distribuídos](disciplinas/sistemas-distribuidos.md) e [Otimização de Sistemas](disciplinas/otimizacao-de-sistemas.md). Clientes/segmentos, gerador comercial e pipeline preditivo offline estão implementados, com desenvolvimento e experimental executados. Gateway, serviço de inferência e lotes comerciais Kafka estão validados. O cenário fabril sintético, custos e capacidade consolidados estão implementados na Entrega 2; o solver está implementado na seção 15, enquanto o streaming industrial definitivo permanece pendente e os experimentos Kubernetes de SD estão registrados na seção 16. Nenhuma data, tag acadêmica ou escopo histórico da Fundação é alterado por essa expansão.

## 11. Arquitetura distribuída e validade dos experimentos

### 11.1. Decisão de implantação e topologia a validar

O [ADR-003](adr/003-portabilidade-e-implantacao-aws.md) estabelece produtores de telemetria independentes para matriz, Filial 01 e Filial 02, comunicação assíncrona via Kafka e processamento analítico/precificação centralizados. A independência será representada por processos ou containers identificados, sem exigir infraestrutura física por unidade fabril. Cada evento deverá permitir identificar fábrica, máquina, origem, evento e instante de emissão; versionar esquema e registrar ingestão para acompanhar reentregas e atrasos.

A execução integralmente local é a decisão definitiva desta versão acadêmica: SeaweedFS, MongoDB, Kafka, Spark, Airflow, serviços Python, Prometheus/Grafana e interface de precificação via localhost. Docker Compose organiza os serviços; Kubernetes local com kind mantém os requisitos de replicação, HPA, escalabilidade e recuperação. Não há implantação AWS nem dependência de créditos, contas ou serviços externos de infraestrutura.

O Makefile centraliza operação, testes, reprodução dos experimentos e, conforme implementadas, demonstrações por disciplina. `make help` lista apenas comandos existentes. O GitHub mantém código, configuração, documentação e evidências pequenas; grandes bases locais permanecem fora do Git. Containerização, configuração externa, dependências fixadas e API S3 preservam portabilidade futura, fora do escopo acadêmico atual.

A Fundação, o pipeline comercial, gateway/inferência FastAPI e Kafka comercial com consumidor são as implementações existentes. A Entrega 2 acrescenta geração industrial em lote, Spark/Airflow e portal de indicadores. A seção 15 acrescenta otimização e recomendação no portal. Produtores independentes por fábrica via Kafka ainda precisam de implementação e evidência. Kubernetes/HPA e Prometheus/Grafana de SD foram validados na seção 16. O requisito de API externa de ID permanece, com tratamento de falha e alternativa local reproduzível; não estabelece dependência de infraestrutura de nuvem.

### 11.2. Controle experimental

| Fator | Variação planejada | Controle necessário |
| --- | --- | --- |
| Produtores | Quantidade de processos ativos e taxa de eventos por fábrica | Identidades e sementes independentes, mesmo cenário industrial e duração |
| Consumidores e réplicas | Paralelismo analítico, inferência e processamento assíncrono | Partições, grupos de consumo, política de commit, filas e limites de recursos registrados |
| Nós e ambiente | Docker Compose e Kubernetes local com kind, multinó conforme recursos | Número de nós, topologia, CPU, memória, disco, rede e serviços concorrentes registrados |
| Indisponibilidade de produtor | Parar um gerador; em ensaio separado, interromper sua comunicação | Distinguir ausência de geração de falha de entrega e comprovar continuidade das demais fábricas |
| Falha e recuperação | Reiniciar consumidor, pod/nó ou broker no escopo autorizado | Retenção, persistência, replicação, ponto da falha e offsets antes/depois documentados |
| Restauração e reprocessamento | Restaurar/reprocessar os mesmos dados no SeaweedFS e no catálogo local | Manifestos, hashes, schemas, versões de custos/modelo e política de idempotência |

Para cada execução, registrar versão do código e imagens, configurações de ambiente, sementes, recursos, aquecimento, duração, réplicas, falhas injetadas e evidências de recuperação. O número de nós kind não é o número de máquinas industriais nem o de fábricas. Aumentar produtores ou réplicas de serviço não aumenta automaticamente a capacidade produtiva na função objetivo.

Utilizar as mesmas carteiras, fábricas de atendimento fixas, custos, modelo e restrições para comparar alternativas de implantação. Identificar os snapshots das entradas e controlar sua atualidade; diferenças numéricas deverão ser confrontadas com tolerâncias previamente declaradas. Com dados e modelo congelados, a mudança de ambiente deve preservar o comportamento econômico, embora possa alterar latência e vazão. Limites de recursos locais e experimentos não executados devem ser registrados, sem selecionar posteriormente apenas resultados favoráveis.

### 11.3. Métricas operacionais e recuperação

| Métrica | Protocolo proposto |
| --- | --- |
| Latência de telemetria | Tempo entre emissão e disponibilização na camada analítica definida; reportar mediana, p95 e p99, unidade e pontos de instrumentação |
| Latência de precificação | Tempo da requisição web ao resultado, separando gateway, inferência, fila, solver e persistência |
| Vazão | Eventos/cotações concluídos por segundo, acompanhados de erros, reentregas e duplicatas |
| Lag e drenagem | Atraso do consumidor e tempo de escoamento da fila após retomada, com offsets e retenção registrados |
| Continuidade por fábrica | Eventos recebidos por unidade enquanto um produtor está indisponível; registrar lacunas sem inventar leituras faltantes |
| Recuperação | Tempo entre falha e restauração do serviço/consumo; identificar dados não recuperados, reprocessados e efeitos duplicados |
| Recursos | CPU, memória, disco, tráfego e configuração de réplicas/nós durante o ensaio |
| Reprodutibilidade e portabilidade | Reconciliar dados, modelos, contratos e resultado de uma cotação após restauração ou mudança de configuração local; outros ambientes ficam fora do escopo |
| Recursos de execução | CPU, memória, disco e retenção por período/carga concluída, instrumentados com Prometheus e visualizados no Grafana para os serviços SD do kind |

Latências entre processos requerem relógios sincronizados e incerteza de medição registrada; relógios monotônicos servem a durações dentro do mesmo processo, sem comparar origens distintas. Em lotes assíncronos, distinguir tempo de aceitação da submissão e tempo até o resultado final. Falhas e requisições sem conclusão devem ser reportadas, não excluídas silenciosamente dos percentis.

A retomada de um produtor não garante recuperação de eventos que não foram gerados ou persistidos. Definir separadamente geração, envio, confirmação e armazenamento; reconciliar identificadores para medir perdas e duplicatas. Sem buffer durável na origem ou retenção suficiente, não pressupor reenvio completo. A validação da idempotência Bronze deve avaliar os efeitos no armazenamento, além das confirmações Kafka.

Registrar o alcance de cada ensaio: remover um nó kind em um único host testa falha lógica, não indisponibilidade física independente. Um broker único não demonstra tolerância por replicação; múltiplas réplicas sem armazenamento ou domínios independentes também não comprovam alta disponibilidade. Se recursos não permitirem o ensaio multinó, reportar a limitação e o experimento não executado.

### 11.4. Relação com a modelagem econômica e escalabilidade

Atrasos ou ausência de telemetria podem tornar custos e capacidade desatualizados. Antes de precificar, verificar versão, período e qualidade das entradas. A política de atualidade, os limites de atraso e a reação a dados indisponíveis deverão ser definidos e avaliados; não substituir uma fonte ausente por custo ou demanda igual a zero. Medir o impacto na contribuição esperada e na viabilidade, mantendo a fábrica de atendimento como parâmetro e sem redistribuir automaticamente a produção.

Os perfis de 10 mil, 500 mil e 5 milhões de cotações continuam escalas de geração e carga computacional. Associar eventos e cotações a uma instância econômica identificada, evitando que replay Kafka ou réplica de teste duplique demanda industrial, receita ou capacidade. Registrar separadamente histórico, taxa de submissão e dimensão da carteira otimizada.

Comparações entre Compose e kind deverão explicitar recursos compartilhados, contenção, rede, colocação dos serviços e armazenamento. Desempenho em um host não demonstra disponibilidade entre hosts independentes. A implantação SD isolada, persistência e retomada estão registradas na seção 16; a tolerância à perda física do host não foi demonstrada; os ensaios locais de latência/recuperação de SD estão na seção 13; há ensaio exploratório multinó de SD no mesmo host, sem garantia de recuperação física. Os ganhos de contribuição da seção 15 são exclusivamente sintéticos.

### 11.5. Prazo interno e preservação das evidências

A meta interna é concluir em **06/12/2026 (domingo)** a versão final integrada, com todos os requisitos funcionais, científicos e tecnológicos das três disciplinas, sem recorte de MVP. Preservam-se os prazos oficiais: SD Checkpoint 2 em 04/12; OS trabalho final e artigo em 06/12; ID Entrega 2 em 08/12; SD final em 14/12; ID Entrega 3 em 17/12. A meta não substitui validação nem transforma itens planejados em implementados.

Cada etapa intermediária deverá manter documentação específica, comandos Make reproduzíveis, testes, evidências e tag acadêmica do commit validado. Não mover tags históricas ou sobrescrever implementações em andamento. Após domingo, o planejamento se concentra nas submissões, apresentações, estudos e eventuais correções. Registrar limitações e pendências efetivas nos respectivos marcos, conforme o [roadmap](roadmap.md).

## 12. Evidência implementada — geração e regressão logística offline

A primeira etapa do Checkpoint 2 de SD está implementada em [comercial](../comercial/), com hipóteses em [comercial-v1.json](../configs/comercial-v1.json), dependências fixadas e [pipeline experimental versionado](../modelos/aceite-v1/). A execução, o contrato Python, a justificativa de cada parâmetro e as limitações estão em [Geração comercial e modelo de aceite — v1](resultados/aceite-v1.md); os valores completos e bins de calibração estão em [aceite-v1.json](resultados/aceite-v1.json).

Foram geradas 10 mil cotações no desenvolvimento e 500 mil em 50 instâncias independentes no experimental, preservando os SKUs e a elegibilidade fabril. O perfil de 5 milhões está configurado e não foi executado. O cadastro contém 5.000 clientes e cinco segmentos; o histórico cobre 36 meses. Os efeitos latentes do gerador não são fornecidos ao modelo.

O histórico utiliza apenas desfechos estritamente anteriores à cotação e é isolado por cliente/instância. A divisão temporal 70/15/15 é feita por quantis de emissão, com purga de rótulos indisponíveis nos cortes. Validação/teste têm histórico atualizado de modo prequential, mas preprocessing e estimador permanecem ajustados exclusivamente no treino. Isso explicita a regra operacional da avaliação, sem usar rótulos futuros nem ajustar o modelo no teste.

O pipeline usa ColumnTransformer, OneHotEncoder, imputação/padronização e LogisticRegression; quantidade recebe log1p. Compara candidatos com/sem indicador de Key Account por log loss da validação e exige sensibilidade negativa ao preço. O baseline probabilístico usa a frequência de aceite do treino. Não há calibração pós-hoc ou seleção por resultado do teste.

| Perfil | Modelo selecionado | Log loss teste | Brier | ROC-AUC |
| --- | --- | ---: | ---: | ---: |
| Desenvolvimento | Com Key Account | 0,651738 | 0,230607 | 0,656193 |
| Experimental | Sem Key Account | 0,633460 | 0,221715 | 0,689341 |

Ambos superaram o baseline em log loss, Brier e discriminação. Foram verificadas zero violações da relação inversa ao preço em 1.000 contextos e 11 preços; calibração, métricas por segmento e Key Account e limitações dos recortes são reportadas sem alegar validade comercial real. A escolha sem indicador no experimental decorre de melhora inferior ao limiar predefinido de 0,0001, não da remoção do histórico do cliente.

A participação de receita da ACME foi 20,0322% no desenvolvimento e, no experimental, média por instância de 18,9706% (16,6140%–22,2547%). A referência sintética da matriz foi excedida em 23 células mês/SKU entre as instâncias experimentais, evidência de pressão de capacidade, sem forçar recusa de cotações. Nenhuma capacidade de filial foi inventada ou validada. A referência de horas/eficiência/reserva não é um forecast nem substitui a modelagem industrial futura.

Na primeira etapa, 27 testes passaram e a evidência cobriu geração/predição offline. Gateway, API e Kafka foram validados posteriormente, conforme a seção 13, preservando os resultados anteriores. Naquela etapa, forecast, CPV e otimização continuavam pendentes; o CPV foi implementado posteriormente na seção 14. AWS está fora do escopo.

## 13. Checkpoint 2 — inferência distribuída e mensageria local

O [Checkpoint 2 de SD](entregas/checkpoint-2.md) disponibiliza serviço de inferência e gateway FastAPI em processos/containers independentes, Kafka/KRaft, consumidor e persistência MongoDB. O pipeline experimental da seção 12, seus coeficientes, dependências e hash foram preservados; não houve treinamento ou seleção pelo resultado dos testes de rede.

O contrato calcula preço relativo a partir dos preços candidato/referência, valida atributos e elegibilidade da fábrica previamente atribuída e devolve UUID, probabilidade e versão do modelo. Histórico continua sendo entrada causal sob responsabilidade do chamador; a API não o reconstrói. Identificadores de cliente/fábrica/instância/cotação são contexto e correlação, não novas variáveis de decisão.

A avaliação compara probabilidades síncronas e em lote para as mesmas cotações, com o mesmo pipeline/atributos. Mede latência de 20 chamadas e tempo ponta a ponta de um lote de 20 cotações; o tempo do trabalhador antes da gravação final é reportado separadamente. A espera da outbox e o polling de consulta afetam o tempo total. São ensaios descritivos locais, sem aquecimento formal, intervalos de confiança ou generalização a carga de produção.

A evidência real inclui rejeição de entrada inválida, conflito de UUID/conteúdo, reentrega com offset confirmado sem segundo efeito lógico e parada/retomada de inferência, consumidor, Kafka e MongoDB. Idempotência é validada para lotes comerciais, sem transferir essa conclusão à Bronze de sensores. Não há transação distribuída MongoDB/Kafka, garantia global exatamente uma vez ou alta disponibilidade física com broker/host únicos.

Bases comerciais de desenvolvimento e experimental foram publicadas como Parquet no SeaweedFS, com manifesto e hashes reconciliados. As 50 instâncias experimentais mantêm separação e não são somadas como receita, demanda ou capacidade industrial única. No escopo histórico do Checkpoint 2, Silver/Gold, CPV e plausibilidade das filiais permaneciam pendentes. A evolução sintética de ID está na seção 14, sem validar uma indústria real.

JSONs de [integração](entregas/integracao-sd.json), [falhas](entregas/falhas-sd.json) e [ambiente/testes](entregas/validacao-sd.json) registram os resultados efetivos. A entrega não antecipa Spark, Airflow, Kubernetes, solver ou interface final, nem altera a meta interna integral de 06/12 e os prazos oficiais.


## 14. Entrega 2 de ID: implementação industrial e validação

A [Entrega 2](entregas/entrega-2.md) implementa o cenário de três fábricas e sete recursos, preservando integralmente M-01 a M-03 e os três SKUs da Fundação. Os novos recursos são M-04/Filial 01/SKU-100/100 un/h, M-05/Filial 01/SKU-200/180 un/h, M-06/Filial 02/SKU-200/220 un/h e M-07/Filial 02/SKU-300/300 un/h. Todos mantêm quatro sensores. Novos parâmetros de eficiência, horas, tarifas, custos, CIF e exposição cambial são hipóteses sintéticas versionadas, não estimativas reais.

As novas coleções `industrial_produtos`, `industrial_fabricas`, `industrial_maquinas`, `industrial_roteiros`, `industrial_custos` e `industrial_clientes` preservam snapshots por hash da configuração. O legado `maquinas`/`custos_sku` permanece intacto. O contrato v1 utiliza um recurso dedicado por SKU/fábrica e roteiro fixo; não decide fábrica ou preço.

A ACME Corporation é registrada como cliente cativo intragrupo, com fornecimento exclusivo pela AcmeTech. Necessidades regulares já comprometidas da ACME são separadas da previsão concorrencial. A fração de unidades regulares configurada não equivale à participação histórica no faturamento, cuja referência de 20% continua hipótese comercial. A demanda regular exclui a carteira futura e não é calculada somando cotações do gerador comercial. O modelo comercial v1 permanece inalterado; exclusividade não implica aceite obrigatório de novas cotações. Antes dos experimentos de OS, avaliar e versionar eventuais mudanças desse mecanismo.

### 14.1. Reprodução e qualidade

O gerador industrial usa sementes por fábrica/recurso, intervalos e IDs estáveis; produz telemetria, registros de produção, horas e demanda regular em tabelas separadas. Quantidade produzida deriva de horas, produtividade e eficiência, sem inferência a partir da potência. Taxas de anomalias, lacunas e duplicatas são configuráveis. Uma mesma configuração reproduz os bytes Bronze; conteúdo divergente no mesmo endereço é recusado.

Spark 3.5.5 lê Parquet pelo S3A do SeaweedFS, enriquece com o snapshot MongoDB e valida tipos, chaves, duplicatas, referências, limites e datas. Silver preserva rejeitados e todos os motivos. A reconciliação efetiva foi 690 amostras de telemetria = 649 aprovadas + 41 rejeitadas, 21 registros produtivos aprovados e sete registros de demanda aprovados. Contagens de motivos podem se sobrepor; não são somadas como se fossem registros distintos.

### 14.2. Apuração econômica implementada

A integração energética usa retenção de ordem zero apenas entre amostras válidas consecutivas dentro do período produtivo. Lacunas superiores ao passo configurado, com tolerância de 1%, não são atravessadas. A cobertura relaciona as horas integradas às horas operadas. Com cobertura mínima de 80%, a energia total é estimada por `energia_integrada / cobertura`, assumindo representatividade da potência média dos intervalos válidos; integral observada e estimativa são publicadas separadamente. A menor cobertura observada foi 82,2917%. A ausência não aleatória de medições pode enviesar a extrapolação e deverá integrar análises de sensibilidade.

O CPV implementa material ajustado pelo cenário cambial, MOD, energia e CIF fixo dividido pela capacidade normal do mesmo horizonte. O custo incremental inclui material, energia e somente a fração evitável da MOD; a hipótese padrão dessa fração é zero, e CIF comprometido fica excluído. Não se usa a residual no denominador do CIF. A configuração padrão produz abaixo da base normal; produção acima dessa base é sinalizada como indisponível para revisão do rateio, sem apropriação excessiva silenciosa.

Capacidade nominal, efetiva, normal e residual seguem a seção 4. O contrato publica carga regular e residual em horas por fábrica/recurso, além das quantidades dedicadas por SKU. Déficits permanecem negativos. Ausência de demanda torna a capacidade residual indisponível; não invalida por si só um custo calculável. Ausência de produção ou cobertura suficiente torna o custo indisponível, sem converter valores faltantes em zero.

### 14.3. Contratos, temporalidade e evidências

O contrato `gold-industrial-1.0.0` possui [schema versionado](../contratos/gold-industrial-v1.schema.json) e validação Pydantic. Identifica dataset, fábrica, recurso, SKU, roteiro fixo, unidades, qualidade, observação, horizonte e corte informacional. O manifesto inclui configuração, hashes, origem Silver e instante físico de publicação. Consumidores de OS devem congelar o manifesto e conferir que observações, demanda e publicação já estavam disponíveis na decisão. O ponteiro atual do portal não substitui esse congelamento experimental.

A DAG Airflow `acmetech_industrial_v1` executou Bronze, Silver, Gold e validação em 34,17 s; a reexecução levou 8,94 s, com sucesso das quatro tarefas em ambas. Os 22 objetos do dataset permaneceram idênticos após reexecução, e 68 objetos anteriores foram conferidos sem alteração. Esses tempos são descritivos do host local, sem benchmark de escalabilidade ou garantia operacional. A amostra independente de M-01 reconciliou CPV de 15,2310310579 BRL/un, incremental de 12,9921421690 BRL/un e residual de 2,7666666667 h, com tolerância absoluta de 1e-9.

Evidências: [integração e cálculo manual](entregas/entrega-2/integracao-id.json), [contratos publicados](entregas/entrega-2/contratos-gold.json) e [testes industriais](entregas/entrega-2/junit-id.xml). Foram aprovados 23 testes industriais/Fundação e os 53 testes anteriores. O portal usa exclusivamente os Parquets Gold publicados, com filtros e interfaces administrativas; não é uma interface de recomendação de preços.

Spark executa em `local[2]`; Airflow usa LocalExecutor/PostgreSQL. A publicação de Parquet utiliza staging local e manifesto final, pois o rename de diretórios do committer padrão falhou no SeaweedFS 3.79. Tentativas incompletas sem manifesto não são consumidas. O escopo da Entrega 2 não inclui solver, streaming industrial definitivo, API externa, Kubernetes/HPA ou observabilidade final. A seção 15 acrescenta o solver preservando o aceite v1 como hipótese explícita; as demais evoluções permanecem futuras, sem AWS e sem mudança do objetivo interno de 06/12/2026.


## 15. Otimização implementada: preços, penalidades e experimentos

A implementação usa a Gold efetivamente publicada, o pipeline experimental `aceite-v1` e contexto comercial disponível antes do corte de 05/12/2026 às 00:00 UTC. Fábrica, recurso e horizonte são fixados por carteira. O preço é a única variável. O artigo definitivo permanece em revisão; o [substrato técnico](artigo-os/substrato.md) contém formulação, pseudocódigo, parâmetros, resultados e referências.

### 15.1. Derivada do modelo preservado

Se o preprocessing transforma preço relativo em `z_preco = (p/preferencia - media_treino) / escala_treino` e o estimador tem coeficiente `w_preco`, então:

$$
\widehat P_i=\sigma(a_i+\kappa_i p_i),\qquad
\kappa_i=\frac{w_{preco}}{escala_{treino}\,p_i^{ref}},\qquad
\widehat P_i'=\kappa_i\widehat P_i(1-\widehat P_i).
$$

O parâmetro $\kappa_i$ representa a inclinação logística por BRL. O coeficiente efetivo relativo é -4,424444844581602. O intercepto contextual é obtido pela função de decisão do pipeline em preço relativo 1, descontando esse coeficiente. Isso preserva one-hot, log1p da quantidade, imputação, indicadores de ausência e padronização dos demais atributos.

### 15.2. Função penalizada e escala

No modelo matemático não normalizado, `J = -F + rho × Σ max(0,g_j)^2`, com `g_j = carga_j - B_j`. A implementação utiliza `u_i = (p_i - l_i)/(t_i - l_i)`, `s_j = max(1, abs(B_j))` horas e `S = max(1, Σ q_i max(t_i-c_i,0))` BRL. Assim:

$$
\widetilde J(\mathbf u)=-F(\mathbf p)/S+\rho\sum_j\max(0,g_j(\mathbf p)/s_j)^2,
$$

$$
\frac{\partial\widetilde J}{\partial u_i}=(t_i-l_i)\left[-\frac{q_i(\widehat P_i+(p_i-c_i)\widehat P_i')}{S}
+2\rho\widehat P_i'\sum_j A_{ji}\frac{\max(0,g_j/s_j)}{s_j}\right],
$$

com `A_ji = horas_por_unidade × q_i` no recurso fixo da cotação. A normalização muda a interpretação numérica de `rho`; equivale a pesos `rho × S / s_j²` sobre violações originais, não a uma penalidade monetária única não escalada.

O gradiente usa Armijo, caixa `[0,1]`, penalidades 1, 10, 100, 1.000 e 10.000 e até 1.600 iterações por penalidade. A norma de referência é `||u - clip(u - gradiente, 0, 1)||_infinito <= 1e-4`, adequada a preços no limite. A capacidade é validada separadamente em horas com tolerância absoluta de `1e-4`; preços usam `1e-8` BRL. Estados penalizados inviáveis não são apresentados como recomendações. O melhor candidato viável e o iterado penalizado final têm métricas distintas.

O reparo explícito interpola preços até os tetos e encontra por bisseção um ponto com carga admissível, quando o diagnóstico monotônico confirma viabilidade. O uso é registrado e a referência comercial reparada permanece separada do markup original.

### 15.3. Carteiras, comparação e risco

São 21 cotações por carteira, três por recurso, em 30 sementes para cada cenário. Quantidades são calibradas à residual da Gold para atingir aproximadamente 45%, 98% ou 135% de utilização sob markup, sem alterar probabilidade ou capacidade. Os cenários são instâncias alternativas do mesmo horizonte. Referências de mercado derivam de observações anteriores ao corte; histórico usa somente desfechos disponíveis da instância comercial 0. Novas cotações não entram na demanda regular e os compromissos intragrupo permanecem separados.

Comparam-se estratégias comerciais (markup de 35% sobre CPV, individual e conjunta) e, separadamente, algoritmos conjuntos (gradiente e SA). O SA inicia no mesmo markup viável, perturba um preço normalizado por vez em até 0,12, usa `T0=0,02`, resfriamento 0,96, 30 tentativas por temperatura, `Tmin=1e-6` e penalidade 10.000. Isso resulta em 7.290 tentativas por execução. Critério de Metropolis: aceitar melhoria ou piora com probabilidade `exp(-deltaJ/T)`.

As 30 repetições variam carteiras e sementes, preservando a mesma carteira entre métodos. Não isolam somente a aleatoriedade do SA em uma instância fixa. A simulação complementar usa 5.000 vetores uniformes comuns entre estratégias por carteira, com aceites integrais Bernoulli independentes. A frequência de qualquer excesso entre sete recursos pode ser elevada mesmo com viabilidade em expectativa; não é uma garantia operacional.

A [entrega técnica](entregas/otimizacao-de-sistemas.md) registra reprodução e integração. Resultados completos, contagens de viabilidade, dispersão, tabelas LaTeX e quatro figuras estão em [os-v1](resultados/os-v1/). As limitações do modelo v1 e da exclusividade intragrupo são preservadas; não houve retreinamento. O artigo definitivo e a política para risco produtivo permanecem pendentes.


## 16. Validação distribuída da entrega final de SD

Em 13/12/2026, os serviços comerciais foram implantados em um kind com um control-plane e dois workers, isolados da plataforma Compose. A [entrega final](entregas/sd-final.md) registra versões, recursos, configurações, métricas e limitações; o [ADR-006](adr/006-kubernetes-local-seguranca-e-observabilidade.md) define segurança e observabilidade. O modelo de aceite v1, os contratos comerciais, as entradas industriais e os algoritmos de OS permanecem preservados.

### 16.1 Unidade experimental e protocolo

A unidade experimental de infraestrutura é a execução de requisições HTTP e lotes comerciais de até 100 cotações. Essas requisições exercitam o modelo existente; não acrescentam demanda industrial, não alimentam treinamento e não modificam as carteiras econômicas de OS. O HPA varia somente o número de réplicas do serviço de inferência. CPU de referência de 100m e alvo de 60% são parâmetros operacionais do ensaio, sem interpretação produtiva ou econômica.

Registrar a concorrência, duração, códigos HTTP, latências observadas no cliente e a série temporal de réplicas/utilização retornada pelo HPA. Verificar crescimento e redução sem carga artificial de CPU. A latência síncrona inclui TLS, gateway e inferência; o tempo de lote distingue processamento no consumidor e espera ponta a ponta. São medições exploratórias de uma máquina com serviços Compose concorrentes, sem inferência estatística de ganho de desempenho ou SLA.

Os ensaios de falha interrompem consumidor, inferência e broker, recriam pods e verificam persistência. Distinguir requisição recusada, lote persistido ainda não publicado, execução em retentativa e resultado concluído. A outbox é testada pela interface de loopback do pod quando a readiness retira o gateway do serviço público; isso não representa disponibilidade pública durante falha da dependência. A recuperação deve preservar UUID/hash, correlação, número de resultados e contagem única de conclusão, com confirmação Kafka posterior à persistência.

### 16.2 Integridade e observabilidade

Comparar probabilidades dos fluxos síncrono e assíncrono sob os mesmos atributos, exigir o hash do artefato e preservar as validações de elegibilidade. Não retreinar nem recalibrar o modelo para obter melhor resultado de infraestrutura. A rejeição de credenciais, operações não autorizadas e tráfego indevido é validada separadamente da qualidade probabilística do modelo.

Usar métricas com labels limitados a serviço, rota, método e status; a identificação individual fica nos logs JSON e nos cabeçalhos de correlação. `traceparent` acompanha o caminho gateway–inferência e gateway–outbox–Kafka–consumidor–inferência. O dashboard consulta métricas reais; o rastreamento utiliza logs correlacionados, sem backend externo de spans.

Os testes de regressão de ID/OS, as simulações e as auditorias matemáticas do portal verificam compatibilidade com o novo transporte. Conferir hashes dos arquivos protegidos e inventário do Lakehouse antes/depois. O incidente real de disco interrompeu um ensaio; a evidência é mantida, a carga foi repetida após a recuperação e o preparo passou a verificar a partição do Docker. Não comparar o ensaio interrompido com uma execução estável como se fossem repetições equivalentes.

### 16.3 Limites de validade

Nós kind são containers no mesmo host, sem independência física. MongoDB e Kafka únicos dependem de reinício e persistência local; volumes não são backup ou tolerância à perda do disco. O HPA demonstra uma resposta operacional às métricas, sem garantir redução de latência, escalabilidade linear ou capacidade industrial adicional. O TLS local autoassinado, as exceções do Metrics Server e a autenticação interna limitada ao ambiente de demonstração estão explicitados na entrega. Streaming industrial, API externa e alertas de processo continuam sob a Entrega 3 de ID.
