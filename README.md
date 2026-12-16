# Plataforma de Dados Industriais AcmeTech - Projeto Interdisciplinar

A AcmeTech é uma indústria B2B fictícia de insumos químicos e poliméricos usada como cenário deste projeto. A operação trabalha com três linhas fornecidas para processos produtivos de outras indústrias: resina base (`SKU-100`), composto polimérico (`SKU-200`) e solvente técnico (`SKU-300`). Entre suas aplicações fictícias, esses insumos podem integrar engenhocas destinadas à captura de aves de pernas ligeiras, cuja eficácia permanece sujeita a validação experimental.

O cenário industrial reúne três unidades fabris: a matriz atende resinas, polímeros e solventes; a Filial 01, resinas e polímeros; e a Filial 02, polímeros e solventes. A precificação fica centralizada, com a fábrica de atendimento definida antes da otimização. O preço segue como decisão; a escolha da fábrica não entra no solver nesta versão.

Na estrutura comercial, a ACME Corporation é o cliente cativo intragrupo (Key Account), com fornecimento exclusivo pela AcmeTech e compromissos regulares separados da carteira em precificação. Sua participação de aproximadamente 20% no faturamento é uma hipótese experimental. O gerador comercial já trabalha com 5.000 clientes, cinco segmentos e 36 meses de histórico: 10 mil cotações para desenvolvimento, 500 mil para experimentação e 5 milhões para testes de escalabilidade. Esses volumes medem também a carga computacional; quantidades, compras e aceites precisam ser calibrados à capacidade de cada unidade, sem transformar repetições de teste em demanda industrial.

O repositório integra três disciplinas em torno de um problema de precificação B2B:

- **Integração de Dados (ID):** estima o custo dos produtos a partir da telemetria de chão de fábrica e do cadastro operacional.
- **Sistemas Distribuídos (SD):** expõe uma regressão logística para estimar a probabilidade de aceite das cotações.
- **Otimização de Sistemas (OS):** cruza custo incremental e probabilidade de aceite para maximizar a margem de contribuição esperada de uma carteira de cotações, respeitando limites de preço e capacidade produtiva residual por fábrica e recurso.

Hoje o repositório preserva a **Fundação de ID** com suas três máquinas e já implementa a evolução da **Entrega 2**: sete recursos nas três fábricas, quatro sensores por máquina, geração industrial reproduzível, Spark, Silver/Gold, Airflow e portal industrial. SD já reúne geração comercial sintética, regressão logística validada, gateway FastAPI, inferência síncrona e lotes assíncronos via Kafka, com estados e resultados no MongoDB. OS também já recomenda preços com contratos congelados e validação experimental. A Entrega 3 de ID acrescenta streaming industrial, alertas, PTAX, monitoramento, relatório técnico e roteiro revisados, com evidências locais; apresentação ao vivo, vídeo de contingência e submissão no Canvas permanecem pendentes. Um marco marcado como entregue no cronograma da disciplina não significa que o serviço já esteja implementado aqui.

A expansão industrial já está parametrizada como cenário sintético, com diferenças de produtividade, eficiência, tarifas e custos. Os três SKUs, M-01 a M-03 e seus parâmetros originais continuam preservados; M-04 a M-07 pertencem à evolução da Entrega 2. O cenário comercial mantém os perfis de desenvolvimento e experimental executados; o de 5 milhões ainda não foi executado. Isso não muda o escopo da Fundação já entregue.

## Arquitetura Integrada

![Arquitetura integrada: ID à esquerda e SD à direita fornecem custo e probabilidade de aceite à OS, centralizada abaixo. O cenário industrial, Spark/Silver/Gold, Airflow, portal, geração comercial, gateway, inferência, lotes Kafka e recomendação de preços estão implementados. Verde indica componentes implementados; neutro, pendentes.](docs/diagramas/arquitetura.svg)

