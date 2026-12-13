# ADR-003: Arquitetura Distribuída, Execução Local e Portabilidade

* **Status:** Aceito; execução integralmente local é a decisão definitiva desta versão acadêmica. A plataforma local integra ID/OS e os serviços comerciais; streaming industrial permanece pendente.
* **Data:** 2026-12-04
* **Contexto:** A AcmeTech representa matriz e duas filiais com produtores independentes, processamento analítico e precificação centralizados. A Fundação já executa MongoDB, SeaweedFS e ingestão Bronze em Docker Compose; SD dispõe de geração comercial, regressão logística e serviços do Checkpoint 2 validados localmente. A estratégia anterior de implantação final na AWS é substituída pela execução integralmente local, sem dependência de créditos, contas ou serviços externos de infraestrutura. O caminho deste arquivo é mantido para preservar links e histórico do ADR.

## Decisão

### Plataforma local e arquitetura distribuída

| Componente | Tecnologia e execução previstas | Estado atual |
| --- | --- | --- |
| Lakehouse | SeaweedFS, API S3, Parquet e camadas Bronze/Silver/Gold | Bronze/Silver/Gold industriais implementados e validados em cenário sintético |
| Catálogo operacional | MongoDB em Docker Compose | Fundação preservada; expansão industrial sintética em snapshots próprios |
| Mensageria e streaming | Kafka local | Mensageria comercial validada; telemetria industrial pendente |
| Processamento distribuído | Spark em containers locais | Spark 3.5.5 em local[2] validado; cluster multinó não executado |
| Orquestração | Airflow em containers locais | Airflow 2.10.5, DAG e reexecução validadas |
| Inferência | Scikit-learn em serviço FastAPI containerizado | Pipeline, gateway e inferência validados sem retreinamento |
| Otimização | Python em serviço local containerizado | Gradiente com penalidades, SA e experimentos implementados |
| Execução de serviços | Docker Compose | Fundação, SD e perfil id com Spark/Airflow/portal implementados; integração final pendente |
| Replicação e recuperação | Kubernetes local com kind e HPA | SD validado em três nós isolados; HPA de inferência e recuperação |
| Observabilidade | Prometheus e Grafana, logs e rastreabilidade | SD validado com métricas, dashboard e logs correlacionados |
| Precificação | Interface web acessível via localhost | Indicadores e recomendação experimental de preços implementados |
| Operação e versionamento | Makefile e GitHub | Makefile e repositório existentes; comandos evoluem com as implementações |

Representar as três fábricas por produtores IoT com identidade, configuração e ciclo de execução independentes. Não se exige host físico por fábrica. Centralizar logicamente processamento analítico, custo/capacidade, inferência, otimização e precificação; réplicas não alteram a fábrica de atendimento fixada previamente nem criam capacidade industrial.

Kafka deverá separar telemetria e lotes comerciais por contratos/tópicos. O envelope proposto identifica `evento_id`, `unidade_fabril_id`, `maquina_id`, `origem`, `timestamp_evento` e versão do esquema; registrar recepção, correlação de lotes, particionamento, offsets, confirmações e reentregas. Não presumir ordem global ou processamento exatamente uma vez. O protocolo Bronze industrial da Entrega 2 possui idempotência e taxa de anomalias parametrizável validadas; streaming Kafka industrial continua pendente.

Docker Compose sustenta a operação local. Kubernetes com kind atende aos requisitos acadêmicos de replicação, escalabilidade, HPA e recuperação; não é eliminado pela retirada da nuvem. Dimensionar workers, brokers e réplicas à CPU, memória e disco disponíveis. Registrar a topologia realmente executada e qualquer ensaio não realizado. Não reduzir os critérios de conclusão apenas porque o host tem recursos limitados.

