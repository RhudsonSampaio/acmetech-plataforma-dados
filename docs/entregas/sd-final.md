# Sistemas Distribuídos — entrega final de 14/12/2026

Validação inicial em 13/12/2026, preservada abaixo como registro histórico. A auditoria U01–U07 de **15/12** completou cache Redis, JWT RS256, histórico síncrono, propriedade do banco pelo serviço de pedidos, Ingress Traefik e spans OpenTelemetry/Jaeger. A referência atual é o [material para o relatório](sd-final/material-relatorio.md), com [roteiro preenchido em PDF](sd-final/roteiro-demonstracao.pdf), [análise hipotética AWS](sd-final/aws-hipotetica.md) e [novas evidências](sd-final/validacao-2026-12-15/). Os comandos Make atuais usam os novos roteiros; os resultados de 13/12 não foram substituídos.

O relatório técnico autoral e a tag `entrega-final` permanecem pendentes por instrução do responsável. Não houve submissão automática.

## Registro da validação inicial — 13/12

Validação local em 13/12/2026. A entrega acrescenta Kubernetes/kind, HPA, recuperação, segurança e observabilidade aos serviços comerciais do Checkpoint 2. O Compose continua executando ID, OS e o portal com auditoria matemática. Não houve retreinamento, alteração dos contratos comerciais, exclusão de volumes, mudança de tags anteriores ou modificação do artigo de OS.

## Requisitos e implementação

| Requisito | Implementação e validação |
| --- | --- |
| Kubernetes local | kind 0.30.0, Kubernetes 1.34.0, um control-plane e dois workers; namespace, kubeconfig, MongoDB/Kafka e dados próprios |
| Replicação | Gateway, inferência e consumidor com duas réplicas, distribuição por revisão entre workers, probes, requests/limits e PDB mínimo de uma réplica para interrupções voluntárias |
| HPA | `autoscaling/v2`, Metrics Server 0.8.0, CPU alvo 60% do request de 100m; inferência entre 2 e 4 réplicas; carga HTTP real e redução após encerramento |
| Recuperação | Outbox, posse por token, retentativas, persistência antes do commit, reentrega e deduplicação do Checkpoint 2 reutilizadas; interrupções e recriação de pods efetivamente executadas |
| Segurança | HTTPS local, token nas rotas comerciais do kind, validação de host/corpo/taxa, MongoDB com permissão por banco, SASL/ACLs Kafka, Pod Security restricted, Calico/NetworkPolicies e segredos externos ao Git |
| Observabilidade | Prometheus 3.5.0, Grafana 12.2.0 com oito painéis provisionados, métricas de HTTP/processo/lotes, logs JSON e correlação HTTP–outbox–Kafka–consumidor |
| Compatibilidade | 62 testes SD/comerciais/Fundação, 23 ID/Fundação e 51 OS aprovados; integração Compose e portal/auditorias verificados |

As versões, imagens e recursos efetivos estão em [ambiente.json](sd-final/ambiente.json). Os nós têm tetos Docker de 2 CPUs/1,5 GiB no control-plane e 2 CPUs/3 GiB em cada worker: 6 CPUs/7,5 GiB agregados, compartilhando um host com 12 CPUs lógicas e 31 GiB de RAM. MongoDB, Kafka, Prometheus e Grafana usam PVs `Retain` vinculados ao segundo worker, com dados em `artefatos/kubernetes/dados`.

O [ADR-006](../adr/006-kubernetes-local-seguranca-e-observabilidade.md) registra a decisão e seus limites. A implantação não migra os pipelines industriais, o solver ou o portal para o kind; esses serviços permanecem no Compose. Os brokers comerciais de cada ambiente são independentes.

## Reprodução

Pré-requisitos: Linux amd64, Docker/Compose, Python 3 e OpenSSL. O primeiro preparo baixa ferramentas verificadas por SHA-256 e imagens oficiais; a execução dos serviços é local. O Compose integrado deve estar saudável para as regressões. Não reexecute a ingestão legada apenas para validar SD.

```bash
make help
make preparar-k8s
make subir-k8s
make status-k8s
make testar-sd-final
make regredir-compose-sd-final
make validar-sd-final
make carga-sd-final
make falhas-sd-final
make validar-portal
make inspecionar-portal
make interfaces
make logs-k8s
make parar-k8s
```

Execute cada ensaio depois do anterior, com rollout concluído. `make subir-k8s` também retoma o cluster existente, reaplica a configuração, reinicializa as ACLs de forma idempotente e atualiza as réplicas. `make parar-k8s` para os containers dos nós; não remove cluster, volumes ou dados. O kubeconfig pessoal não é alterado. Não utilizar `make derrubar`, `kind delete cluster` ou limpeza global de volumes para encerrar.

As evidências deste marco ficam em `docs/entregas/sd-final/`. O override de testes redireciona a saída da integração antiga para essa pasta. Os JUnits do Checkpoint 2, da Entrega 2 de ID e de OS permanecem preservados. Spark executa os testes com o usuário padrão da própria imagem.

