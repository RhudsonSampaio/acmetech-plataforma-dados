# Integração de Dados

## Objetivo

Consolidar telemetria industrial, catálogo operacional e custos diretos para produzir uma estimativa de custo por SKU, unidade fabril e recurso produtivo. As estimativas de custo e capacidade residual alimentarão a precificação conjunta de uma carteira de cotações, com rastreabilidade da origem e do período dos dados. A fundamentação está em [Modelagem e metodologia experimental](../modelagem-e-metodologia.md).

## Requisitos e entregas

| Marco | Escopo | Situação |
| --- | --- | --- |
| 24/11/2026 — Entrega 1 | Fundação: catálogo, armazenamento e ingestão Bronze | Entregue |
| 08/12/2026 — Entrega 2 | Spark, Silver, Gold, Airflow e dashboard | [Validada localmente](../entregas/entrega-2.md) |
| 17/12/2026 — Entrega 3 | Streaming, alertas, API externa e qualidade | Revisada (relatório, roteiro e tag `entrega-3`); apresentação e Canvas pendentes |

Preservar os dados brutos, aplicar regras de qualidade nas transformações, associar medições aos metadados operacionais e publicar custos com unidades e período de referência definidos. Kafka industrial e PTAX/BCB foram implementados na Entrega 3, com evidências próprias.

## Expansão industrial e comercial

A matriz atenderá resinas, polímeros e solventes; a Filial 01, resinas e polímeros; e a Filial 02, polímeros e solventes. Os três SKUs e M-01/M-02/M-03 permanecem preservados. A Entrega 2 associa as originais à matriz no catálogo industrial e acrescenta M-04/M-05 na Filial 01 e M-06/M-07 na Filial 02, com quatro sensores por recurso e parâmetros sintéticos explícitos. Produtividade, eficiência, tarifa, custos e capacidade deverão ser identificados por fábrica/recurso, com elegibilidade e roteiros fixos por SKU.

A geração proposta cobre 5.000 clientes, cinco segmentos e 36 meses, com perfis de 10 mil, 500 mil e 5 milhões de cotações. A ACME Corporation integra a base como cliente cativo intragrupo e Key Account, com fornecimento exclusivo e compromissos regulares separados da carteira; participação próxima de 20% do faturamento é hipótese experimental, sem ajuste obrigatório dos resultados. Calibrar frequências, quantidades e aceites com o parque industrial, separando réplicas de carga computacional da demanda econômica.

Essa evolução não altera o escopo da Entrega 1, os dados cadastrados ou as datas acadêmicas. O diagrama da Fundação continua documentando as três máquinas e a ingestão existentes.

## Conceitos teóricos

- **Lakehouse e padrão Medalhão:** Bronze preserva eventos brutos; Silver valida, deduplica e enriquece; Gold agrega indicadores e custos para consumo analítico.
- **Armazenamento colunar e particionamento:** Parquet organiza dados por colunas; partições de data delimitam leituras e reprocessamentos.
- **Modelagem documental:** sensores incorporados ao documento da máquina permitem leitura conjunta; chaves naturais e índices únicos sustentam upserts do catálogo.
- **Idempotência e qualidade:** reprocessar a mesma entrada deve ter efeito lógico controlado; escrita append-only e identificadores aleatórios, isoladamente, não garantem ausência de duplicatas.
- **Processamento distribuído e orquestração:** Spark executará transformações; Airflow coordenará dependências, execução e retentativas.
- **Streaming:** processamento contínuo exige regras para tempo de evento, atraso, duplicação e ordenação.

## Distribuição e portabilidade

Conforme o [ADR-003](../adr/003-portabilidade-e-implantacao-aws.md), o processamento analítico é centralizado. O simulador de ID3 identifica as três fábricas em um container; processos fisicamente independentes por fábrica não foram ensaiados. Kafka transporta telemetria com fábrica, máquina, origem, evento e tempo identificados, em tópicos industriais próprios; checkpoints e deduplicação lógica complementam a Bronze.