Definir a responsabilidade e o endpoint de cada serviço em Compose e kind, sem duplicar gravações ou consumidores com efeitos não controlados. Nós kind no mesmo host permitem experimentos de falha lógica, sem demonstrar disponibilidade entre hosts físicos independentes. A configuração multinó e a persistência de SD foram validadas na entrega final, com dados independentes do Compose.

### Operação centralizada pelo Makefile

O Makefile é o ponto de entrada da operação e das demonstrações. `make help` descreve apenas alvos executáveis com o código existente. Estão disponíveis subida/parada da Fundação e SD, logs, interfaces, inspeção/reexecução Bronze, geração comercial, treinamento com avaliação, testes unitários/integrados, demonstração/falhas de SD, publicação comercial e regeneração D2/SVG. A evidência está no [Checkpoint 2](../entregas/checkpoint-2.md).

Adicionar gradualmente alvos de Spark/Airflow, otimização, implantação kind, observabilidade e novas demonstrações por disciplina, após implementação e validação. Não criar placeholders que sugiram funcionalidade disponível. O roadmap registra dependências e critérios de inclusão desses comandos.

`make parar` encerra o Compose preservando volumes. `make derrubar` mantém o reset da Fundação, removendo volumes; exportar dados/evidências antes de utilizá-lo. `make testar` seleciona o teste da Fundação no container, que não contém as dependências comerciais; `make testar-comercial` executa a suíte local com o ambiente de SD.

### Portabilidade, persistência e segurança

Containerizar componentes, fixar dependências e imagens e externalizar configuração/credenciais. Preservar contratos, identificadores, formatos Parquet e compatibilidade S3, separando endpoints e armazenamento das regras de negócio. Não criar perfis ou recursos de nuvem nesta versão. Uma implantação futura em outro ambiente é possibilidade fora do escopo acadêmico, sujeita a novo planejamento e validação.

A nomenclatura `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` usada pelo cliente S3 atual configura credenciais locais do SeaweedFS; não representa dependência de uma conta AWS. A Fundação ainda possui padrões de demonstração e imagem `latest`; externalização completa, fixação de todas as imagens e controles de acesso permanecem requisitos pendentes.

Persistir catálogo, Parquets, offsets, modelos e metadados do Airflow fora do filesystem efêmero dos containers. Definir backup, restauração, retenção, montagem de volumes no kind e encerramento reproduzível. Volumes não substituem backup nem tolerância a falha do host. Validar reconciliação de contagens, hashes e versões após restauração e reprocessamento.

Interfaces acadêmicas serão acessadas via localhost; revisar publicação de portas, autenticação, segredos e permissões. Monitorar consumo local de CPU, memória e disco, retenção e dados temporários. Downloads de ferramentas/imagens/dependências e o versionamento no GitHub são atividades de desenvolvimento; os fluxos funcionais da plataforma não dependerão de infraestrutura remota. A integração com API externa exigida por ID permanece no escopo, com contrato, tratamento de indisponibilidade e alternativa local reproduzível para demonstração.

### Validação e entregas

Executar ensaios de escalabilidade, latência, lag, interrupção de produtores e recuperação de consumidor, pod/nó e broker conforme a topologia. Registrar perdas, duplicatas, indisponibilidade e tempo de retomada. Broker único não comprova replicação; Prometheus/Grafana devem fornecer evidências correlacionadas com logs e identificadores.

Validar a plataforma completa localmente: armazenamento, pipelines, inferência, otimização e interface de precificação. Demonstrar uma cotação com versões de custo, capacidade, modelo e restrições rastreáveis. Comparar Compose/kind sob entradas e recursos controlados, separando tempo de cálculo, rede e filas.

O prazo interno pretendido é **06/12/2026, domingo**, para a versão final integrada com todos os requisitos funcionais, científicos e tecnológicos das três disciplinas, incluindo experimentos e artigo de OS. Não é um recorte de MVP nem comprovação de conclusão. Preservar os marcos oficiais: SD 04/12 e 14/12; OS 06/12; ID 08/12 e 17/12. Após domingo, concentrar o planejamento em submissões, apresentações, estudos e eventuais correções.

