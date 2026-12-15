# Sistemas Distribuídos

## Objetivo

Disponibilizar uma regressão logística para estimar a probabilidade de aceite de uma proposta comercial, condicionada ao preço candidato e ao contexto definido no modelo. OS utilizará essa probabilidade para precificar conjuntamente uma carteira sob limites comerciais e capacidade residual em expectativa. A especificação preliminar está em [Modelagem e metodologia experimental](../modelagem-e-metodologia.md).

## Requisitos e entregas

| Marco | Escopo | Situação |
| --- | --- | --- |
| 21/11/2026 — Checkpoint 1 | Marco acadêmico inicial | Entregue conforme cronograma informado; artefatos não identificados no repositório |
| 04/12/2026 — Checkpoint 2 | Compose, gateway, inferência síncrona e lote assíncrono via Kafka | [Validado localmente](../entregas/checkpoint-2.md) |
| 14/12/2026 — Entrega final | Kubernetes, HPA, resiliência, segurança e observabilidade | Validação tecnológica em 13/12, complementada em 15/12; relatório autoral pendente |

Definir contratos de inferência, identificar requisições e lotes, versionar o modelo e permitir consulta ou recuperação dos resultados assíncronos. O desfecho será o aceite binário da cotação; preço relativo, quantidade, SKU, segmento e histórico anterior são atributos candidatos. A configuração v1 e o pipeline offline estão implementados; contratos de rede e lotes comerciais estão validados no Checkpoint 2; parâmetros industriais definitivos e integração com OS permanecem pendentes.

## Cenário comercial ampliado — planejado

A precificação será centralizada para matriz, Filial 01 e Filial 02. O serviço receberá a fábrica de atendimento já atribuída à cotação, sem escolher a unidade. A geração comercial proposta contém 5.000 clientes, cinco segmentos e 36 meses; ACME Corporation é o Key Account com participação aproximada de 20% no faturamento como hipótese, não como meta imposta ao modelo.

Os perfis de 10 mil, 500 mil e 5 milhões de cotações servirão a desenvolvimento, experimentação e escalabilidade. Medir tempo, vazão e consumo de recursos separadamente da plausibilidade industrial; lotes reproduzidos para carga não representam vendas adicionais. Avaliar calibração e discriminação por segmento e Key Account, preservando cortes temporais e histórico anterior à cotação.

O gerador comercial ampliado foi implementado com Parquet e configuração reproduzível; os perfis de 10 mil e 500 mil foram executados. O de 5 milhões está configurado, sem execução. O contrato HTTP, o tópico comercial e o consumidor estão implementados; expansão industrial em lote foi implementada na Entrega 2 de ID; telemetria Kafka continua pendente. A expansão não modifica retroativamente o Checkpoint 1 ou os demais marcos acadêmicos.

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

Containerizar/versionar serviços, externalizar configurações/credenciais e definir volumes e restauração. A validação final inclui armazenamento, pipelines, inferência, otimização e interface de precificação via localhost. Centralizar comandos no Makefile e ampliar `make help` conforme implementações validadas; alvos kind estão disponíveis na entrega final; `make demo-sd` e `make integrar-sd` demonstram este checkpoint. Preservar etapas intermediárias com tags, documentação, testes e evidências. Após domingo, priorizar submissões, apresentações, estudos e correções, mantendo pendências explícitas.

## Implementação existente

O [Compose da Fundação](../../docker-compose.yml) executa MongoDB, SeaweedFS, ingestão e Mongo Express. Esse ambiente fornece uma base local para ID e foi preservado. O mesmo Compose padrão também executa gateway, inferência, consumidor, Kafka/KRaft e Kafka UI; cada serviço Python de SD possui Dockerfile próprio. O pipeline offline também continua disponível, sem retreinamento.

Gateway e inferência são serviços independentes com health checks; a entrega final acrescenta manifestos Kubernetes, HPA, segurança e observabilidade em ambiente isolado. As interfaces Mongo Express e SeaweedFS permitem inspeção local, sem substituir a observabilidade prevista para SD.

### Primeira etapa do Checkpoint 2 — validada offline