## Inferência, lotes e recuperação

[Integração no kind](sd-final/integracao.json): 30 requisições síncronas, mediana **10.96 ms**, p95 **20.17 ms** e máximo **22.22 ms**, incluindo HTTPS e gateway. O lote de 100 cotações foi concluído **1.530 s** após a resposta de aceitação; o consumidor mediu **14.42 ms** antes da persistência. As probabilidades dos fluxos coincidiram com tolerância de 1e-15; a cotação de referência retornou 0.6209765855148246.

O modelo permanece `aceite-v1`, SHA-256 `3e833113215405c50cdf7aa19e8b3f3e4115f0b9ca80d953253d7d47cb0240ec`. Repetir a submissão mantém o mesmo lote; conteúdo divergente com o mesmo UUID retorna 409. A reentrega real no Kafka foi confirmada depois da persistência, mantendo um documento e uma conclusão lógica. A [regressão Compose](sd-final/integracao-sd.json) também valida mensagem nula em quarentena e as interfaces administrativas.

| Falha injetada no kind | Resultado observado |
| --- | --- |
| Consumidores em zero réplicas | Lote ficou na fila; conclusão após retomada em 1.90 s |
| Inferência interrompida | Gateway respondeu 504; lote recuperado em 8.28 s, com 3 tentativas e uma conclusão |
| Kafka interrompido | Outbox manteve `pendente_publicacao`; retomada em 15.84 s e uma conclusão |
| Pod MongoDB recriado | Estado e resultado preservados; recuperação observada em 5.56 s |
| Uma réplica de inferência removida | 40 respostas 200 durante a recriação; recuperação observada em 6.59 s |

Os tempos começam na solicitação de restauração/recriação, conforme o roteiro; não são metas contratuais. Nos ensaios de outbox/inferência indisponível, a submissão diagnóstica usa o loopback do pod porque a readiness pode retirar o gateway do acesso público. Não se declara disponibilidade pública durante interrupção de dependências. [Resultados completos](sd-final/recuperacao.json).

## Escalabilidade

[Ensaio consolidado](sd-final/escalabilidade.json): **35,663 chamadas** em **150.05 s**, concorrência 12, vazão de **237.67 requisições/s**, mediana de **50.02 ms** e p95 de **79.78 ms**. Foram observadas **35,662 respostas 200 e 1 resposta 503**, sem mascarar a indisponibilidade.

A série de 55 amostras registra **2 → 4 → 2 réplicas prontas**. O HPA respondeu à carga e reduziu as réplicas após seu encerramento. A oscilação 503 também ocorreu numa repetição anterior; sua causa exata não foi isolada. A carga não demonstra ausência de falhas e essa oscilação permanece como ponto de acompanhamento.

Um ensaio anterior realizado durante rollout registrou erros de conexão e 503; ele não é tratado como carga estável. Uma execução posterior observou 35.854 respostas 200 e uma 503 em 35.855 chamadas. Ambos os resultados foram preservados em [carga-durante-rollout.json](sd-final/carga-durante-rollout.json) e [carga-com-oscilacao.json](sd-final/carga-com-oscilacao.json). O roteiro distingue a validação do aumento/redução do HPA da contagem de erros HTTP; não há requisito ou demonstração de disponibilidade de 100% sob toda carga.

O ensaio mede escalonamento computacional; não altera demanda, capacidade fabril ou probabilidade do modelo. Não foi realizado benchmark estatístico comparando Compose/kind ou réplicas fixas, e não se conclui escalabilidade linear ou redução causal da latência.

## Segurança e observabilidade

[Segurança](sd-final/seguranca.json): token ausente/inválido retorna 401; host inválido, 400; quantidade inválida/fábrica inelegível, 422; corpo excessivo, 413. `/metrics` não é publicado pela entrada; Prometheus exige autenticação. Inferência direta também exige token.

Uma sonda autorizada acessou os serviços, confirmou MongoDB sem administração para a conta da aplicação e recusou acesso anônimo. Kafka recusou senha inválida e acesso ao tópico industrial. Uma sonda sem permissão de rede resolveu DNS, mas teve conexões bloqueadas para gateway, inferência, MongoDB, Kafka e Prometheus. O namespace recusou pod privilegiado; a service account da aplicação não pode listar Secrets. UID não privilegiado, filesystem da imagem somente para leitura e ausência de token Kubernetes foram verificados.

[Observabilidade](sd-final/observabilidade.json): alvos Prometheus saudáveis, contadores reais e dashboard Grafana com oito painéis. [Rastreamento](sd-final/rastreamento.json) contém eventos correlacionados de gateway, inferência e consumidor, incluindo publicação, persistência e confirmação. O identificador de transporte não substitui os UUIDs dos contratos. Labels não incluem cliente/cotação/lote. Os logs JSON cobrem a aplicação Python; componentes de infraestrutura e diagnósticos nativos mantêm seus formatos próprios.