Preservar etapas intermediárias com documentação específica, testes, evidências de execução e tags acadêmicas vinculadas a commits validados. Não mover tags anteriores, sobrescrever trabalho em andamento ou declarar itens concluídos sem evidência. A revisão inicial de execução local não criou tags de entrega; o Checkpoint 2 passa a ter marco próprio somente após sua validação integral. Critérios detalhados no [roadmap](../roadmap.md) e na [metodologia](../modelagem-e-metodologia.md); o [diagrama de implantação](../diagramas/implantacao.svg) distingue componentes existentes e pendentes.

## Alternativas Consideradas

* **Implantação acadêmica final na AWS:** substituída; créditos, contas e serviços de infraestrutura externos não são necessários à versão atual.
* **Somente Docker Compose:** insuficiente para os requisitos de Kubernetes, HPA, replicação e recuperação; kind permanece obrigatório no escopo.
* **Infraestrutura física independente por fábrica:** desnecessária à separação lógica dos produtores.
* **Implantar apenas inferência ou interface:** insuficiente para concluir a plataforma integrada.
* **Alvos Make para funcionalidades ainda inexistentes:** descartados; incorporar apenas após implementação e validação.

## Consequências

* **Positivas:** operação local reproduzível, sem custos ou permissões de nuvem, comandos centralizados e evidências acadêmicas versionadas no GitHub; contratos preservam portabilidade futura.
* **Negativas:** recursos do host são compartilhados, exigindo dimensionamento e controle de contenção; falha física do host afeta toda a plataforma, mesmo com múltiplos nós kind.
* **Pendências:** streaming industrial, API externa e validações adicionais da Entrega 3 de ID. Kubernetes/HPA, observabilidade, controles de segurança e recuperação de SD estão na entrega final; portabilidade futura e backup fora do host não foram demonstrados.


## Evidência posterior: Entrega 2 de ID

O perfil `id` acrescenta Spark, Airflow, PostgreSQL e portal industrial, com limites de recursos e volumes próprios. `make subir-id`, `make pipeline-id`, `make testar-id`, `make integrar-id` e `make demo-id` operam componentes implementados. A [Entrega 2](../entregas/entrega-2.md) registra 23 testes industriais/Fundação, duas DAGs reais, contratos Gold, reconciliação e preservação dos dados anteriores. As responsabilidades de Kubernetes, streaming definitivo, solver, observabilidade e interface de precificação permanecem futuras, sem AWS.


## Evidência posterior: Otimização de Sistemas

O perfil `os` acrescenta serviço de recomendação e integra a precificação ao portal existente. O [ADR-005](005-otimizacao-comercial-com-penalidades.md) registra métodos, congelamento e validação de viabilidade. Makefile cobre subida, testes, experimentos e demonstração. Não altera o modelo v1, os volumes ou as tags anteriores. Artigo, revisão final e requisitos pendentes de Kubernetes/streaming/observabilidade seguem seus respectivos marcos.


## Evolução validada — entrega final de SD

Em 13/12/2026, a [entrega final](../entregas/sd-final.md) valida Kubernetes local, HPA, segurança, observabilidade e recuperação, conforme o [ADR-006](006-kubernetes-local-seguranca-e-observabilidade.md). O Compose permanece como ambiente de ID/OS e o kind executa cópias isoladas dos serviços de SD. Credenciais, MongoDB, Kafka e volumes são próprios, sem duplicar o consumo da instância operacional.

Os três nós kind têm limites agregados de 6 CPUs/7,5 GiB. A preparação verifica RAM e a partição efetivamente usada pelo Docker; um incidente real de disco levou à restrição de caches por nó e à rotação de logs. Não houve exclusão de volumes ou mudança nas tags antigas. Streaming industrial e API externa continuam sob os critérios da Entrega 3 de ID; esta evolução não altera as formulações, os experimentos ou o artigo de OS.
