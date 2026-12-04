# Integração de Dados

## Objetivo

Consolidar telemetria industrial, catálogo operacional e custos diretos para produzir uma estimativa de custo por SKU. As estimativas de custo e capacidade residual alimentarão a precificação conjunta de uma carteira de cotações, com rastreabilidade da origem e do período dos dados. A fundamentação está em [Modelagem e metodologia experimental](../modelagem-e-metodologia.md).

## Requisitos e entregas

| Marco | Escopo | Situação |
| --- | --- | --- |
| 24/11/2026 — Entrega 1 | Fundação: catálogo, armazenamento e ingestão Bronze | Entregue |
| 08/12/2026 — Entrega 2 | Spark, Silver, Gold, Airflow e dashboard | Pendente |
| 17/12/2026 — Entrega 3 | Streaming, alertas, API externa e qualidade | Pendente |

Preservar os dados brutos, aplicar regras de qualidade nas transformações, associar medições aos metadados operacionais e publicar custos com unidades e período de referência definidos. A API externa e a fonte de streaming ainda precisam ser especificadas.

## Conceitos teóricos

- **Lakehouse e padrão Medalhão:** Bronze preserva eventos brutos; Silver valida, deduplica e enriquece; Gold agrega indicadores e custos para consumo analítico.
- **Armazenamento colunar e particionamento:** Parquet organiza dados por colunas; partições de data delimitam leituras e reprocessamentos.
- **Modelagem documental:** sensores incorporados ao documento da máquina permitem leitura conjunta; chaves naturais e índices únicos sustentam upserts do catálogo.
- **Idempotência e qualidade:** reprocessar a mesma entrada deve ter efeito lógico controlado; escrita append-only e identificadores aleatórios, isoladamente, não garantem ausência de duplicatas.
- **Processamento distribuído e orquestração:** Spark executará transformações; Airflow coordenará dependências, execução e retentativas.
- **Streaming:** processamento contínuo exige regras para tempo de evento, atraso, duplicação e ordenação.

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
7. Publicar para OS contrato de custo e capacidade com SKU/máquina, unidade monetária, horizonte, versão e qualidade; estimar capacidade efetiva por produtividade, horas e eficiência e descontar a demanda regular prevista.
8. Implementar fonte externa simulada de demanda regular, excluindo a carteira em otimização para evitar dupla contagem; tratar déficits explicitamente. Não se exige forecasting próprio; XGBoost permanece opcional.
9. Implementar geração sintética reproduzível dos dados adicionais, com sementes e premissas registradas, preservando os três SKUs e máquinas.

Dependências e critérios de aceite detalhados no [roadmap](../roadmap.md).
