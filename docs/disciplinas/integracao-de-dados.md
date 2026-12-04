# Integração de Dados

## Objetivo

Consolidar telemetria industrial, catálogo operacional e custos diretos para produzir uma estimativa de custo por SKU, unidade fabril e recurso produtivo. As estimativas de custo e capacidade residual alimentarão a precificação conjunta de uma carteira de cotações, com rastreabilidade da origem e do período dos dados. A fundamentação está em [Modelagem e metodologia experimental](../modelagem-e-metodologia.md).

## Requisitos e entregas

| Marco | Escopo | Situação |
| --- | --- | --- |
| 24/11/2026 — Entrega 1 | Fundação: catálogo, armazenamento e ingestão Bronze | Entregue |
| 08/12/2026 — Entrega 2 | Spark, Silver, Gold, Airflow e dashboard | Pendente |
| 17/12/2026 — Entrega 3 | Streaming, alertas, API externa e qualidade | Pendente |

Preservar os dados brutos, aplicar regras de qualidade nas transformações, associar medições aos metadados operacionais e publicar custos com unidades e período de referência definidos. A API externa e a fonte de streaming ainda precisam ser especificadas.

## Expansão industrial e comercial planejada

A matriz atenderá resinas, polímeros e solventes; a Filial 01, resinas e polímeros; e a Filial 02, polímeros e solventes. Preservar os três SKUs e M-01/M-02/M-03; sua associação conceitual à matriz e a criação parametrizável de novos recursos ainda não estão implementadas. Produtividade, eficiência, tarifa, custos e capacidade deverão ser identificados por fábrica/recurso, com elegibilidade e roteiros fixos por SKU.

A geração proposta cobre 5.000 clientes, cinco segmentos e 36 meses, com perfis de 10 mil, 500 mil e 5 milhões de cotações. A ACME Corporation integra a base como Key Account; participação próxima de 20% do faturamento é hipótese experimental, sem ajuste obrigatório dos resultados. Calibrar frequências, quantidades e aceites com o parque industrial, separando réplicas de carga computacional da demanda econômica.

Essa evolução não altera o escopo da Entrega 1, os dados cadastrados ou as datas acadêmicas. O diagrama da Fundação continua documentando as três máquinas e a ingestão existentes.

## Conceitos teóricos

- **Lakehouse e padrão Medalhão:** Bronze preserva eventos brutos; Silver valida, deduplica e enriquece; Gold agrega indicadores e custos para consumo analítico.
- **Armazenamento colunar e particionamento:** Parquet organiza dados por colunas; partições de data delimitam leituras e reprocessamentos.
- **Modelagem documental:** sensores incorporados ao documento da máquina permitem leitura conjunta; chaves naturais e índices únicos sustentam upserts do catálogo.
- **Idempotência e qualidade:** reprocessar a mesma entrada deve ter efeito lógico controlado; escrita append-only e identificadores aleatórios, isoladamente, não garantem ausência de duplicatas.
- **Processamento distribuído e orquestração:** Spark executará transformações; Airflow coordenará dependências, execução e retentativas.
- **Streaming:** processamento contínuo exige regras para tempo de evento, atraso, duplicação e ordenação.

## Distribuição e portabilidade — planejadas

Conforme o [ADR-003](../adr/003-portabilidade-e-implantacao-aws.md), cada fábrica terá produtores IoT logicamente independentes, executáveis no mesmo host, e o processamento analítico será centralizado. Kafka transportará telemetria com fábrica, máquina, origem, evento e tempo identificados; definir esquema, particionamento, retenção e tratamento de reentregas sem pressupor idempotência da Bronze.

Executar Spark e Airflow em containers locais, com SeaweedFS como lakehouse e MongoDB como catálogo. Compose organiza os serviços; Kubernetes local com kind compõe os experimentos integrados. Preservar compatibilidade S3, configuração externa e persistência, validando restauração e reconciliação dos Parquets/metadados. AWS fica fora da versão acadêmica; portabilidade futura não exige outro armazenamento agora. A Fundação permanece em lotes, sem alteração de cadastro ou infraestrutura nesta etapa.

Preservar a Entrega 2 em 08/12 e a Entrega 3 em 17/12. A meta interna de 06/12/2026 abrange a versão final integrada, incluindo Silver/Gold, Spark, Airflow, dashboard, streaming, alertas, API externa e qualidade. Manter o requisito de integração externa com tratamento de indisponibilidade e alternativa local reproduzível. Na evolução de streaming, medir atraso, duplicatas, continuidade entre fábricas e recuperação; integrar evidências ao Prometheus/Grafana quando disponíveis.