- Gerador em [comercial/gerar.py](../../comercial/gerar.py), com 5.000 clientes, cinco segmentos, 36 meses, elegibilidade fabril e hipóteses versionadas; sem alterar o catálogo original.
- Histórico temporal auditável em [historico.py](../../comercial/historico.py), com desfechos estritamente anteriores e instâncias isoladas.
- Pipeline/contrato em [modelo.py](../../comercial/modelo.py) e treinamento em [treinar.py](../../comercial/treinar.py): separação temporal com purga, preprocessing somente no treino, comparação com baseline, Key Account avaliado na validação, calibração e monotonicidade.
- [Artefato experimental](../../modelos/aceite-v1/) versionado e bases grandes ignoradas pelo Git. Predição disponível como função Python e, no checkpoint integrado, serviço HTTP independente.
- Perfis de desenvolvimento/experimental executados e 27 testes aprovados, incluindo a Fundação. [Comandos, parâmetros, resultados e limitações](../resultados/aceite-v1.md).

No teste experimental, log loss 0,633460, Brier 0,221715 e ROC-AUC 0,689341, contra 0,691176/0,249013/0,500000 do baseline. O modelo foi selecionado sem o indicador Key Account; histórico anterior continua presente. Não houve violações da monotonicidade verificada. Essas métricas sintéticas não comprovam desempenho comercial real; a validação de gateway/Kafka está registrada separadamente no Checkpoint 2.

### Checkpoint 2 — integração validada

[Entrega](../entregas/checkpoint-2.md): inferência e gateway FastAPI independentes, Swagger local, Kafka 3.9.0 em KRaft, consumidor e Kafka UI. Lotes usam outbox MongoDB, identificação por UUID/hash, posse com token, persistência antes do commit, deduplicação e quarentena. O contrato recebe preços candidato/referência e fábrica previamente atribuída; não escolhe a unidade nem otimiza preço.

`make testar-sd` executa todos os testes; `make integrar-sd` compara fluxos, verifica offsets e interfaces; `make demo-sd` mede latência/lote. O roteiro separado de falhas interrompe e restaura serviços sem apagar volumes. Bases comerciais estão publicadas no SeaweedFS por versão, perfil e instância. No escopo desse checkpoint, broker único não demonstra alta disponibilidade; Kubernetes/HPA e Prometheus/Grafana foram acrescentados na entrega final, e os tópicos industriais permanecem futuros.

## Próximas etapas

1. Ampliar validação dos cenários comerciais e industriais, preservando os testes de reprodução e ausência de vazamento do pipeline offline já implementado.
2. Acompanhar calibração e sensibilidade ao preço em novas versões, mantendo seleção por validação e teste reservado; avaliar generalização além dos clientes e hipóteses atuais.
3. Evoluir o contrato HTTP validado para integração com OS, preservando fábrica fixa, preço/contexto e versão do modelo.
4. Ampliar proteção e limites operacionais do gateway/inferência já implementados, conforme requisitos da entrega final.
5. Ampliar experimentos Kafka, retenção/recuperação e dimensionamento; definir tópicos industriais próprios sem misturar contratos.
6. Preservar o Checkpoint 2 validado, seus comandos Make, testes, evidências e tag, sem alterar os marcos anteriores.
7. Preservar a implantação Kubernetes/HPA validada na entrega final e reproduzir seus ensaios a cada alteração operacional.
8. Acompanhar segurança e observabilidade implantadas; estabelecer metas além das medições exploratórias, sem tratar os resultados locais como SLA.
9. Preservar a integração da inferência com OS para avaliação de preços candidatos; acordar limites de chamadas e estratégia de uso em experimentos.
10. Avaliar os perfis de carga do gerador, identificando réplicas computacionais e medindo vazão, tempo e memória; registrar o tamanho de cada carteira otimizada separadamente do histórico de 36 meses.

A integração depende de contratos compatíveis entre preço, contexto comercial e versão do modelo. O uso eventual de Kafka pelo streaming de ID exige acordo específico de tópicos e esquemas. Critérios de validação no [roadmap](../roadmap.md).


## Compatibilidade com a Entrega 2 de ID

