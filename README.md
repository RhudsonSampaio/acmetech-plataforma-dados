# Plataforma de Dados Industriais AcmeTech — Projeto Interdisciplinar

Projeto integrado de **Integração de Dados (ID)**, **Sistemas Distribuídos (SD)** e **Otimização de Sistemas (OS)** para precificação B2B. ID fornece a estimativa de custo; SD disponibiliza uma regressão logística para estimar a probabilidade de aceite; OS utiliza essas informações para maximizar a margem de contribuição esperada, considerando restrições de preço.

A implementação presente corresponde à Fundação de ID: telemetria IoT de 3 máquinas com 4 sensores por máquina, catálogo operacional e ingestão no Lakehouse (`Bronze -> Silver -> Gold`). As demais etapas estão planejadas; os marcos acadêmicos entregues não implicam implementação dos respectivos serviços neste repositório.

## Arquitetura Integrada

```mermaid
flowchart LR
  subgraph ID["Integração de Dados — ID"]
    direction TB
    FONTES["Simulador IoT e catálogo MongoDB<br/>Implementado"]
    BR["Ingestão Python e Bronze Parquet<br/>SeaweedFS / S3 — Implementado"]
    SG["Spark: Silver e Gold<br/>Pendente"]
    CUSTO["Estimativa de custo por SKU<br/>Pendente"]
    BI["Airflow e dashboard<br/>Pendente"]
    STREAM["Streaming, alertas, API externa e qualidade<br/>Pendente"]
    FONTES --> BR
    BR -.-> SG
    SG -.-> CUSTO
    SG -.-> BI
    STREAM -.-> SG
  end

  subgraph SD["Sistemas Distribuídos — SD"]
    direction TB
    GW["Gateway e Compose dos serviços SD<br/>Pendente"]
    LR["Regressão logística<br/>Inferência síncrona — Pendente"]
    KAFKA["Kafka e processamento em lote assíncrono<br/>Pendente"]
    OPS["Kubernetes, HPA, resiliência,<br/>segurança e observabilidade — Pendente"]
    GW -.-> LR
    GW -.-> KAFKA
    KAFKA -.-> LR
    OPS -.-> GW
  end

  subgraph OS["Otimização de Sistemas — OS"]
    direction TB
    OPT["Maximização da margem de contribuição esperada<br/>Restrições de preço — Pendente"]
    EXP["Modelagem, implementação,<br/>experimentos e artigo — Pendentes"]
    OPT -.-> EXP
  end

  CUSTO -.->|custo estimado| OPT
  OPT -.->|preço candidato e contexto| GW
  LR -.->|probabilidade de aceite| OPT

  classDef implementado fill:#dcfce7,stroke:#15803d,color:#14532d;
  classDef pendente fill:#fef3c7,stroke:#a16207,color:#713f12,stroke-dasharray:5 5;
  class FONTES,BR implementado;
  class SG,CUSTO,BI,STREAM,GW,LR,KAFKA,OPS,OPT,EXP pendente;
  style ID fill:#eff6ff,stroke:#2563eb
  style SD fill:#f5f3ff,stroke:#7c3aed
  style OS fill:#fff7ed,stroke:#ea580c
```

**Legenda:** verde e borda contínua = implementado; amarelo e borda tracejada = pendente. Setas contínuas representam fluxos existentes; tracejadas, integrações previstas. O Compose atual executa a Fundação de ID; a composição dos serviços de SD ainda está pendente.

O ciclo de integração avalia preços candidatos: OS consulta a probabilidade de aceite em SD e combina o resultado com o custo estimado por ID. Programação não linear e gradiente projetado são alternativas em discussão, sem decisão definitiva de método ou algoritmo.

## Entregas e Documentação das Disciplinas

| Data | Disciplina | Marco | Situação |
| --- | --- | --- | --- |
| 21/11/2026 | SD | Checkpoint 1 | Entregue conforme cronograma informado |
| 24/11/2026 | ID | Entrega 1 — Fundação | Entregue |
| 04/12/2026 | SD | Checkpoint 2 — Compose, gateway, inferência síncrona e lote assíncrono via Kafka | Previsto; implementação pendente neste repositório |
| 08/12/2026 | ID | Entrega 2 — Spark, Silver, Gold, Airflow e dashboard | Pendente |
| 14/12/2026 | SD | Entrega final — Kubernetes, HPA, resiliência, segurança e observabilidade | Pendente |
| 17/12/2026 | ID | Entrega 3 — streaming, alertas, API externa e qualidade | Pendente |
| A confirmar | OS | Modelagem, implementação, experimentos e artigo científico | Pendente |

