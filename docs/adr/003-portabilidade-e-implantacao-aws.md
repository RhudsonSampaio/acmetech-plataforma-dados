# ADR-003: Arquitetura Distribuída, Execução Local e Portabilidade

* **Status:** Aceito; execução integralmente local é a decisão definitiva desta versão acadêmica. A plataforma integrada ainda não está implementada.
* **Data:** 2026-12-04
* **Contexto:** A AcmeTech representa matriz e duas filiais com produtores independentes, processamento analítico e precificação centralizados. A Fundação já executa MongoDB, SeaweedFS e ingestão Bronze em Docker Compose; SD dispõe de geração comercial, regressão logística e serviços do Checkpoint 2 validados localmente. A estratégia anterior de implantação final na AWS é substituída pela execução integralmente local, sem dependência de créditos, contas ou serviços externos de infraestrutura. O caminho deste arquivo é mantido para preservar links e histórico do ADR.

## Decisão

### Plataforma local e arquitetura distribuída

| Componente | Tecnologia e execução previstas | Estado atual |
| --- | --- | --- |
| Lakehouse | SeaweedFS, API S3, Parquet e camadas Bronze/Silver/Gold | Armazenamento e Bronze implementados; Silver/Gold pendentes |
| Catálogo operacional | MongoDB em Docker Compose | Fundação implementada; expansão fabril pendente |
| Mensageria e streaming | Kafka local | Mensageria comercial validada; telemetria industrial pendente |
| Processamento distribuído | Spark em containers locais | Pendente |
| Orquestração | Airflow em containers locais | Pendente |
| Inferência | Scikit-learn em serviço FastAPI containerizado | Pipeline, gateway e inferência validados sem retreinamento |
| Otimização | Python; serviço containerizado previsto | Pendente |
| Execução de serviços | Docker Compose | Fundação e serviços de SD implementados; Spark/Airflow e demais etapas pendentes |
| Replicação e recuperação | Kubernetes local com kind e HPA | Pendente |
| Observabilidade | Prometheus e Grafana, logs e rastreabilidade | Pendente |
| Precificação | Interface web acessível via localhost | Pendente |
| Operação e versionamento | Makefile e GitHub | Makefile e repositório existentes; comandos evoluem com as implementações |

Representar as três fábricas por produtores IoT com identidade, configuração e ciclo de execução independentes. Não se exige host físico por fábrica. Centralizar logicamente processamento analítico, custo/capacidade, inferência, otimização e precificação; réplicas não alteram a fábrica de atendimento fixada previamente nem criam capacidade industrial.

Kafka deverá separar telemetria e lotes comerciais por contratos/tópicos. O envelope proposto identifica `evento_id`, `unidade_fabril_id`, `maquina_id`, `origem`, `timestamp_evento` e versão do esquema; registrar recepção, correlação de lotes, particionamento, offsets, confirmações e reentregas. Não presumir ordem global ou processamento exatamente uma vez. Idempotência da Bronze e taxa de anomalias parametrizável continuam pendentes.

Docker Compose sustenta a operação local. Kubernetes com kind atende aos requisitos acadêmicos de replicação, escalabilidade, HPA e recuperação; não é eliminado pela retirada da nuvem. Dimensionar workers, brokers e réplicas à CPU, memória e disco disponíveis. Registrar a topologia realmente executada e qualquer ensaio não realizado. Não reduzir os critérios de conclusão apenas porque o host tem recursos limitados.

Definir a responsabilidade e o endpoint de cada serviço em Compose e kind, sem duplicar gravações ou consumidores com efeitos não controlados. Nós kind no mesmo host permitem experimentos de falha lógica, sem demonstrar disponibilidade entre hosts físicos independentes. A configuração multinó e a persistência ainda precisam de implementação e evidência.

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
* **Pendências:** implementar os serviços restantes de ID/OS, Kubernetes/HPA, Prometheus/Grafana, segurança, persistência/recuperação e interface; validar integração e experimentos. A mudança documental não comprova execução desses componentes.
