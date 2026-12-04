# Sistemas Distribuídos

## Objetivo

Disponibilizar uma regressão logística para estimar a probabilidade de aceite de uma proposta comercial, condicionada ao preço candidato e ao contexto definido no modelo. OS utilizará essa probabilidade para precificar conjuntamente uma carteira sob limites comerciais e capacidade residual em expectativa. A especificação preliminar está em [Modelagem e metodologia experimental](../modelagem-e-metodologia.md).

## Requisitos e entregas

| Marco | Escopo | Situação |
| --- | --- | --- |
| 21/11/2026 — Checkpoint 1 | Marco acadêmico inicial | Entregue conforme cronograma informado; artefatos não identificados no repositório |
| 04/12/2026 — Checkpoint 2 | Compose, gateway, inferência síncrona e lote assíncrono via Kafka | Pendente neste repositório |
| 14/12/2026 — Entrega final | Kubernetes, HPA, resiliência, segurança e observabilidade | Pendente |

Definir contratos de inferência, identificar requisições e lotes, versionar o modelo e permitir consulta ou recuperação dos resultados assíncronos. O desfecho será o aceite binário da cotação; preço relativo, quantidade, SKU, segmento e histórico anterior são atributos candidatos. Dados comerciais sintéticos, especificação final e parâmetros ainda precisam ser implementados e validados.

## Cenário comercial ampliado — planejado

A precificação será centralizada para matriz, Filial 01 e Filial 02. O serviço receberá a fábrica de atendimento já atribuída à cotação, sem escolher a unidade. A geração comercial proposta contém 5.000 clientes, cinco segmentos e 36 meses; ACME Corporation é o Key Account com participação aproximada de 20% no faturamento como hipótese, não como meta imposta ao modelo.

Os perfis de 10 mil, 500 mil e 5 milhões de cotações servirão a desenvolvimento, experimentação e escalabilidade. Medir tempo, vazão e consumo de recursos separadamente da plausibilidade industrial; lotes reproduzidos para carga não representam vendas adicionais. Avaliar calibração e discriminação por segmento e Key Account, preservando cortes temporais e histórico anterior à cotação.

Os contratos e geradores ampliados ainda não estão implementados. A expansão não modifica retroativamente o Checkpoint 1 ou os demais marcos acadêmicos.

## Conceitos teóricos

- **Regressão logística:** transforma uma combinação de atributos em probabilidade por meio da função sigmoide, `P(aceite | x) = 1 / (1 + exp(-(β₀ + βᵀx)))`. A representação do preço entre os atributos deve ser definida para permitir a avaliação de candidatos por OS.
- **Comunicação síncrona:** requisição e resposta imediata, sujeitas a latência, timeouts e indisponibilidade do serviço.
- **Mensageria assíncrona:** Kafka desacopla submissão e processamento de lotes; particionamento, confirmação de consumo e reentrega exigem correlação e controle de duplicatas.
- **Gateway:** centraliza a entrada dos serviços, contratos e controles de acesso.
- **Orquestração e elasticidade:** Kubernetes gerencia execução e recuperação; HPA ajusta réplicas conforme métricas e recursos configurados.
- **Resiliência e observabilidade:** timeouts, retentativas controladas e tratamento de falhas devem ser verificáveis por logs, métricas e rastros.

## Arquitetura distribuída e implantação — planejadas

O [ADR-003](../adr/003-portabilidade-e-implantacao-aws.md) define produtores independentes nas três unidades, Kafka para comunicação assíncrona e serviços de inferência/precificação centralizados. Independência lógica não exige três hosts físicos. Separar tópicos e contratos de telemetria e lotes de inferência, com origem fabril, máquina, evento/correlação e política de reentrega identificáveis.

Manter Compose para desenvolvimento e prever Kubernetes multinó com kind se CPU, memória e disco permitirem. A proposta final é Kubernetes autogerido em EC2 para os microsserviços e Kafka open source em EC2, sem exigir EKS ou MSK. Quantidade de brokers, nós, réplicas e instâncias dependerá dos recursos locais e dos créditos/permissões AWS Academy; nenhuma implantação está realizada.

Preservar o Checkpoint 2 de 04/12 e a entrega final de 14/12. Para Kubernetes/HPA, resiliência, segurança e observabilidade, planejar ensaios de vazão/latência, parada de produtor, reinício de consumidor, falhas de pod/nó e recuperação de broker conforme a topologia. Reportar lag, perdas, duplicatas, persistência e tempo de retomada; nós kind compartilhando host e broker único não demonstram alta disponibilidade física.

Containerizar/versionar serviços, externalizar configurações e credenciais, definir volumes e procedimentos reproduzíveis de implantação/migração/encerramento. A validação final deve incluir a plataforma completa e interface web na AWS, preservando execução local se a conta estiver indisponível; disponibilidade da nuvem e novos ensaios não ampliam retroativamente os marcos já entregues.

## Implementação existente

O [Compose da Fundação](../../docker-compose.yml) executa MongoDB, SeaweedFS, ingestão e Mongo Express. Esse ambiente fornece uma base local para ID; não contém gateway, modelo de regressão logística, Kafka ou consumidor de lotes.

Não foram identificados serviços de inferência, manifestos Kubernetes, configuração de HPA ou mecanismos de observabilidade distribuída. As interfaces Mongo Express e SeaweedFS permitem inspeção local, sem substituir a observabilidade prevista para SD.

## Próximas etapas

1. Gerar histórico comercial sintético reproduzível e treinar regressão logística multivariada, com tratamento de categorias e separação temporal sem vazamento.
2. Verificar a relação inversa entre preço e probabilidade de aceite, mantendo o contexto constante; avaliar log loss, Brier Score, ROC-AUC e calibração antes de disponibilizar o modelo versionado.
3. Especificar contrato com cotação, cliente/segmento/Key Account, fábrica de atendimento fixa, preço candidato, contexto, probabilidade em `[0, 1]`, versão do modelo e identificação da requisição.
4. Implementar gateway e inferência síncrona, incluindo validação de entradas e tratamento de indisponibilidade.
5. Implementar Kafka e processamento assíncrono de lotes com correlação de resultados, controle de reentrega e tratamento de falhas.
6. Disponibilizar Compose dos serviços de SD e demonstrar ambos os fluxos no Checkpoint 2.
7. Implantar em Kubernetes, configurar HPA e validar comportamento sob carga e falhas.
8. Incorporar segurança e observabilidade; definir e medir metas de latência, vazão e disponibilidade.
9. Integrar a inferência com OS para avaliação de preços candidatos; acordar limites de chamadas e estratégia de uso em experimentos.
10. Avaliar os perfis de carga do gerador, identificando réplicas computacionais e medindo vazão, tempo e memória; registrar o tamanho de cada carteira otimizada separadamente do histórico de 36 meses.

A integração depende de contratos compatíveis entre preço, contexto comercial e versão do modelo. O uso eventual de Kafka pelo streaming de ID exige acordo específico de tópicos e esquemas. Critérios de validação no [roadmap](../roadmap.md).
