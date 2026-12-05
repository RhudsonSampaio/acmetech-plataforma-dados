# Substrato técnico do artigo de Otimização de Sistemas

Título sugerido: **Precificação de carteiras industriais com regressão logística, gradiente com penalidades e Simulated Annealing**.

Este documento reúne a formulação, as decisões e as evidências para redação e revisão do artigo. Os valores consolidados são produzidos pelos experimentos em [os-v1](../resultados/os-v1/). O texto definitivo, a escolha final do template e a submissão permanecem sob revisão autoral.

## Requisitos e fontes locais

O arquivo `OS_Trab-Final.pdf` exige problema prático, modelagem, implementação e artigo em template Abakós, SBC ou IEEE. A estrutura inclui introdução, revisão da literatura com pelo menos dois trabalhos relacionados de periódico publicados desde 2023, metodologia, estudo experimental e conclusão. O documento não informa limite de páginas. O parecer da proposta e instruções posteriores de submissão precisam ser confirmados; não há aprovação presumida.

Foram consultados `Downloads/OS_TP2.pdf`, os notebooks `OS_TP2_Questao_1.ipynb`, `OS_TP2_Questao_2.ipynb`, `OS_TP2_Questao_3.ipynb` e `OS_TP2_Questao_4_2_Celulas.ipynb`, além de `Downloads/course_files_export(4)/OS_PNL.pdf` e `SA.pdf`. A questão 2 utiliza penalidade quadrática progressiva; a questão 3 utiliza Armijo e SA. A tolerância de referência é `1e-4`. As implementações foram adaptadas ao problema de preços e às suas escalas; os materiais originais não são copiados para o repositório. [Identificação dos materiais](materiais-consultados.json).

## Introdução: problema e objetivos

Problema de pesquisa: em um cenário industrial sintético com capacidade residual por recurso, como o gradiente com penalidades e o SA se comportam na recomendação de preços que maximizam contribuição esperada, utilizando probabilidades de aceite de um modelo preservado?

Objetivo geral: implementar e avaliar a precificação conjunta de uma carteira, separando viabilidade econômica em expectativa, desempenho numérico e risco de sobrecarga realizada.

Objetivos específicos: derivar e validar sensibilidades do modelo; implementar dois métodos; comparar estratégias comerciais nas mesmas entradas; verificar resultados por SLSQP e grade; medir contribuição, uso produtivo, tempo, violações e sobrecarga; integrar a recomendação ao portal local.

Trecho proposto:

> O preço de uma cotação afeta simultaneamente sua contribuição unitária e sua probabilidade de aceite. Em uma carteira com recursos produtivos compartilhados, decisões individuais podem exceder a capacidade residual. Este trabalho avalia a recomendação conjunta de preços em um cenário industrial sintético, combinando regressão logística preservada e métodos de otimização não linear.

Substrato: função econômica e capacidade em [modelagem.py](../../otimizacao/modelagem.py); comparação comercial em `resultados.csv`; elegibilidade e recursos nos contratos Gold. O problema representa capacidade em expectativa, sem estoques, setup, sequenciamento ou seleção de fábricas.

## Revisão da literatura: argumentos e referências

Os materiais de Gouvêa fundamentam gradiente, penalidades e SA. Kirkpatrick, Gelatt e Vecchi (1983) descrevem a relação entre recozimento e otimização e sustentam o uso de movimentos de piora sob resfriamento. O orçamento finito adotado aqui não estabelece convergência global.

