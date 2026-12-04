# Plataforma de Dados Industriais AcmeTech - Projeto Interdisciplinar

A AcmeTech é uma indústria fictícia de insumos químicos e poliméricos, concebida como cenário acadêmico para o projeto. Sua identidade é inspirada na ACME Corporation dos desenhos do Coiote e do Papa-Léguas. No mercado B2B, fornece resina base (SKU-100), composto polimérico (SKU-200) e solvente técnico (SKU-300) como insumos para processos produtivos de outras indústrias.

Projeto integrado de **Integração de Dados (ID)**, **Sistemas Distribuídos (SD)** e **Otimização de Sistemas (OS)** para precificação B2B. ID fornece a estimativa de custo; SD disponibiliza uma regressão logística para estimar a probabilidade de aceite; OS utiliza essas informações para maximizar a margem de contribuição esperada, considerando restrições de preço e capacidade produtiva residual na precificação conjunta de uma carteira de cotações.

A implementação presente corresponde à Fundação de ID: telemetria IoT de 3 máquinas com 4 sensores por máquina, catálogo operacional e ingestão no Lakehouse (`Bronze -> Silver -> Gold`). As demais etapas estão planejadas; os marcos acadêmicos entregues não implicam implementação dos respectivos serviços neste repositório.

## Arquitetura Integrada

![Arquitetura integrada: ID à esquerda e SD à direita fornecem custo e probabilidade de aceite à OS, centralizada abaixo. Verde indica componentes implementados; neutro, pendentes.](docs/diagramas/arquitetura.svg)

Fonte: [arquitetura.d2](docs/diagramas/arquitetura.d2). Para regenerar o SVG, instale [D2 0.9 ou superior](https://d2lang.com/releases/0.9.0/), com TALA incluído, e execute `make diagramas`. Para usar um binário fora do `PATH`, execute `make diagramas D2=/caminho/para/d2`.

As próximas implementações deverão atualizar o arquivo D2, regenerar o SVG e atualizar o [roadmap](docs/roadmap.md) **no mesmo commit**. O diagrama apresenta a arquitetura conceitual; os detalhes de cada entrega permanecem nos documentos das disciplinas.

**Legenda:** verde e borda contínua = implementado; fundo neutro e borda tracejada = pendente. Setas contínuas representam fluxos existentes; tracejadas, integrações previstas. O Compose atual executa a Fundação de ID; a composição dos serviços de SD ainda está pendente.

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

* [Modelagem matemática e metodologia experimental](docs/modelagem-e-metodologia.md)
* [Roadmap: checklists, dependências e critérios de validação](docs/roadmap.md)
* [Integração de Dados](docs/disciplinas/integracao-de-dados.md)
* [Sistemas Distribuídos](docs/disciplinas/sistemas-distribuidos.md)
* [Otimização de Sistemas](docs/disciplinas/otimizacao-de-sistemas.md)

**Pendências da Fundação:** validar a idempotência da Bronze e parametrizar a taxa de anomalias. Atualmente, a reexecução gera novos eventos e lotes; o comportamento append-only não comprova idempotência. A probabilidade de anomalia está fixa em `0.05` no simulador.

## Arquitetura da Fundação (Entrega 1)

![Arquitetura da Fundação: simulador IoT e catálogo MongoDB alimentam a ingestão Python, que grava Parquet na Bronze do SeaweedFS; Silver e Gold permanecem pendentes.](docs/diagramas/fundacao.svg)

Fonte: [fundacao.d2](docs/diagramas/fundacao.d2). Execute `make diagramas` para regenerar os diagramas integrado e da Fundação com D2 e TALA. A Bronze utiliza o prefixo `s3://acmetech-lake/bronze/sensores/ano=YYYY/mes=MM/dia=DD/`.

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