Executar Spark e Airflow em containers locais, com SeaweedFS como lakehouse e MongoDB como catálogo. Compose organiza os serviços; Kubernetes local com kind compõe os experimentos integrados. Preservar compatibilidade S3, configuração externa e persistência, validando restauração e reconciliação dos Parquets/metadados. AWS fica fora da versão acadêmica; portabilidade futura não exige outro armazenamento agora. A Fundação original permanece preservada; o perfil `id` acrescenta processamento industrial em lote, Spark/Airflow e portal. O perfil adicional `id3` implementa o streaming Kafka industrial.

Preservar a Entrega 2 em 08/12 e a Entrega 3 em 17/12. A meta interna de 06/12/2026 abrange a versão final integrada, incluindo Silver/Gold, Spark, Airflow, dashboard, streaming, alertas, API externa e qualidade. Manter o requisito de integração externa com tratamento de indisponibilidade e alternativa local reproduzível. Na evolução de streaming, medir atraso, duplicatas, continuidade entre fábricas e recuperação; integrar evidências ao Prometheus/Grafana quando disponíveis.

Centralizar execução de pipelines, testes e demonstrações no Makefile, adicionando alvos apenas após validação e descrevendo-os em `make help`. Preservar entregas intermediárias com documentação específica, testes, evidências e tags de commits validados. Após 06/12, concentrar o planejamento em submissões, apresentações, estudos e correções. A meta não declara conclusão dos itens pendentes.

## Evidência comercial disponível em SD

O gerador comercial e o pipeline de aceite offline já estão implementados na [primeira etapa de SD](../resultados/aceite-v1.md), com dados Parquet de desenvolvimento/experimental. O Checkpoint 2 também publica os Parquets no SeaweedFS por versão/perfil/instância, com manifesto e reconciliação de hashes, e mantém Kafka comercial separado da futura telemetria. [Reprodução e evidências](../entregas/checkpoint-2.md). Essa evidência de SD validou a elegibilidade comercial sem dimensionar filiais. A Entrega 2 posteriormente parametriza recursos e capacidade como hipóteses industriais sintéticas. A triagem sintética da matriz registra inclusive excedentes; os contratos de custo/capacidade, a telemetria por unidade e Silver/Gold estão implementados na evolução de ID, sem recalibrar o modelo comercial v1.

## Implementação da Entrega 2 preservada

- Fundação preservada: catálogo legado, três máquinas originais, custos e Parquets anteriores.
- [Cenário industrial](../../configs/industrial-v1.json): três fábricas, sete recursos, quatro sensores por máquina, produtividade, eficiência, horas, tarifas, custos, CIF e câmbio sintéticos.
- [Gerador industrial](../../industrial/gerar.py): telemetria, produção, horas e demanda regular em tabelas separadas, com sementes, IDs estáveis e taxas parametrizáveis.
- [Silver](../../industrial/silver.py): Spark 3.5.5, leitura S3A, enriquecimento MongoDB, validação, deduplicação, rejeitados e reconciliação.
- [Gold](../../industrial/gold.py): CPV, incremental, exposição cambial, energia integrada/estimada e capacidade nominal, efetiva, normal e residual, com [contratos versionados](../../contratos/gold-industrial-v1.schema.json).
- [DAG Airflow](../../infra/airflow/dags/industrial.py): Bronze, Silver, Gold e validação com dependências, logs, retentativas e reexecução idempotente.
- [Portal industrial](../../industrial/portal.py): dados Gold reais, filtros e links administrativos; não implementa recomendação de preços.

Na validação local, 23 testes industriais/Fundação e os 53 anteriores passaram. Silver reconciliou 690 amostras de telemetria em 649 aprovadas e 41 rejeitadas, além de 21 registros produtivos e sete previsões de demanda. Gold publicou sete custos e sete capacidades; a menor cobertura energética foi 82,2917%. Duas DAGs reais preservaram os 22 objetos do dataset e os 68 anteriores conferidos. A amostra manual de M-01 reconciliou custo e capacidade. [Reprodução, fórmulas, resultados e limitações](../entregas/entrega-2.md).

## Próximas etapas