Fonte: [arquitetura.d2](docs/diagramas/arquitetura.d2). Para gerar o SVG de novo, instale o [D2 0.9+](https://d2lang.com/releases/0.9.0/) (com TALA) e rode `make diagramas` (se o binário estiver fora do `PATH`, use `make diagramas D2=/caminho/para/d2`).

A cada nova entrega, atualize o `.d2`, gere o SVG novamente e ajuste o [roadmap](docs/roadmap.md) no mesmo commit. O diagrama traz a visão conceitual; o detalhamento fica na documentação de cada disciplina.

- **Legenda:** verde com borda contínua = implementado; neutro tracejado = pendente. Setas contínuas indicam fluxos ativos; tracejadas, integrações previstas.
- **Execução atual:** o Compose sobe a Fundação de ID e os serviços do Checkpoint 2 de SD; `make subir-id` acrescenta Spark, Airflow e portal pelo perfil `id`, preservando os volumes na parada normal.
- **Ciclo de precificação:** para avaliar preços candidatos, OS consulta a probabilidade de aceite em SD e cruza o resultado com o custo e a capacidade residual da fábrica de atendimento vindos de ID. A formulação não linear utiliza gradiente com penalidades como método principal e Simulated Annealing na comparação, com validação por SLSQP e grade em caso pequeno.

## Modelo de Aceite Comercial (SD)

A primeira etapa do Checkpoint 2 já gera clientes e cotações sintéticas em Parquet, calcula histórico apenas com desfechos anteriores e treina regressão logística com separação temporal e comparação com baseline. Foram executados os perfis de 10 mil e 500 mil cotações; o de 5 milhões ficou só configurado. As bases grandes ficam fora do Git.

No teste experimental, o modelo obteve log loss de **0,633460**, Brier de **0,221715** e ROC-AUC de **0,689341**, com zero violações da relação inversa ao preço na verificação realizada. O indicador Key Account foi avaliado, mas não foi incluído no artefato experimental pelo critério da validação. Esses resultados são sintéticos; não validam capacidade das filiais nem desempenho comercial real.

Código: [comercial](comercial/). Configuração: [comercial-v1.json](configs/comercial-v1.json). Pipeline: [aceite-v1](modelos/aceite-v1/). Os [comandos de reprodução e resultados](docs/resultados/aceite-v1.md) detalham a instalação das dependências, os 27 testes aprovados, a calibração e as limitações. Com o ambiente preparado, use `make gerar-comercial`, `make treinar-comercial` e `make testar-comercial`, informando `PYTHON_COMERCIAL` se necessário. O mesmo pipeline é servido por FastAPI, sem retreinamento, e acessado pelo gateway nos fluxos síncrono e assíncrono.

A [auditoria final do Checkpoint 2](docs/entregas/auditoria-checkpoint-2/README.md) validou um clone limpo, sem `.env`, ambiente virtual ou bases locais: 53 testes aprovados, fluxos reais e retomada com volumes preservados. O Compose padrão já reúne todos os serviços necessários, e cada serviço próprio de SD tem Dockerfile independente.

O [Checkpoint 2 de SD](docs/entregas/checkpoint-2.md) reúne contrato HTTP, lotes persistidos, reentrega sem duplicação lógica, testes reais de indisponibilidade e métricas. Use `make testar-sd`, `make integrar-sd` e `make demo-sd`. O Swagger fica em `http://localhost:8080/docs` e a Kafka UI em `http://localhost:8082`. As bases comerciais de desenvolvimento e experimental já foram publicadas no SeaweedFS, com manifesto, hashes e instâncias independentes.

O Swagger recebeu um tema visual de cânions, com adaptação aos modos claro e escuro. A documentação continua interativa, com as mesmas rotas e contratos.

A [entrega final de SD](docs/entregas/sd-final.md) acrescenta um kind isolado com três nós, HPA de 2 a 4 réplicas de inferência, JWT RS256, Ingress, Redis, histórico comercial e Prometheus/Grafana/Jaeger. O Compose continua atendendo o portal de OS, com os mesmos contratos e modelo. Os dados e as credenciais do kind são independentes.

Use `make subir-k8s`, `make validar-sd-final`, `make carga-sd-final` e `make falhas-sd-final`. `make interfaces-k8s` lista Swagger HTTPS (`https://localhost:18443/docs`), Prometheus e Grafana (`http://localhost:13000`). Use `make token-sd` para emitir um JWT de dez minutos e autorize-o no Swagger. O Compose preserva as chamadas locais de OS. A [auditoria U01–U07 e o material para o relatório](docs/entregas/sd-final/material-relatorio.md) reúnem evidências, análise hipotética AWS e roteiro preenchido. A tag final aguardará o relatório autoral. `make parar-k8s` para os nós sem apagar volumes.

A [Entrega 2 de ID](docs/entregas/entrega-2.md) publica CPV, custo incremental e capacidade residual em contratos Gold versionados. Use `make subir-id`, `make testar-id`, `make pipeline-id`, `make integrar-id` e `make demo-id`. O portal industrial fica em `http://localhost:8083` e o Airflow em `http://localhost:8084`. O portal lê os dados publicados e reúne os links das interfaces; a recomendação de preços está integrada na etapa de OS abaixo.

## Recomendação de preços (OS)

A etapa de OS já recomenda preços no mesmo portal de `http://localhost:8083`. A carteira mantém cliente, quantidade, SKU, fábrica e máquina fixos; CPV define o piso comercial e custo incremental entra na contribuição esperada. O serviço combina a Gold congelada e a regressão logística v1, confere a probabilidade na inferência HTTP e informa capacidade e inviabilidade. Nenhuma venda é executada.

O portal agora separa Indústria, Precificação e Laboratório de Otimização. Na precificação, pesquise os clientes existentes, selecione produto, fábrica, recurso e quantidade, simule preços e monte uma carteira. A recomendação individual ou conjunta continua usando os serviços de OS e SD; custos, limites e cálculos ficam no backend. O laboratório consulta os experimentos já registrados e identifica novas execuções separadamente.

O botão de auditoria abre o desenvolvimento matemático com eventos reais de gradiente ou Annealing, controles de reprodução, referências numéricas e exportação JSON/CSV. MathJax e Rough.js estão versionados e são servidos localmente. A auditoria admite uma ou duas cotações no mesmo recurso; os históricos ficam fora do Git, em `artefatos/otimizacao/auditorias`. [Funcionamento, contratos e evidências](docs/entregas/portal-e-auditoria.md).

Use `make subir-os`, `make testar-os`, `make validar-portal`, `make integrar-os`, `make demo-os` e `make experimentar-os`. Os experimentos comparam markup, otimização individual e conjunta em 30 carteiras por cenário. Capacidade em expectativa não garante atendimento: a frequência simulada de sobrecarga acompanha os resultados. O artigo e a revisão final permanecem pendentes. [Reprodução, decisões e evidências](docs/entregas/otimizacao-de-sistemas.md). [Substrato técnico para o artigo](docs/artigo-os/substrato.md).

## Implantação e Portabilidade

A proposta é ter produtores IoT independentes na matriz e nas duas filiais, comunicando-se por Kafka com o processamento analítico e a precificação centralizados. Essa separação é lógica; não exige uma máquina física por fábrica. O desenvolvimento segue local, com Compose e kind multinó quando os recursos permitirem.

A decisão desta versão acadêmica é executar toda a plataforma localmente: SeaweedFS, MongoDB, Kafka, Spark, Airflow, serviços Python e interface web de precificação via localhost. Docker Compose organiza os serviços; Kubernetes local com kind atende aos experimentos de replicação, HPA, escalabilidade e recuperação. Prometheus e Grafana já monitoram os serviços de SD no kind. A Fundação, o cenário industrial, Spark, Airflow, portal de indicadores, modelo, gateway, inferência, Kafka e consumidor de lotes já existem; kind, HPA, segurança e observabilidade de SD foram validados; o streaming industrial com janelas e alertas está validado localmente; a recomendação de preços já está integrada ao portal em cenário sintético.

O Makefile centraliza a operação, e o GitHub mantém o versionamento. Gateway, pedidos, inferência e consumidor possuem Dockerfiles próprios em `sd/docker/`; as dependências do modelo e seu artefato permanecem iguais. Não haverá implantação AWS nem dependência de créditos ou contas de infraestrutura. Containers, configuração externa, dependências fixadas e API S3 preservam a portabilidade para uma implantação futura, fora do escopo acadêmico atual. A API externa prevista em ID continua como requisito de integração, com tratamento de indisponibilidade e alternativa local para reprodução.

![Implantação local: produtores das três fábricas convergem para Kafka e serviços centrais em Compose, com kind para replicação e recuperação e Prometheus/Grafana para observabilidade. Verde indica componentes existentes; neutro, pendentes.](docs/diagramas/implantacao.svg)

Fonte: [implantacao.d2](docs/diagramas/implantacao.d2). `make diagramas` regenera os quatro diagramas. O [ADR-003](docs/adr/003-portabilidade-e-implantacao-aws.md) consolida a execução local, a persistência e a portabilidade. O nome histórico do arquivo foi preservado; a estratégia AWS foi substituída.

Use `make help` para consultar os comandos disponíveis. Os alvos de SD cobrem testes, demonstração, falhas e publicação comercial; os de ID já cobrem Spark, DAG, contratos e portal. Os comandos de OS cobrem recomendação, testes, experimentos e integração; os alvos de kind já cobrem implantação isolada, HPA, falhas e observabilidade.

## Entregas e Documentação

| Data | Disciplina | Marco | Situação |
| :--- | :--- | :--- | :--- |
| 21/11/2026 | SD | Checkpoint 1 | Entregue (conforme cronograma) |
| 24/11/2026 | ID | Entrega 1 — Fundação | Entregue |
| 04/12/2026 | SD | Checkpoint 2 — Compose, gateway, inferência síncrona e lote assíncrono via Kafka | [Validado localmente](docs/entregas/checkpoint-2.md) |
| 06/12/2026 | OS | Trabalho final e artigo científico | Implementação e experimentos validados; artigo em revisão |
| 08/12/2026 | ID | Entrega 2 — Spark, Silver, Gold, Airflow e dashboard | [Validado localmente](docs/entregas/entrega-2.md) |
| 14/12/2026 | SD | Entrega final — Kubernetes, HPA, resiliência, segurança e observabilidade | [Validado em 13/12; complementado em 15/12](docs/entregas/sd-final.md) |
| 17/12/2026 | ID | Entrega 3 — streaming, alertas, API externa e qualidade | [Revisada e pronta para envio (tag `entrega-3`)](docs/entregas/entrega-3/resumo.md); apresentação e Canvas pendentes |

O prazo interno pretendido é **06/12/2026 (domingo)** para concluir a versão final integrada das três disciplinas, com todos os requisitos funcionais, científicos e tecnológicos, não apenas um MVP. Os prazos oficiais acima e as etapas intermediárias permanecem; a meta interna não marca pendências como concluídas. Cada etapa deverá preservar documentação, testes, evidências e tags de commits validados. Após domingo, o foco passa a submissões, apresentações, estudos e eventuais correções.

Documentação do projeto:

- [Entrega 3 de ID: resumo, relatório, roteiro e evidências](docs/entregas/entrega-3/resumo.md)
- [OS: implementação, experimentos e reprodução](docs/entregas/otimizacao-de-sistemas.md)
- [Substrato técnico do artigo](docs/artigo-os/substrato.md)
- [Entrega 2 de ID: reprodução, contratos e evidências](docs/entregas/entrega-2.md)
- [ADR-004: pipeline industrial e contratos Gold](docs/adr/004-pipeline-industrial-e-contratos-gold.md)
- [Entrega final de SD: Kubernetes, segurança e evidências](docs/entregas/sd-final.md)
- [ADR-006: isolamento, segurança e observabilidade](docs/adr/006-kubernetes-local-seguranca-e-observabilidade.md)
- [Checkpoint 2 de SD: reprodução, demonstração e evidências](docs/entregas/checkpoint-2.md)
- [Geração comercial e modelo de aceite: execução e resultados](docs/resultados/aceite-v1.md)
- [Modelagem matemática e metodologia experimental](docs/modelagem-e-metodologia.md)
- [Roadmap (checklists, dependências e critérios de validação)](docs/roadmap.md)
- [Integração de Dados](docs/disciplinas/integracao-de-dados.md)
- [Sistemas Distribuídos](docs/disciplinas/sistemas-distribuidos.md)
- [Otimização de Sistemas](docs/disciplinas/otimizacao-de-sistemas.md)

**Evolução da Fundação na Entrega 2:**

- **Idempotência na Bronze industrial:** o novo protocolo reproduz eventos e objetos por configuração/semente, confere os hashes e recusa sobrescrita divergente. Os lotes históricos da Fundação continuam preservados.
- **Taxa de anomalias:** o gerador industrial já aceita a probabilidade configurada, com testes nos extremos 0 e 1. O simulador legado permanece disponível para reprodução da Entrega 1.

## Entrega 3 de ID — monitoramento industrial

O streaming usa o Kafka existente, com tópicos próprios e chave por máquina. Spark preserva os brutos na Bronze, valida as referências do catálogo e atualiza janelas de um minuto, com watermark de dois minutos. Os alertas saem antes da agregação; o gabarito das anomalias fica separado do detector.

A PTAX de venda do Banco Central enriquece uma versão complementar dos custos, usando apenas cotações publicadas até o corte do cenário. Cache e fallback mantêm o processamento industrial funcionando durante a indisponibilidade da API. A Gold v1 e os snapshots de OS continuam preservados.

```bash
make subir-id3             # Preparação; deixe fora do tempo da apresentação
make testar-id3            # Testes de ID; evidências na pasta da Entrega 3
make batch-id3             # DAG batch + enriquecimento e reexecução idempotente
make integrar-id3          # Ensaio real de streaming, qualidade, alertas e PTAX
make anomalia-id3          # Injeta temperatura acima de 140 °C na M-01; retorna o ID
make atualizar-cambio-id3  # Consulta real e custos complementares
make falha-api-id3         # Falha controlada só no cliente, com cache explícito
make qualidade-id3        # Registro inválido enviado à quarentena
make demo-id3              # Consulta painel, janelas, alertas e qualidade
make retomar-id3           # Reinício de ID3 e reentrega sem duplicação lógica
make parar-id3             # Para somente simulador/streaming; preserva os dados
```

Abra `http://localhost:8083/#monitoramento`. A nova aba mostra leituras, janelas, alertas, filtros, qualidade e PTAX; as demais telas mantêm seu funcionamento. Kafka UI continua em `http://localhost:8082` e Airflow em `http://localhost:8084`, com a DAG `acmetech_industrial_id3`.

A reprodução limpa da árvore modificada está em `make reproduzir-id3`: cria um projeto temporário com portas 28081–28084, 28333, 28888, 29092, 29333 e 37017, sem apagar volumes existentes. O ensaio não inclui SD ou OS. [Resumo, métricas e limitações](docs/entregas/entrega-3/resumo.md), [relatório técnico](docs/entregas/entrega-3/relatorio-tecnico-id.pdf), [roteiro](docs/entregas/entrega-3/roteiro-demonstracao.md), [roteiro PDF](docs/entregas/entrega-3/roteiro-demonstracao.pdf) e [fluxo de ID3](docs/diagramas/entrega-3.svg). O relatório técnico e o roteiro estão revisados e versionados na tag `entrega-3`; apresentação, vídeo de contingência e submissão no Canvas permanecem pendentes.

## Arquitetura da Fundação (Entrega 1)

![Arquitetura da Fundação: simulador IoT e catálogo MongoDB alimentam a ingestão Python, que grava Parquet na Bronze do SeaweedFS; Silver e Gold permanecem pendentes.](docs/diagramas/fundacao.svg)

Fonte: [fundacao.d2](docs/diagramas/fundacao.d2) (`make diagramas` atualiza os diagramas com D2 e TALA). A camada Bronze grava os lotes em `s3://acmetech-lake/bronze/sensores/ano=YYYY/mes=MM/dia=DD/`.

### Componentes Implementados

- **MongoDB (`acmetech-mongodb`):** catálogo operacional de máquinas e sensores (padrão `embedding`) e cadastro sintético de custos diretos por SKU (`popular_catalogo.py`).
- **SeaweedFS (`acmetech-seaweedfs`):** object storage compatível com S3 (`s3://acmetech-lake`) para o lakehouse.
- **Pipeline de Ingestão (`acmetech-ingestao`):** simula leituras periódicas com probabilidade de 5% de gerar anomalias brutas, preservadas nos arquivos Parquet particionados por data na Bronze (`ingestao_bronze.py`).
- **Observabilidade Local (`acmetech-mongo-express` e Filer UI):** interfaces web para inspecionar as coleções do MongoDB e os Parquets no SeaweedFS.

## Como Executar

1. Crie o arquivo de variáveis de ambiente:
   ```bash
   cp -n .env.example .env
   ```

2. Suba os serviços e execute a carga inicial. O Makefile utiliza o Compose padrão, que contém Fundação e SD:
   ```bash
   make subir
   ```
   O comando equivalente é `docker compose up --build -d` (sem `-d`, os logs permanecem no terminal). Não é necessário combinar arquivos `-f`. Os valores padrão permitem iniciar sem `.env`; use `.env.example` para personalizar portas e parâmetros locais.

3. Acompanhe os logs e valide os arquivos gerados:
   ```bash
   make logs
   make testar
   make inspecionar
   ```

4. Para encerrar preservando os volumes:
   ```bash
   make parar
   ```

   Para reiniciar a Fundação do zero, removendo os volumes:
   ```bash
   make derrubar
   ```

## Interfaces Visuais (Navegador)

Consulte `make interfaces`. Com os containers em execução (`make subir`), acesse:

* **Portal industrial e precificação:** http://localhost:8083 (com `make subir-id` e `make subir-os`)
* **Airflow:** http://localhost:8084 (com `make subir-id`)
* **Gateway / Swagger UI:** http://localhost:8080/docs
* **Kafka UI:** http://localhost:8082
* **SeaweedFS Filer UI (buckets e arquivos Parquet):** http://localhost:8888
* **SeaweedFS Master UI (cluster e volumes):** http://localhost:9333
* **Mongo Express (coleções `maquinas` e `custos_sku`):** http://localhost:8081

## Documentação e Governança

* [ADR-001: Armazenamento Analítico em Lakehouse (SeaweedFS + Medalhão)](docs/adr/001-lakehouse-medalhao.md)
* [ADR-002: Catálogo Operacional e Custos Diretos em MongoDB](docs/adr/002-catalogo-nosql-mongodb.md)
* [ADR-003: Arquitetura Distribuída, Execução Local e Portabilidade](docs/adr/003-portabilidade-e-implantacao-aws.md)
* [Runbook Operacional](docs/runbook.md)
