# Sistemas Distribuídos

## Objetivo

Disponibilizar uma regressão logística para estimar a probabilidade de aceite de uma proposta comercial, condicionada ao preço candidato e ao contexto definido no modelo. OS utilizará essa probabilidade para precificar conjuntamente uma carteira sob limites comerciais e capacidade residual em expectativa. A especificação preliminar está em [Modelagem e metodologia experimental](../modelagem-e-metodologia.md).

## Requisitos e entregas

| Marco | Escopo | Situação |
| --- | --- | --- |
| 21/11/2026 — Checkpoint 1 | Marco acadêmico inicial | Entregue conforme cronograma informado; artefatos não identificados no repositório |
| 04/12/2026 — Checkpoint 2 | Compose, gateway, inferência síncrona e lote assíncrono via Kafka | Parcial: gerador e modelo offline validados; integração pendente |
| 14/12/2026 — Entrega final | Kubernetes, HPA, resiliência, segurança e observabilidade | Pendente |

Definir contratos de inferência, identificar requisições e lotes, versionar o modelo e permitir consulta ou recuperação dos resultados assíncronos. O desfecho será o aceite binário da cotação; preço relativo, quantidade, SKU, segmento e histórico anterior são atributos candidatos. A configuração v1 e o pipeline offline estão implementados; contratos de rede, parâmetros industriais definitivos e integração permanecem pendentes.

## Cenário comercial ampliado — planejado

A precificação será centralizada para matriz, Filial 01 e Filial 02. O serviço receberá a fábrica de atendimento já atribuída à cotação, sem escolher a unidade. A geração comercial proposta contém 5.000 clientes, cinco segmentos e 36 meses; ACME Corporation é o Key Account com participação aproximada de 20% no faturamento como hipótese, não como meta imposta ao modelo.

Os perfis de 10 mil, 500 mil e 5 milhões de cotações servirão a desenvolvimento, experimentação e escalabilidade. Medir tempo, vazão e consumo de recursos separadamente da plausibilidade industrial; lotes reproduzidos para carga não representam vendas adicionais. Avaliar calibração e discriminação por segmento e Key Account, preservando cortes temporais e histórico anterior à cotação.

O gerador comercial ampliado foi implementado com Parquet e configuração reproduzível; os perfis de 10 mil e 500 mil foram executados. O de 5 milhões está configurado, sem execução. Os contratos de rede e a expansão industrial continuam pendentes. A expansão não modifica retroativamente o Checkpoint 1 ou os demais marcos acadêmicos.

## Conceitos teóricos

- **Regressão logística:** transforma uma combinação de atributos em probabilidade por meio da função sigmoide, `P(aceite | x) = 1 / (1 + exp(-(β₀ + βᵀx)))`. A representação do preço entre os atributos deve ser definida para permitir a avaliação de candidatos por OS.
- **Comunicação síncrona:** requisição e resposta imediata, sujeitas a latência, timeouts e indisponibilidade do serviço.
- **Mensageria assíncrona:** Kafka desacopla submissão e processamento de lotes; particionamento, confirmação de consumo e reentrega exigem correlação e controle de duplicatas.
- **Gateway:** centraliza a entrada dos serviços, contratos e controles de acesso.
- **Orquestração e elasticidade:** Kubernetes gerencia execução e recuperação; HPA ajusta réplicas conforme métricas e recursos configurados.
- **Resiliência e observabilidade:** timeouts, retentativas controladas e tratamento de falhas devem ser verificáveis por logs, métricas e rastros.

## Arquitetura distribuída e implantação — planejadas

O [ADR-003](../adr/003-portabilidade-e-implantacao-aws.md) define produtores independentes nas três unidades, Kafka para comunicação assíncrona e serviços de inferência/precificação centralizados. Independência lógica não exige três hosts físicos. Separar tópicos e contratos de telemetria e lotes de inferência, com origem fabril, máquina, evento/correlação e política de reentrega identificáveis.

Executar a plataforma integralmente local: Compose para os serviços e Kubernetes com kind para replicação, HPA, escalabilidade e recuperação. Dimensionar nós, brokers e réplicas à CPU, memória e disco disponíveis; registrar a topologia executada e ensaios não realizados. AWS não integra a versão acadêmica e sua retirada não elimina Kubernetes, comunicação distribuída, resiliência, segurança ou observabilidade.