A [Entrega 2 de ID](../entregas/entrega-2.md) acrescenta recursos sintéticos nas filiais, Spark/Silver/Gold, Airflow e portal industrial, preservando o contrato HTTP, Kafka comercial e o artefato de aceite v1. O novo catálogo registra a ACME como cliente cativo intragrupo, com fornecedor exclusivo e necessidades regulares separadas; isso não muda automaticamente a probabilidade de aceite das cotações. Avaliar eventual versão posterior do mecanismo comercial antes dos experimentos de OS, com nova validação e sem sobrescrever o modelo existente. Os 53 testes anteriores passaram após a integração.


## Integração validada com OS

A [etapa de OS](../entregas/otimizacao-de-sistemas.md) congela a Gold da Entrega 2 e reutiliza o modelo de aceite v1, sem retreinamento ou mudança dos contratos anteriores. O portal já recomenda preços com fábrica e recurso fixos, compara estratégias e informa inviabilidade e sobrecarga simulada. Compromissos regulares da ACME permanecem fora da carteira. A hipótese probabilística do aceite intragrupo é preservada explicitamente nesta versão, sem tornar toda nova cotação obrigatória. Artigo e revisão final de OS permanecem pendentes. Os prazos oficiais e a meta interna de 06/12 são mantidos.


## Entrega final — 14/12/2026

A [validação de 13/12](../entregas/sd-final.md) disponibiliza kind 0.30.0/Kubernetes 1.34.0 com três nós, namespace e dados independentes do Compose. Gateway, inferência e consumidor têm duas réplicas distribuídas entre workers, requests/limits, probes e PDBs. O HPA usa Metrics Server para variar a inferência entre duas e quatro réplicas sob carga HTTP real. O pipeline e o contrato de predição permanecem os mesmos.

A segurança inclui entrada HTTPS local, token obrigatório no gateway e na inferência do kind, host permitido, limites de corpo/taxa, MongoDB com usuário de aplicação, Kafka SASL/ACLs, Pod Security restricted e Calico/NetworkPolicies com negação por padrão. Segredos gerados ficam fora do Git e são montados conforme a necessidade de cada serviço. O Compose preserva as chamadas de OS e publica suas interfaces somente no loopback.

Prometheus coleta métricas HTTP, duração, processo e eventos de lotes; o Grafana recebe dashboard provisionado. Logs JSON e cabeçalhos de correlação acompanham HTTP, outbox, Kafka e consumidor. Foram verificadas rejeições de segurança, bloqueio de tráfego indevido, retentativas, confirmação após persistência e reentrega sem duplicação lógica. As limitações de um host, broker/MongoDB únicos e TLS local constam no relatório.

Operação: `make subir-k8s`, `make status-k8s`, `make interfaces-k8s`, `make logs-k8s`, `make validar-sd-final`, `make carga-sd-final`, `make falhas-sd-final` e `make parar-k8s`. `make testar-sd-final` executa as regressões e `make regredir-compose-sd-final` preserva as evidências antigas. Decisões no [ADR-006](../adr/006-kubernetes-local-seguranca-e-observabilidade.md). As etapas antigas e suas tags permanecem preservadas; futuras extensões devem partir desses contratos e evidências.


### Auditoria e complementação U01–U07 — 15/12

A auditoria posterior ao prazo identificou e completou requisitos obrigatórios: serviço de pedidos como proprietário exclusivo do banco comercial, histórico síncrono, Redis com TTL e degradação, JWT RS256, controlador Ingress e OpenTelemetry/Jaeger. O protocolo comercial e o pipeline validado permanecem preservados. A posse distribuída foi verificada entre duas réplicas; persistência antecede confirmação e reentregas não duplicam resultados.

[ADR-007](../adr/007-fronteiras-cache-jwt-e-traces.md) registra alternativas e consequências. [Material para o relatório](../entregas/sd-final/material-relatorio.md) reúne a matriz U01–U07, medições, capturas, análise hipotética AWS e roteiro preenchido. O relatório autoral e a tag final aguardam o responsável; nenhuma submissão acadêmica é declarada concluída.