Regras locais de alerta estão configuradas no Prometheus. Não foi validada notificação externa nem acrescentado Alertmanager. Alertas de anomalias industriais não fazem parte deste marco. Não foi instalado um backend de spans: o rastreamento consiste em contexto propagado e logs correlacionados.

## Preservação e incidente operacional

[Regressão](sd-final/regressao.json): 136 execuções de testes aprovadas, com Fundação incluída em mais de uma suíte. Permanecem os avisos de depreciação AnyIO/Starlette já observados. Os 118 arquivos protegidos de comercial/modelo, indústria, pipelines, otimização, resultados científicos e substrato do artigo mantêm seus hashes.

[Lakehouse](sd-final/lakehouse.json): 116 objetos preservados, com as mesmas chaves, ETags e tamanhos. O [portal](sd-final/portal.json) verificou cotação, carteira e auditorias de gradiente/Annealing, com erro de exibição monetária zero. A inspeção Chrome verificou desktop, modo escuro e largura móvel de 390 px, sem erros ou solicitações externas. Capturas e logs completos ficam em `artefatos/entrega-final-sd/`.

O [incidente de disco](sd-final/incidente-disco.json) interrompeu o Kafka Compose e um ensaio de carga: a partição do Docker encheu, apesar de existir espaço na partição do repositório. O cluster foi pausado, preservando seus volumes; foram removidos somente intermediários gerados nesta sessão e caches de imagens sem uso em nós kind. O Kafka original retomou, e a integração Compose foi repetida com sucesso.

O preparo agora verifica a partição do Docker: mínimo de 25 GiB para um cluster novo e 4 GiB para retomar o existente, além de 8 GiB de RAM disponível. Imagens SD são carregadas apenas nos workers, e MongoDB/Kafka apenas no worker de persistência. Logs SD/Kafka no Compose têm rotação de três arquivos de 10 MB. O incidente não é contado como teste bem-sucedido de carga.

## Interfaces e credenciais

| Ambiente | Interface | Endereço |
| --- | --- | --- |
| Compose | Portal de ID/OS e auditoria | http://localhost:8083 |
| Compose | Gateway/Swagger | http://localhost:8080/docs |
| Compose | Kafka UI | http://localhost:8082 |
| Compose | Mongo Express | http://localhost:8081 |
| Compose | SeaweedFS Filer / Master | http://localhost:8888 / http://localhost:9333 |
| Compose | Airflow | http://localhost:8084 |
| kind | Gateway/Swagger HTTPS | https://localhost:18443/docs |
| kind | Prometheus | https://localhost:18443/prometheus/ |
| kind | Grafana | http://localhost:13000/d/acmetech-sd |

As portas publicadas ficam em loopback. O token comercial está em `artefatos/kubernetes/segredos/token-api`; use-o no **Authorize** do Swagger. Prometheus/Grafana usam usuário `acmetech` e a senha de `grafana-admin` no mesmo diretório. Os testes confiam no certificado `tls.crt`; o navegador poderá solicitar confiança nesse certificado local. Segredos não são versionados nem impressos pelos comandos. `make logs-k8s RASTRO=trace_id` consulta a correlação.

## Arquivos e limitações

- `infra/kubernetes/`: kind, namespace, persistência, dados, inicialização Kafka, Deployments/HPA/PDBs, entrada, observabilidade e políticas de rede; fornecedores oficiais com versões e hashes.
- `infra/observabilidade/`: coleta e alertas Prometheus; datasource, dashboard e provisionamento Grafana.
- `sd/observabilidade.py`: autenticação de transporte, contexto, logs, métricas e health do consumidor; adaptações limitadas aos serviços SD para propagação e credenciais.
- `scripts/kubernetes.py`, `validar_sd_final.py`, `sondar_sd.py`, `carga_sd.py`: operação e ensaios reproduzíveis. `tests/test_sd_final.py`: testes dos novos controles.
- Makefile, Compose, README, roadmap, ADRs, metodologia, documentos das disciplinas e dois diagramas D2/SVG atualizados; Fundação preservada.

A implantação usa um único host físico e MongoDB/broker únicos. Persistência local não oferece backup ou tolerância à perda do disco. PV hostPath declara capacidade, mas não impõe quota. O certificado é autoassinado; Metrics Server mantém a exceção `--kubelet-insecure-tls` do kind; Kafka usa SASL_PLAINTEXT na rede isolada, sem mTLS. Compose mantém compatibilidade com OS numa rede local confiável, sem exigir o token dos endpoints internos existentes.

Permanecem fora desta entrega: streaming industrial, API externa/alertas de processo de ID, infraestrutura em nuvem e mudanças científicas de OS. O prazo interno histórico de 06/12 e os prazos oficiais são preservados. As medições locais não representam SLA, benchmark estatístico ou disponibilidade entre máquinas independentes.