Preservar o Checkpoint 2 de 04/12 e a entrega final de 14/12. A meta interna é concluir a versão final integrada em 06/12/2026, incluindo requisitos tecnológicos e científicos. Planejar ensaios de vazão/latência, parada de produtor, reinício de consumidor e falhas de pod/nó/broker. Reportar lag, perdas, duplicatas, persistência e recuperação; nós kind no mesmo host e broker único não comprovam alta disponibilidade física. Prometheus e Grafana deverão sustentar a observabilidade, junto a logs e rastros.

Containerizar/versionar serviços, externalizar configurações/credenciais e definir volumes e restauração. A validação final inclui armazenamento, pipelines, inferência, otimização e interface de precificação via localhost. Centralizar comandos no Makefile e ampliar `make help` conforme implementações validadas; alvos kind e demonstrações ainda não existem. Preservar etapas intermediárias com tags, documentação, testes e evidências. Após domingo, priorizar submissões, apresentações, estudos e correções, mantendo pendências explícitas.

## Implementação existente

O [Compose da Fundação](../../docker-compose.yml) executa MongoDB, SeaweedFS, ingestão e Mongo Express. Esse ambiente fornece uma base local para ID e foi preservado. O novo modelo está disponível fora do Compose como pipeline Python offline; gateway, Kafka e consumidor de lotes continuam pendentes.

Não foram identificados serviços de inferência, manifestos Kubernetes, configuração de HPA ou mecanismos de observabilidade distribuída. As interfaces Mongo Express e SeaweedFS permitem inspeção local, sem substituir a observabilidade prevista para SD.

### Primeira etapa do Checkpoint 2 — validada offline

- Gerador em [comercial/gerar.py](../../comercial/gerar.py), com 5.000 clientes, cinco segmentos, 36 meses, elegibilidade fabril e hipóteses versionadas; sem alterar o catálogo original.
- Histórico temporal auditável em [historico.py](../../comercial/historico.py), com desfechos estritamente anteriores e instâncias isoladas.
- Pipeline/contrato em [modelo.py](../../comercial/modelo.py) e treinamento em [treinar.py](../../comercial/treinar.py): separação temporal com purga, preprocessing somente no treino, comparação com baseline, Key Account avaliado na validação, calibração e monotonicidade.
- [Artefato experimental](../../modelos/aceite-v1/) versionado e bases grandes ignoradas pelo Git. Predição disponível como função Python; não há endpoint HTTP.
- Perfis de desenvolvimento/experimental executados e 27 testes aprovados, incluindo a Fundação. [Comandos, parâmetros, resultados e limitações](../resultados/aceite-v1.md).

No teste experimental, log loss 0,633460, Brier 0,221715 e ROC-AUC 0,689341, contra 0,691176/0,249013/0,500000 do baseline. O modelo foi selecionado sem o indicador Key Account; histórico anterior continua presente. Não houve violações da monotonicidade verificada. Resultados sintéticos não comprovam desempenho comercial real nem conclusão do gateway/Kafka.

## Próximas etapas

1. Ampliar validação dos cenários comerciais e industriais, preservando os testes de reprodução e ausência de vazamento do pipeline offline já implementado.
2. Acompanhar calibração e sensibilidade ao preço em novas versões, mantendo seleção por validação e teste reservado; avaliar generalização além dos clientes e hipóteses atuais.
3. Especificar contrato com cotação, cliente/segmento/Key Account, fábrica de atendimento fixa, preço candidato, contexto, probabilidade em `[0, 1]`, versão do modelo e identificação da requisição.
4. Implementar gateway e inferência síncrona, incluindo validação de entradas e tratamento de indisponibilidade.
5. Implementar Kafka e processamento assíncrono de lotes com correlação de resultados, controle de reentrega e tratamento de falhas.
6. Disponibilizar Compose dos serviços de SD e demonstrar ambos os fluxos no Checkpoint 2.
7. Implantar em Kubernetes, configurar HPA e validar comportamento sob carga e falhas.
8. Incorporar segurança e observabilidade; definir e medir metas de latência, vazão e disponibilidade.
9. Integrar a inferência com OS para avaliação de preços candidatos; acordar limites de chamadas e estratégia de uso em experimentos.
10. Avaliar os perfis de carga do gerador, identificando réplicas computacionais e medindo vazão, tempo e memória; registrar o tamanho de cada carteira otimizada separadamente do histórico de 36 meses.

A integração depende de contratos compatíveis entre preço, contexto comercial e versão do modelo. O uso eventual de Kafka pelo streaming de ID exige acordo específico de tópicos e esquemas. Critérios de validação no [roadmap](../roadmap.md).