Centralizar execução de pipelines, testes e demonstrações no Makefile, adicionando alvos apenas após validação e descrevendo-os em `make help`. Preservar entregas intermediárias com documentação específica, testes, evidências e tags de commits validados. Após 06/12, concentrar o planejamento em submissões, apresentações, estudos e correções. A meta não declara conclusão dos itens pendentes.

## Evidência comercial disponível em SD

O gerador comercial e o pipeline de aceite offline já estão implementados na [primeira etapa de SD](../resultados/aceite-v1.md), com dados Parquet de desenvolvimento/experimental. O Checkpoint 2 também publica os Parquets no SeaweedFS por versão/perfil/instância, com manifesto e reconciliação de hashes, e mantém Kafka comercial separado da futura telemetria. [Reprodução e evidências](../entregas/checkpoint-2.md). Isso valida a elegibilidade fabril no cenário comercial, sem cadastrar filiais ou dimensionar sua capacidade. A triagem sintética da matriz registra inclusive excedentes; os contratos de custo/capacidade, a telemetria por unidade e Silver/Gold continuam pendentes.

## Implementação existente

- [Compose](../../docker-compose.yml): MongoDB, SeaweedFS com API S3, Mongo Express e container de ingestão.
- [Catálogo](../../pipelines/popular_catalogo.py): 3 máquinas, 4 sensores por máquina e 3 SKUs; custos sintéticos de material e mão de obra, margem mínima e vínculo SKU–máquina; índices e upserts por chave natural.
- [Ingestão](../../pipelines/ingestao_bronze.py): consulta máquinas ativas, simula medições e grava Parquet em `s3://acmetech-lake/bronze/sensores/ano=YYYY/mes=MM/dia=DD/`, com `evento_id`, `lote_id`, `ingerido_em` e `origem`.
- [Teste da Fundação](../../tests/test_fundacao.py): verifica quantidade de leituras e campos obrigatórios de uma amostra. Não demonstra idempotência nem integração com MongoDB/S3.
- [Runbook](../runbook.md) e [ADRs](../adr/001-lakehouse-medalhao.md): execução e decisões da Fundação; o [ADR do catálogo](../adr/002-catalogo-nosql-mongodb.md) documenta a modelagem MongoDB.

O catálogo contém parâmetros de custo; a estimativa consolidada ainda não foi implementada. `consumo_kw` representa potência e precisa ser integrado no tempo para estimar energia em kWh. O rateio por unidade produzida e por SKU deve explicitar hipóteses de produção e tarifa. O CPV preliminar inclui material, MOD, energia e CIF; CIF fixo será apropriado pela produção normal, sem utilizar capacidade residual como denominador. O custo incremental relevante será disponibilizado separadamente, sem classificar automaticamente custos fixos apropriados como variáveis evitáveis.

## Próximas etapas

1. Validar a idempotência da Bronze com repetição da mesma entrada e recuperação após falha. Atualmente cada execução gera novos eventos e lotes; upsert do catálogo não valida a Bronze.
2. Parametrizar a probabilidade de anomalias, hoje fixa em `0.05`, com validação do intervalo e cenários reproduzíveis. A taxa é uma probabilidade de geração, não uma proporção exata de registros inválidos.
3. Implementar Silver com Spark, preservando rastreabilidade dos registros rejeitados e das regras de validação.
4. Implementar Gold com CPV e custo incremental separados, apropriação de CIF por capacidade normal e exposição cambial dos insumos; validar uma amostra contra cálculo manual.
5. Criar DAGs Airflow e dashboard, verificando reexecução e consistência com Gold.
6. Implementar streaming, alertas, API externa e verificações automatizadas de qualidade.
7. Publicar para OS contrato de custo e capacidade com SKU/fábrica/recurso, unidade monetária, horizonte, versão e qualidade; estimar capacidade efetiva por produtividade, horas e eficiência e descontar a demanda regular prevista.
8. Implementar fonte externa simulada de demanda regular, excluindo a carteira em otimização para evitar dupla contagem; tratar déficits explicitamente. Não se exige forecasting próprio; XGBoost permanece opcional.
9. Evoluir a geração industrial; a geração comercial reproduzível e a publicação Parquet já existem em SD, com sementes, instâncias e premissas registradas; preservar os três SKUs e máquinas e parametrizar a expansão.
10. Apurar CPV e custo incremental por SKU/fábrica, com parcelas por recurso e rateio normal; converter carga regular e da carteira para horas quando produtos heterogêneos compartilharem recursos.
11. Validar fábrica de atendimento e roteiro previamente definidos para cada cotação; não transferir automaticamente demanda para outra unidade diante de déficit.

Dependências e critérios de aceite detalhados no [roadmap](../roadmap.md).
