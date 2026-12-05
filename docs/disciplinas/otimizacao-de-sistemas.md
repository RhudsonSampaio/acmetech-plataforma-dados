# Otimização de Sistemas

## Objetivo

Maximizar a contribuição econômica esperada de uma carteira de cotações B2B, combinando custo incremental e capacidade residual de ID com a probabilidade de aceite de SD, sob restrições produtivas e de preço. A formulação completa e o protocolo experimental estão em [Modelagem e metodologia experimental](../modelagem-e-metodologia.md).

## Requisitos e entregas

Prazo oficial: **06/12/2026 — trabalho final e artigo científico**. A entrega abrange modelagem matemática, implementação, experimentos reproduzíveis e artigo; permanece pendente. Essa data coincide com a meta interna da versão final integrada das três disciplinas, sem limitar o escopo a um MVP.

A modelagem deve explicitar variáveis de decisão, unidades, função objetivo, hipóteses de demanda, domínio viável e critérios de parada. O método deve ser escolhido com base nas propriedades do problema e nos resultados experimentais. **Programação não linear e gradiente projetado são alternativas em discussão, sem decisão definitiva.**

## Conceitos teóricos

A formulação mantém preços simultâneos como únicas variáveis de decisão, com fábrica de atendimento $f_i$ e roteiro de cada cotação definidos previamente:

$$
\max_{\mathbf p}\sum_{i=1}^{n}q_i(p_i-c_{s_i,f_i})\widehat P_i(p_i,x_i),
$$

$$
\sum_{i\in I_{f,m}}\tau_{i,f,m}q_i\widehat P_i(p_i,x_i)
\leq B_{residual,f,m},\quad\forall f,\quad\forall m\in M_f.
$$

$c_{s_i,f_i}$ é o custo incremental do SKU na fábrica atribuída, distinto do CPV; $I_{f,m}$ agrupa cotações que utilizam um recurso da fábrica, e $\tau$ representa horas por unidade. A restrição em horas permite produtos heterogêneos; no caso homogêneo, equivale à representação anterior em unidades de produto. Capacidade e demanda devem compartilhar horizonte e unidade de medida. A capacidade continua restrita em expectativa, sem garantia de atendimento em todas as realizações.

A precificação comercial será centralizada. Matriz: resinas, polímeros e solventes; Filial 01: resinas e polímeros; Filial 02: polímeros e solventes. A expansão do parque será parametrizável, preservando SKUs e máquinas originais. Diferenças de produtividade, eficiência, tarifas e custos serão parâmetros das instâncias. Não haverá otimização conjunta da escolha da fábrica e do preço; capacidade ociosa em outra unidade não compensará automaticamente um gargalo local.

O cenário comercial propõe 5.000 clientes, cinco segmentos e 36 meses; a ACME Corporation será o principal cliente com hipótese de participação próxima de 20% no faturamento. Essa participação será medida, não imposta como restrição ou resultado. Os perfis de 10 mil, 500 mil e 5 milhões de cotações são escalas do gerador; cada experimento deverá informar o tamanho da carteira otimizada e separar carga computacional de demanda industrial plausível.

- **CPV e custo relevante:** CIF fixo será apropriado pela capacidade normal para análise contábil; capacidade residual não é denominador do CPV, e custo fixo apropriado não é automaticamente variável evitável.
- **Restrições comerciais:** limites de preço e margem mínima sobre receita devem identificar a base de custo do piso. Para base `b` e margem `m`, a condição é `(p - b) / p >= m`, com `p > 0`; markup sobre custo utiliza outro denominador.
- **Programação não linear:** formulação candidata a representar contribuição e probabilidade dependente do preço, acopladas pelas restrições produtivas; concavidade global não está demonstrada.
- **Métodos de gradiente:** exigem avaliar derivadas, inicialização e tratamento das restrições. Gradiente projetado depende da projeção no conjunto viável completo, que pode ser não convexo; limitar cada preço isoladamente não assegura capacidade.
- **Experimentos:** comparar markup fixo, otimização individual e conjunta em cenários de custos entre fábricas, gargalos, concentração comercial, ociosidade, câmbio e incerteza da demanda, registrando viabilidade, contribuição, utilização esperada, tempo e sensibilidade.

Programação não linear é uma classe de formulação; gradiente projetado é um possível método de solução. A escolha permanece em aberto, sem garantia de ótimo global ou resultados experimentais declarados.

## Execução distribuída e implantação — planejadas

O [ADR-003](../adr/003-portabilidade-e-implantacao-aws.md) mantém a precificação centralizada e distribui produtores e serviços, sem alterar a função objetivo, os três SKUs ou a fábrica de atendimento fixada previamente. Custo, capacidade e probabilidade deverão ser consumidos com versão e período conhecidos; atraso de telemetria não poderá ser tratado automaticamente como custo/demanda zero.