* [Roadmap: checklists, dependências e critérios de validação](docs/roadmap.md)
* [Integração de Dados](docs/disciplinas/integracao-de-dados.md)
* [Sistemas Distribuídos](docs/disciplinas/sistemas-distribuidos.md)
* [Otimização de Sistemas](docs/disciplinas/otimizacao-de-sistemas.md)

**Pendências da Fundação:** validar a idempotência da Bronze e parametrizar a taxa de anomalias. Atualmente, a reexecução gera novos eventos e lotes; o comportamento append-only não comprova idempotência. A probabilidade de anomalia está fixa em `0.05` no simulador.

## Arquitetura da Fundação (Entrega 1)

```mermaid
flowchart LR
  subgraph Fontes["1. Fontes e Catálogo Operacional"]
    SIM["Simulador IoT AcmeTech<br/>(3 máquinas, 4 sensores)"]
    MONGO[("MongoDB<br/>Catálogo de Máquinas (Embedding)<br/>+ Custos Diretos por SKU")]
  end

  subgraph Ingestao["2. Ingestão Batch (Docker / Python)"]
    SEED["popular_catalogo.py<br/>(Upsert Idempotente)"]
    ING["ingestao_bronze.py<br/>(Parquet + Partição por Data)"]
  end

  subgraph Lakehouse["3. Lakehouse (SeaweedFS / API S3)"]
    BRONZE[("Camada Bronze<br/>s3://acmetech-lake/bronze/sensores/<br/>ano=YYYY/mes=MM/dia=DD/")]
    SILVER[("Camada Silver<br/>(Entrega 2 - Spark)")]
    GOLD[("Camada Gold<br/>(Entrega 2 - Custos Energéticos)")]
  end

  SEED -->|sincroniza metadados| MONGO
  MONGO -->|lê máquinas ativas| ING
  SIM -->|gera telemetria bruta| ING
  ING -->|grava Parquet imutável| BRONZE
  BRONZE -.->|próxima etapa| SILVER
  SILVER -.->|próxima etapa| GOLD
```

### Componentes Implementados

* **MongoDB (`acmetech-mongodb`):** catálogo operacional de máquinas e sensores (padrão *embedding*) e cadastro sintético de custos diretos por SKU (`popular_catalogo.py`).
* **SeaweedFS (`acmetech-seaweedfs`):** armazenamento de objetos compatível com Amazon S3 (`s3://acmetech-lake`) para o *lakehouse*.
* **Pipeline de Ingestão (`acmetech-ingestao`):** simula leituras periódicas com ~5% de anomalias brutas preservadas e grava lotes **Parquet** particionados por data na camada **Bronze** (`ingestao_bronze.py`).
* **Observabilidade Local (`acmetech-mongo-express` e Filer UI):** interfaces web para inspeção visual das coleções do MongoDB e dos arquivos Parquet no SeaweedFS.

## Como Executar

1. Copie o arquivo de variáveis de ambiente:
   ```bash
   cp -n .env.example .env
   ```

2. Suba os serviços e execute a carga inicial:
   ```bash
   make subir
   ```

3. Acompanhe os logs e valide os arquivos gerados:
   ```bash
   make logs
   make testar
   make inspecionar
   ```

4. Para encerrar e remover volumes:
   ```bash
   make derrubar
   ```

## Interfaces Visuais (Navegador)

Com os containers em execução (`make subir`), acesse:
* **SeaweedFS Filer UI (buckets e arquivos Parquet):** http://localhost:8888
* **SeaweedFS Master UI (cluster e volumes):** http://localhost:9333
* **Mongo Express (coleções `maquinas` e `custos_sku`):** http://localhost:8081

## Documentação e Governança

* [ADR-001: Armazenamento Analítico em Lakehouse (SeaweedFS + Medalhão)](docs/adr/001-lakehouse-medalhao.md)
* [ADR-002: Catálogo Operacional e Custos Diretos em MongoDB](docs/adr/002-catalogo-nosql-mongodb.md)
* [Runbook Operacional](docs/runbook.md)