1. Preservar a Entrega 2 validada e seus contratos; congelar versões antes dos experimentos de OS.
2. Calibrar demanda/carteiras e avaliar cenários de câmbio, custos e gargalos, distinguindo hipóteses sintéticas de capacidade real.
3. Avaliar, antes de OS, eventual versão comercial de aceite compatível com cliente cativo intragrupo, sem alterar o modelo v1 preservado.
4. Relatório final e roteiro revisados com as evidências da Entrega 3; o simulador único identifica cada fábrica, sem simular falha física independente por unidade.
5. Ensaiar a apresentação ao vivo, gravar o vídeo de contingência e realizar o envio no Canvas após conferência final.
6. Ampliar qualidade, atualidade, backup/restauração, observabilidade e experimentos de escalabilidade conforme os próximos marcos.

Dependências e critérios no [roadmap](../roadmap.md). A meta interna de 06/12/2026 e os prazos oficiais permanecem preservados.


## Integração validada com OS

A [etapa de OS](../entregas/otimizacao-de-sistemas.md) congela a Gold da Entrega 2 e reutiliza o modelo de aceite v1, sem retreinamento ou mudança dos contratos anteriores. O portal já recomenda preços com fábrica e recurso fixos, compara estratégias e informa inviabilidade e sobrecarga simulada. Compromissos regulares da ACME permanecem fora da carteira. A hipótese probabilística do aceite intragrupo é preservada explicitamente nesta versão, sem tornar toda nova cotação obrigatória. Artigo e revisão final de OS permanecem pendentes. Os prazos oficiais e a meta interna de 06/12 são mantidos.


## Compatibilidade com a entrega final de SD

A [entrega final de SD](../entregas/sd-final.md), validada em 13/12, executa inferência e lotes comerciais em kind isolado, com dados próprios e Prometheus/Grafana. O Compose de ID, o catálogo, os Parquets, a Gold e o portal permanecem preservados. As regressões industriais são executadas novamente sem reprocessar os lotes históricos. O monitoramento implementado cobre os serviços comerciais; não antecipa o streaming, a API externa ou os alertas de anomalias industriais previstos para 17/12.

## Entrega 3 — streaming, alertas e PTAX

O [fluxo implementado](../diagramas/entrega-3.svg) utiliza Spark Structured Streaming 3.5.5/Scala 2.12.18, conector Kafka 3.5.5 preparado no build, Kafka 3.9.0 e o catálogo industrial existente. Um simulador parametrizável produz sete eventos por rodada, com quatro medições por máquina. Tópicos de telemetria e alertas têm três partições, chave por máquina e retenção de sete dias; o tópico comercial permanece independente.

A Bronze guarda bytes originais, chave, partição, offset e horário de ingresso em Parquet por data. Schema, tipos, referências e temporalidade antecedem a Silver. Anomalia operacional é uma leitura estruturalmente válida: gera alerta antes de ser excluída das médias. MongoDB persiste deduplicação por evento/sensor, quarentena, alertas, qualidade e janelas; checkpoints e arquivos intermediários persistem fora do ciclo dos containers. A entrega é ao menos uma vez, com deduplicação lógica, sem transação distribuída entre Kafka, S3 e MongoDB.

A segunda consulta aplica janelas fixas de 60 s, watermark de 120 s e atualização incremental. Atrasos excessivos permanecem na Bronze/Silver e são descartados apenas da agregação pelo Spark. Eventos dentro da tolerância podem atualizar a janela. O gabarito não integra o evento nem o detector; os resultados do ensaio finito e os denominadores estão em [avaliação de alertas](../entregas/entrega-3/avaliacao-alertas.json).

A PTAX oficial fornece USD/BRL de venda, com separação de referência, publicação e consulta. A seleção respeita o corte industrial de 05/12/2026 00:00 UTC. Timeout de 5 s, três tentativas, backoff, limite local de uma requisição por segundo, `Retry-After` e cache persistente por data preservam o funcionamento em falhas. A fórmula cambial da Entrega 2 é reutilizada em dados complementares; nenhuma cotação nem custo sintético anterior é substituído.

[Resumo técnico e evidências atuais](../entregas/entrega-3/resumo.md). Os números da Entrega 2 acima são históricos; suas 41 rejeições não correspondem aos alertas de ID3. Relatório técnico e roteiro estão revisados e versionados na tag `entrega-3`; apresentação ao vivo, vídeo de contingência e envio ao Canvas permanecem pendentes.
