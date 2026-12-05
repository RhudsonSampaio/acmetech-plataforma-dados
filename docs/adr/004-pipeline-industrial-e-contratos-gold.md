# ADR-004: Pipeline industrial versionado e contratos Gold

* **Status:** Implementado; evidências de validação na [Entrega 2](../entregas/entrega-2.md).
* **Data:** 2026-12-04
* **Contexto:** A Entrega 2 de ID precisa fornecer CPV, custo incremental e capacidade residual por fábrica/recurso para OS, preservando a Fundação e o modelo comercial v1. Todos os parâmetros adicionais são hipóteses sintéticas, sem validação de uma indústria real.

## Decisão

Preservar `maquinas` e `custos_sku` da Fundação. Acrescentar snapshots em `industrial_produtos`, `industrial_fabricas`, `industrial_maquinas`, `industrial_roteiros`, `industrial_custos` e `industrial_clientes`, com índices únicos por dataset/chave natural. M-01 a M-03 mantêm todos os parâmetros originais e são associadas à matriz no novo catálogo. M-04 a M-07 ampliam o cenário. O contrato v1 utiliza um recurso dedicado por SKU/fábrica; roteiros alternativos ou compartilhados exigem evolução explícita do contrato.

A configuração JSON, sua versão e a semente identificam um dataset imutável. Cada fábrica possui sequência pseudoaleatória própria e origem identificada; a execução atual é em lote centralizado, sem declarar produtores Kafka industriais implementados. A Bronze industrial tem namespace próprio e não altera os Parquets anteriores.

Spark 3.5.5, Python 3.11 e Java 17 executam em container, no modo `local[2]`. O conector S3A usa Hadoop AWS 3.3.4 e SDK Java 1.12.262, com hashes conferidos na construção. A leitura ocorre diretamente no SeaweedFS por S3A. A escrita utiliza Parquet do Spark em diretório temporário local e publicação S3 com reconciliação de SHA-256. O manifesto é publicado por último; somente seus objetos constituem uma versão concluída. A gravação direta com o committer padrão falhou no rename de diretórios no SeaweedFS 3.79 durante a integração; o fluxo adotado evita depender dessa operação.

Silver valida chaves, tipos, duplicatas, sensores, datas e referências cadastrais. Preserva rejeitados com motivos e reconcilia `recebidos = aprovados + rejeitados`. Um registro com mais de um motivo continua sendo contado uma única vez entre os rejeitados.

Gold separa contratos de custos e capacidade, com schema versionado e validação Pydantic. Custos utilizam observação encerrada antes do corte; demanda regular refere-se ao horizonte futuro e deve estar disponível no corte. O consumidor deverá conferir também a publicação física do snapshot. Câmbio é cenário configurado, não cotação externa ou previsão.

Airflow 2.10.5 usa LocalExecutor e PostgreSQL 16.8. A DAG coordena Bronze, Silver, Gold e validação, com duas retentativas e uma execução ativa. Chama etapas HTTP internas do serviço Spark; não monta o socket Docker. A publicação validada atualiza o ponteiro de leitura do portal. A interface industrial consulta exclusivamente a Gold publicada, sem implementar precificação.

O perfil `id` controla os novos serviços. Makefile centraliza construção, subida, testes, pipeline, integração e demonstração. Metadados/logs do Airflow persistem em volumes próprios; os volumes anteriores permanecem preservados.

## Alternativas Consideradas

* **Modificar o catálogo legado:** descartado para evitar regressão das entregas anteriores e mudança silenciosa dos parâmetros originais.
* **Inferir produção pela potência:** descartado; produção e horas têm registros próprios e coerência física verificável.
* **Tratar ausência de informação como zero:** descartado; custos e residual indisponíveis permanecem nulos, com motivo de qualidade.
* **Usar capacidade residual no CIF:** descartado; o rateio utiliza a capacidade normal do mesmo período do custo fixo.
* **Treinar novamente o modelo comercial para ACME cativa:** fora desta entrega. Compromissos intragrupo são reservados separadamente; cotações continuam com aceite probabilístico do modelo v1.
* **Cluster Spark multinó ou serviços de nuvem:** não necessários a esta execução local. O modo local não comprova escalabilidade ou tolerância a falhas entre hosts.

## Consequências

* **Positivas:** reprodução por versão/semente, preservação das entregas anteriores, reconciliação, rastreabilidade e contratos consumíveis por OS.
* **Negativas:** staging local exige disco; tentativas interrompidas podem deixar objetos sem manifesto, que não devem ser consumidos. Não há transação distribuída MongoDB/S3 ou garantia global exatamente uma vez.
* **Limitações:** parâmetros sintéticos; energia estimada sob hipótese de representatividade dos intervalos válidos; ausência de estoque, setup, sequenciamento e otimização. Streaming industrial definitivo, API externa, Kubernetes e observabilidade final continuam nas próximas etapas.

Referências: [Spark 3.5.5 e integração de armazenamento](https://spark.apache.org/docs/3.5.5/cloud-integration.html), [Hadoop S3A](https://hadoop.apache.org/docs/r3.3.4/hadoop-aws/tools/hadoop-aws/index.html), [Airflow 2.10.5 em Docker](https://airflow.apache.org/docs/apache-airflow/2.10.5/howto/docker-compose/index.html) e [dependências das tarefas](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/tasks.html).