Prever solver Python e regressão logística Scikit-learn em containers locais, integrados à aplicação web de precificação via localhost. Compose organiza os serviços e kind atende aos ensaios Kubernetes. Prometheus/Grafana deverão apoiar observabilidade junto aos logs. AWS fica fora da versão acadêmica; contratos, dependências fixadas e configuração externa preservam portabilidade futura.

Até 06/12/2026, validar modelo, método, experimentos e artigo com carteira, fábrica, custos, sementes e tolerâncias registrados. Separar tempo do solver de inferência, rede e filas. Comparar configurações locais mantendo entradas e resultados econômicos reconciliáveis; avaliar fontes desatualizadas/indisponíveis e recuperação sem transformar réplicas em demanda ou capacidade. Empacotamento, solver, interface e experimentos continuam pendentes.

Adicionar comandos de otimização, experimentos e demonstração de OS ao Makefile somente após implementação e validação, documentando-os em `make help`. Preservar cada etapa por tag de commit validado, documentação específica, testes e evidências. Após domingo, planejar submissões, apresentações, estudos e eventuais correções; nenhuma exigência científica é removida pela meta interna.

## Implementação existente

Não há motor de otimização nem experimentos de OS no repositório. O [catálogo de ID](../../pipelines/popular_catalogo.py) disponibiliza custos sintéticos de material e mão de obra por SKU, associação com máquinas e `margem_minima_pct`.

A Entrega 2 de ID acrescenta [contratos Gold versionados](../../contratos/gold-industrial-v1.schema.json) com CPV, custo incremental, energia e capacidade por fábrica/recurso, reconciliados em cenário sintético; o serviço de probabilidade de SD e os lotes Kafka estão validados no [Checkpoint 2](../entregas/checkpoint-2.md); SD já disponibiliza um [pipeline de aceite offline validado](../resultados/aceite-v1.md), com função Python, API e artefato versionado, sem implementar otimização. A modelagem preliminar interpreta `margem_minima_pct` como margem sobre receita, com base de custo do piso explicitada separadamente; essa hipótese deverá ser validada antes da implementação. Horas, eficiência, demanda regular, residual e recursos das filiais estão parametrizados e validados no pipeline sintético da Entrega 2, sem demonstrar capacidade industrial real. Essa evolução não altera retroativamente a Fundação ou os marcos acadêmicos.

## Próximas etapas

1. Organizar a entrega de 06/12, detalhando experimentos e estrutura do artigo científico conforme os critérios do roadmap.
2. Validar a formulação preliminar da carteira, unidades, horizonte, custo incremental, base da margem e capacidade em expectativa; definir tratamento operacional da inviabilidade.
3. Acordar contratos com ID e SD, incluindo fábrica atribuída, roteiro, carga técnica, CPV, custo incremental e capacidade residual por unidade/recurso, demanda regular, câmbio e versões.
4. Avaliar a formulação não linear e a aplicabilidade de gradiente projetado; justificar a escolha antes da implementação.
5. Implementar o método selecionado e registrar parâmetros, sementes quando aplicáveis e versões de dados e modelo.
6. Comparar markup fixo, otimização individual e conjunta sob as mesmas carteiras; usar busca em grade em casos pequenos e medir contribuição, viabilidade, utilização esperada, tempo e sensibilidade, incluindo sobrecarga em simulações.
7. Demonstrar uma recomendação centralizada e rastreável por fábrica/recurso, com diagnóstico de déficit e sem seleção automática de unidade; relatar hipóteses, resultados e limitações no artigo.
8. Comparar diferenças de custos entre fábricas, gargalos produtivos e concentração na ACME Corporation, mantendo a atribuição de atendimento fixa em cada instância e reportando o faturamento realizado.

Dependências e critérios de validação no [roadmap](../roadmap.md).


## Entradas Gold disponíveis e hipóteses a validar

Consumir os contratos de custos e capacidade de [ID](../entregas/entrega-2.md) congelando dataset, manifesto, corte informacional e horizonte. Validar qualidade e publicação anterior à decisão; não usar o ponteiro corrente do portal para substituir silenciosamente as entradas de um experimento. Preço continua como única decisão e a fábrica permanece atribuída previamente.

Compromissos regulares da ACME Corporation, cliente cativo intragrupo com fornecimento exclusivo, são reservados separadamente da carteira. Exclusividade não implica aceite de toda nova cotação; o modelo comercial v1 permanece preservado. A calibração econômica da carteira à capacidade ampliada e a avaliação de eventual nova versão do mecanismo de aceite precisam ocorrer antes dos experimentos de OS. Solver, comparação de métodos e artigo continuam pendentes; programação não linear e gradiente projetado permanecem alternativas em discussão.
