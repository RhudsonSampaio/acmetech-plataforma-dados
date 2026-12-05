# ADR-005: Precificação por gradiente com penalidades e Simulated Annealing

* **Status:** Implementado; validações e limitações em [Otimização de Sistemas](../entregas/otimizacao-de-sistemas.md).
* **Data:** 2026-12-05
* **Contexto:** ID publica custo incremental, CPV e capacidade residual por recurso. SD estima aceite pelo pipeline `aceite-v1`. OS precisa recomendar preços para carteiras de um horizonte, preservando o modelo, a atribuição fabril e as entregas anteriores.

## Decisão

Adotar Predict-Then-Optimize com preços como únicas variáveis. A contribuição esperada utiliza custo incremental; o piso de margem utiliza CPV dividido por `1 - margem_minima`. Interpretar os percentuais originais de 18%, 20% e 15% como margens sobre receita. A política tradicional acrescenta 35% ao CPV, respeitando a mesma caixa comercial. Esses parâmetros são hipóteses comerciais sintéticas.

Utilizar gradiente analítico com penalidade quadrática progressiva como método principal. Extrair o coeficiente efetivo do preço do estimador e da escala ajustada no treinamento. Comparar probabilidades com o pipeline e derivadas com diferenças finitas. Escalonar preços em `[0,1]`, contribuição por uma referência monetária e violações pelas horas de cada recurso. Busca linear de Armijo controla o passo; estacionariedade na caixa usa tolerância de `1e-4`. Validar capacidade e preços nas unidades originais antes de liberar uma recomendação.

Comparar com Simulated Annealing implementado em NumPy, usando a mesma função penalizada, caixa, carteira e solução inicial. Manter a melhor solução viável separada do melhor estado penalizado. Utilizar SLSQP com diferenças finitas como referência independente e grade bidimensional apenas na instância pequena. Não declarar ótimo global.

Um reparo explícito percorre o segmento entre preços candidatos e tetos comerciais. O efeito negativo do preço e a carga não negativa permitem procurar por bisseção uma solução viável nesse segmento. O reparo não seleciona fábrica, não altera quantidade e não constitui projeção no conjunto produtivo completo. A referência `markup_viavel` identifica separadamente sua aplicação ao markup; o valor original permanece disponível com suas violações.

Congelar manifesto, contratos, hashes, contexto comercial disponível no corte, modelo e parâmetros. Os experimentos são retrospectivos no corte de 05/12/2026 às 00:00 UTC e no horizonte da Gold publicada. Novas entradas exigem outro congelamento e validação temporal; a publicação física deve anteceder a decisão. Não ajustar a demanda regular para acomodar a carteira.

O serviço `otimizacao` executa em perfil Compose próprio, com Python 3.13.5, dependências compatíveis com o modelo e um núcleo. Iterações usam a expressão logística local equivalente ao artefato; antes da liberação, os preços recomendados são conferidos no serviço HTTP de inferência, com verificação de hash e correlação. Indisponibilidade ou divergência impede a recomendação. O portal existente encaminha as solicitações e apresenta as estratégias, custos, margens, capacidade e inviabilidade. Não executa vendas.

## Alternativas Consideradas

* **Chamar a inferência HTTP em cada iteração:** acrescentaria tráfego e diferenças de custo de rede à comparação dos métodos; a equivalência analítica e a conferência final preservam o modelo servido.
* **SLSQP como método principal:** reservado à verificação numérica independente; a implementação principal permanece próxima do gradiente com penalidades do TP2.
* **Somente limitar preços:** insuficiente para assegurar capacidade; cada saída é validada nas restrições originais.
* **Escolher fábrica ou rejeitar propostas no solver:** fora da formulação; fábrica, recurso e quantidade são parâmetros prévios.
* **Retreinar para tornar obrigatório o aceite intragrupo:** descartado nesta versão; compromissos regulares da ACME já são separados, e novas cotações mantêm o mecanismo v1.

## Consequências

* **Positivas:** implementação reproduzível, gradientes verificáveis, preservação dos contratos e comparação explícita entre estratégias comerciais e algoritmos.
* **Limitações:** dados sintéticos, custos constantes no horizonte, probabilidades sem interpretação causal, solução numérica sem garantia global, capacidade em expectativa e aceites independentes apenas na simulação complementar. Uma solução viável em expectativa pode apresentar frequência elevada de sobrecarga realizada.
* **Pendências:** revisão autoral do artigo e das condições de submissão; política operacional para risco produtivo. A tag definitiva de OS depende dessa revisão. Kubernetes, streaming industrial e observabilidade final permanecem nos respectivos marcos.