| Trabalho de periódico | Contribuição pertinente | Relação e diferença em relação à AcmeTech |
| --- | --- | --- |
| [Ikeda et al. (2023)](https://doi.org/10.1016/j.orp.2023.100290), Operations Research Perspectives, 11, 100290 | Integra previsão de demanda e otimização de preços com árvores de regressão e formulação inteira mista | Sustenta a ligação entre previsão e decisão. A AcmeTech mantém regressão logística e usa métodos contínuos, com capacidade fabril fixa |
| [Li e Zheng (2024, online em 2023)](https://doi.org/10.1287/mnsc.2023.4963), Management Science, 70(9), 5985-6001 | Estuda precificação com informação externa, demanda desconhecida e estoque limitado ao longo do tempo | Relaciona preço, incerteza e recurso escasso. A AcmeTech faz comparação retrospectiva de um horizonte com modelo já estimado, sem aprendizagem online |

Ambos atendem ao recorte temporal de publicações desde 2023. Os métodos e resultados desses trabalhos não são apresentados como resultados da AcmeTech. Os registros bibliográficos estão em [referencias.bib](referencias.bib). A documentação [SLSQP 1.15.3](https://docs.scipy.org/doc/scipy-1.15.3/reference/optimize.minimize-slsqp.html) sustenta somente a configuração da referência numérica.

## Metodologia: formulação e derivação

Cada cotação $i$ tem quantidade $q_i$, custo incremental $c_i$, CPV $v_i$, referência de mercado $r_i$, margem mínima $m_i$ e contexto $x_i$ fixos. A matriz $A_{ji}$ contém horas por unidade multiplicadas por quantidade, no recurso previamente atribuído. O orçamento $B_j$ é a residual da Gold, descontada a demanda regular.

$$
\max_{\mathbf p} F(\mathbf p)=\sum_i q_i(p_i-c_i)P_i(p_i,x_i),
\qquad AP(\mathbf p)\leq B,
$$

$$
l_i=\max\{v_i/(1-m_i),0{,}75r_i\},\quad t_i=1{,}45r_i,\quad l_i\leq p_i\leq t_i.
$$

O piso utiliza margem sobre receita, distinta de markup sobre custo. Os percentuais por SKU são 18%, 20% e 15%; a política tradicional usa `1,35 × CPV` limitada à caixa. Os limites relativos são interiores ao intervalo `[0,65; 1,55]` configurado no gerador do treinamento. Eles restringem extrapolação de preço, sem demonstrar identificação causal da resposta.

O preprocessing padroniza preço relativo pela escala ajustada no treino. Com coeficiente padronizado $w$ e escala $s_p$, define-se $\beta=w/s_p=-4{,}424444844581602$ e $\kappa_i=\beta/r_i$:

$$
P_i=\sigma(a_i+\kappa_i p_i),\quad
P_i'=\kappa_iP_i(1-P_i),\quad
\frac{\partial F}{\partial p_i}=q_i[P_i+(p_i-c_i)P_i'].
$$

O intercepto $a_i$ preserva todos os demais efeitos do pipeline, incluindo categorias, logaritmo da quantidade, imputação, indicadores de ausência e escala. Probabilidades são confrontadas com o pipeline nos pisos, tetos e pontos interiores, e com a inferência HTTP nos preços recomendados. Derivadas são confrontadas por diferenças finitas.

Para $g_j=(AP)_j-B_j$, a função teórica é `J = -F + rho × Σ max(0,g_j)^2`. A implementação normaliza `u_i=(p_i-l_i)/(t_i-l_i)`, `s_j=max(1,abs(B_j))` horas e `S=max(1,Σ q_i max(t_i-c_i,0))` BRL:

$$
\widetilde J=-F/S+\rho\sum_j\max(0,g_j/s_j)^2,
$$

$$
\frac{\partial\widetilde J}{\partial u_i}=(t_i-l_i)\left[-\frac{q_i[P_i+(p_i-c_i)P_i']}{S}
+2\rho P_i'\sum_j A_{ji}\frac{\max(0,g_j/s_j)}{s_j}\right].
$$

No objetivo não normalizado, isso equivale a pesos de penalidade `rho × S/s_j²`. O valor numérico de `rho` não deve ser interpretado sem essas escalas. A norma de parada na caixa é `max(abs(u - clip(u - gradiente,0,1))) <= 1e-4`. A verificação original de capacidade admite `1e-4` hora, e a de preços, `1e-8` BRL. Não se usa a norma do gradiente irrestrito para rejeitar um ponto estacionário no limite de preço.

Déficit prévio, piso acima do teto, horizonte incompatível ou custo indisponível impedem recomendação. Como o efeito do próprio preço é negativo e as cargas são não negativas, o vetor de tetos minimiza todas as cargas dentro da caixa. Se ele viola capacidade, a carteira não possui solução admissível nesse domínio. Uma falha de convergência local, isoladamente, não é prova de inviabilidade.

## Algoritmos: pseudocódigo e parâmetros

Gradiente com penalidades:

```text
validar entradas, caixa e carga nos tetos
iniciar no markup viável; guardar melhor solução viável
para rho em [1, 10, 100, 1000, 10000]:
    repetir até 1600 iterações:
        calcular J e gradiente analítico nas variáveis normalizadas
        registrar contribuição, violação, norma e melhor viável
        parar a etapa se norma na caixa <= 1e-4
        buscar passo por Armijo, iniciando em 1 e reduzindo pela metade
        atualizar u = clip(u - passo × gradiente, 0, 1)
        atualizar melhor candidato que atende às restrições originais
    avaliar reparo explícito do candidato em direção aos tetos
    encerrar se estacionariedade e viabilidade forem satisfeitas
validar e retornar a melhor solução viável; registrar estado penalizado final
```

SA:

```text
iniciar na mesma solução viável e criar gerador com a semente registrada
T = 0.02; rho = 10000
enquanto T > 1e-6:
    repetir 30 tentativas:
        sortear um preço normalizado e somar uniforme em [-0.12, 0.12]
        limitar o vizinho à caixa
        aceitar melhora ou aceitar piora com probabilidade exp(-deltaJ/T)
        guardar melhor estado penalizado e melhor solução viável separadamente
    registrar evolução e multiplicar T por 0.96
avaliar reparo explícito do melhor estado penalizado
validar e retornar a melhor solução viável
```

O SA realiza 7.290 tentativas. Temperatura e amplitude são definidas na escala normalizada: há exploração inicial de pioras e movimentos locais ao longo do resfriamento. O gradiente avalia derivações analíticas; o SA usa amostragem. Os orçamentos são distintos e os tempos são reportados, sem equiparar iteração de um método a tentativa do outro.

O reparo parte de um vetor candidato e aumenta seus preços no segmento até os tetos, utilizando 45 passos de bisseção. Redução monotônica da carga permite encontrar um ponto admissível quando os tetos são viáveis. Não é projeção no conjunto completo e pode ser conservador. Sua aplicação ao markup recebe nome próprio, `markup_viavel`; a política original permanece identificada, inclusive quando inviável.

## Desenho experimental

São 30 sementes, de 20261206 a 20261235, aplicadas em três cenários: ociosa, limite e gargalo. Cada carteira possui 21 novas cotações, três por recurso. Quantidades inteiras são calibradas para utilização aproximada de 45%, 98% ou 135% da residual sob markup, com pequenas diferenças por arredondamento e contexto. Gold, probabilidades e demanda regular não são alteradas para produzir esses níveis.

Os sete recursos preservam custos e capacidades diferentes entre fábricas. Uma carteira não é um histórico de 10 mil ou 500 mil cotações. Cenários/repetições são alternativas e não devem acumular demanda econômica.

O contexto utiliza 256 clientes selecionados da base de 5.000, incluindo ACME. A seleção do pool é reproduzível; os demais clientes das carteiras são sorteados desse pool. O histórico é calculado somente com desfechos anteriores ao corte de uma única instância comercial publicada. Cada carteira inclui uma nova cotação da ACME; seus compromissos regulares já estão descontados na Gold. Não se força receita de 20% nem aceite obrigatório.

A referência por SKU é a mediana de mercado dos últimos 30 dias de emissão disponíveis, com perturbação sintética pré-fixada de até 2% por cotação. A publicação Gold e o commit do modelo antecedem o corte; o experimento é retrospectivo. Custos, capacidade, contextos, modelo, parâmetros e carteiras são congelados com hashes.

Cada carteira é compartilhada entre as estratégias. Variações nas 30 repetições combinam diferenças de carteira e aleatoriedade do SA; não constituem 30 execuções de SA na mesma instância. A simulação complementar usa 5.000 vetores uniformes comuns entre estratégias e aceites integrais independentes. A métrica de sobrecarga é a frequência de excesso em pelo menos um dos sete recursos. A previsão regular é mantida fixa; incerteza adicional dessa fonte não foi simulada.

## Resultados e interpretação

Os valores consolidados são apresentados em [resultados consolidados](resultados.md), gerados dos CSVs executados. Preservar a distinção entre estratégias e algoritmos:

1. Comparar markup, individual e conjunta nas mesmas carteiras, identificando violações. O markup reparado é a referência comercial viável, quando necessário.
2. Comparar gradiente e SA na mesma otimização conjunta; utilizar SLSQP para verificar proximidade numérica, sem tratá-lo como método principal ou certificado global.
3. Relacionar convergência e tempos aos diferentes orçamentos de busca. A tolerância na caixa é normalizada; a viabilidade é conferida em horas/BRL.
4. Discutir a elevada sobrecarga simulada nos cenários mais pressionados, mesmo quando a carga esperada é admissível. Aceites integrais e a existência de sete recursos ampliam a frequência de qualquer excesso.

Trecho proposto para discussão:

> A viabilidade em expectativa não assegurou atendimento em todas as realizações simuladas. A frequência de sobrecarga permaneceu elevada nas carteiras pressionadas, indicando que a restrição média, isoladamente, é insuficiente para definir uma política operacional de atendimento. Os resultados numéricos devem ser interpretados sob essa limitação.

Substrato: `sobrecarga_frequencia` em `resultados.csv`, resultados por recurso em `recursos.csv`, uniformes comuns em `experimentos.py` e ausência de qualquer restrição de risco na formulação.

## Tabelas e figuras para LaTeX

| Artefato | Uso |
| --- | --- |
| `../resultados/os-v1/resultados.tex` | Tabela de contribuição, dispersão, tempo, sobrecarga e contagens viáveis |
| `../resultados/os-v1/figuras/convergencia.pdf` | Melhor contribuição viável ao longo das buscas, primeira semente por cenário |
| `../resultados/os-v1/figuras/contribuicao.pdf` | Comparação comercial, com identificação das estratégias inviáveis |
| `../resultados/os-v1/figuras/tempo.pdf` | Tempo médio e desvio dos algoritmos |
| `../resultados/os-v1/figuras/utilizacao.pdf` | Utilização residual esperada por recurso |

Os mesmos gráficos estão em SVG. Os traços completos da primeira semente estão nos CSVs de convergência; os resultados escalares preservam todas as 540 combinações de carteira/estratégia. A grade bidimensional é uma amostragem finita, não certificado contínuo de ótimo global. O uso em LaTeX pode selecionar painéis ou reduzir tabelas ao espaço do template, preservando suas legendas e a indicação de inviabilidade.

## Limitações e conclusão: fatos a preservar

Dados e capacidades são sintéticos. O modelo v1 tem discriminação/calibração limitadas, não demonstra efeito causal de preço e mantém o mecanismo probabilístico para novas cotações intragrupo. Referências de mercado e quantidades são hipóteses experimentais, sem validação empresarial. Não se otimiza fábrica, prazo, estoque, setup ou seleção de cotações. Preços são contínuos e a exibição arredondada não implementa discretização comercial em centavos.

A capacidade é restrita em expectativa; a elevada frequência de sobrecarga impede concluir garantia de atendimento. Aceites independentes na simulação não representam correlações reais entre clientes. As repetições não isolam todas as fontes de variabilidade, e os tempos são descritivos de um host com serviços compartilhados. Não há certificado global de otimalidade.

A conclusão deve responder ao problema de pesquisa com os resultados consolidados, sem atribuir ganhos financeiros reais à indústria fictícia. Extensões possíveis incluem reservas operacionais, dependência entre aceites, análise de calibração e outros cenários congelados. Essas extensões não são funcionalidades implementadas.

## Estrutura sugerida do artigo

| Seção | Fatos, argumentos e evidências para a redação |
| --- | --- |
| Introdução | Precificação B2B, contribuição versus aceite, recurso escasso, problema de pesquisa e objetivos; trecho proposto e contexto AcmeTech |
| Revisão da literatura | Materiais da disciplina, Kirkpatrick e dois periódicos recentes; diferenças entre seus problemas e o cenário implementado |
| Metodologia | Formulação, custo incremental/CPV, derivada após preprocessing, penalidade normalizada, pseudocódigo, parâmetros e congelamento temporal |
| Estudo experimental | Três cenários, 30 carteiras pareadas, referências, tabela executada, quatro figuras, falhas, viabilidade e sobrecarga |
| Conclusão | Resposta delimitada ao cenário sintético, proximidade numérica, custo computacional, risco produtivo e limitações |

SBC é uma opção de organização entre os templates aceitos. O enunciado não determina quantidade de páginas; esse limite e o formato final precisam ser confirmados antes da submissão. Não há artigo definitivo nem tag final de OS nesta etapa.
