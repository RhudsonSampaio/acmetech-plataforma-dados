# Entrega 3 — Integração de Dados II

Responsável acadêmico: **Rhudson Douglas Mota Sampaio**, matrícula **860221**, PUC Minas. Prazo oficial: **17/12/2026**. Execuções em 15/12/2026, horário de São Paulo; timestamps das evidências em UTC, já em 16/12. A implementação de ID3 partiu de `9e71c0d599d72b3a412e6ca0da386819c2e24042`, foi consolidada em `9f110fa` e teve relatório, roteiro e documentação revisados para a tag `entrega-3`; apresentação ao vivo, vídeo de contingência e submissão no Canvas permanecem pendentes.

## Resumo e situação

A plataforma passa a consumir telemetria industrial real do Kafka com duas consultas Spark Structured Streaming: Bronze/Silver/alertas e agregações por janela. O simulador cobre três fábricas, sete máquinas e 28 sensores por rodada. A aba Monitoramento Industrial apresenta dados efetivamente processados. A API oficial PTAX enriquece custos complementares, preservando a Gold v1. Foram aprovados 44 testes de ID, integração real, retomada e reprodução da árvore modificada em ambiente isolado. Relatório acadêmico final e roteiro estão revisados e versionados na tag `entrega-3`; apresentação ao vivo, gravação do vídeo de contingência e submissão no Canvas permanecem pendentes.

| Critério do barema | Valor | Resultado atual | Evidências |
| --- | --- | --- | --- |
| Streaming industrial | 4 | Kafka/Spark reais, janelas, watermark, deduplicação e checkpoints validados | [streaming](streaming.json), [watermark](watermark.json), [28 grupos conferidos](janelas-conferidas.json) |
| Alertas de anomalias | 3 | Gabarito separado, ensaio finito e injeção ao vivo correlacionada | [avaliação](avaliacao-alertas.json), [evento/alerta](evento-alerta.json), [captura ao vivo](imagens/alerta-ao-vivo.png) |
| API externa | 3 | PTAX oficial, enriquecimento persistido, cache e falha controlada | [consulta real](ptax-real.json), [fallback](ptax-falha.json), [sem cache](ptax-sem-cache.json) |
| Qualidade dos dados | 3 | Tipos/schema/referências, quarentena, duplicatas, atraso e reconciliação validados | [qualidade](qualidade.json), [rejeitados](quarentena.json), [testes](junit-id3.xml) |
| Relatório técnico | 3 | PDF revisado para a Entrega 3, com nove páginas de conteúdo e um apêndice | [PDF](relatorio-tecnico-id.pdf), [fonte editável](relatorio/relatorio-tecnico-id.tex) e [regeneração](relatorio/README.md) |
| Demonstração | 3 | Roteiro preenchido e PDF de 3 páginas; apresentação e vídeo ainda não realizados | [roteiro editável](roteiro-demonstracao.md), [PDF](roteiro-demonstracao.pdf), [capturas](imagens/) |
| Reprodução e execução | 1 | Projeto limpo com a árvore modificada, testes e integração aprovados | [reprodução final](reproducao-limpa/reproducao.json), [DAG/reexecução](reproducao-limpa/batch-idempotencia.json) |

Os valores acima são os pesos do barema, não notas atribuídas. A implementação não equivale à submissão acadêmica.

## Arquitetura implementada e versões

![Fluxo implementado de ID3](../../diagramas/entrega-3.svg)

Fonte editável: [entrega-3.d2](../../diagramas/entrega-3.d2). Diagramas renderizados com D2 0.11.0/TALA e inspecionados visualmente. `make diagramas` regenera os cinco SVGs; Fundação e SD mantêm suas fontes e escopos históricos.

| Componente | Versão | Aplicação em ID |
| --- | --- | --- |
| Python | 3.11.11 | Gerador, regras, cliente PTAX, serviço e validações |
| Spark / Scala | 3.5.5 / 2.12.18 | Duas consultas Structured Streaming e batch existente |
| Conector Spark SQL Kafka | 3.5.5, artefato `_2.12` | JARs preparados no build e verificados por SHA-256 |
| Kafka / cliente Java / cliente Python | 3.9.0 / 3.4.1 / confluent-kafka 2.8.0 | Broker existente e clientes compatíveis com o conector |
| MongoDB / PyMongo | 7.0 / 4.11.1 | Catálogo, deduplicação, alertas, janelas, qualidade e gabarito |
| SeaweedFS | 3.79 | Bronze/Silver Parquet e custos complementares pela API S3 |
| Airflow / PostgreSQL | 2.10.5 / 16.8 | DAG adicional com cinco tarefas e execução manual |
| PyArrow / Pandas | 18.1.0 / 2.2.3 | Parquet com compressão Zstandard |
| FastAPI / HTTPX | 0.115.8 / 0.28.1 | Monitoramento interno, proxy no portal e PTAX |
| Docker Compose | Disponível localmente; configuração versionada | Perfil adicional `id3`, serviços e persistência locais |

O detector consulta o snapshot industrial do MongoDB: sensores incorporados às máquinas, indexados por `dataset_id` e `maquina_id`. O catálogo é conferido pelo publicador imutável existente. Os SKUs, recursos, produtividade, custos e limites vêm da Entrega 2; nenhuma capacidade foi inventada. O simulador é um container com identificação por fábrica, sem alegação de isolamento físico entre unidades.

## Decisões e semântica de entrega

- **Medalhão e Parquet:** reutilizar armazenamento e leitores existentes; Bronze preserva bytes originais em base64, chave, partição, offset e horário Kafka, incluindo inválidos, anomalias e duplicatas. A gravação é por data de ingresso UTC.
- **Tópicos separados:** `acmetech.industrial.telemetria.v1` e `acmetech.industrial.alertas.v1`, três partições, chave `maquina_id`, retenção de sete dias e criação explícita/idempotente. O tópico comercial permanece inalterado.
- **Ingresso real:** `message.timestamp.type=LogAppendTime` usa o relógio do broker. Não se usa o horário histórico/simulado do evento para calcular latência. [Configuração conferida](topico-telemetria.txt) e [amostra Bronze](bronze-amostra.json).
- **Janelas:** fixas de 60 s por tempo de evento, trigger inicial de 5 s, watermark de 120 s e saída `update`. A janela provisória aparece no primeiro processamento, sem esperar três minutos. Contagem, média e máximo são por fábrica/máquina/sensor; medidas fora da faixa não entram nos agregados, mas geram alerta antes desse filtro.
- **Dois fluxos Spark:** Kafka → `foreachBatch` com validação/persistência/alerta; arquivos Silver locais duráveis → agregação stateful. Evita encadear dois operadores stateful em modo `update`. Os intermediários são cópias operacionais dos dados publicados, não um novo motor de processamento.
- **Deduplicação:** identidade de transporte por tópico/partição/offset; identidade lógica por `evento_id`; alerta/leitura por evento/sensor. Mesmo ID com conteúdo divergente é rejeitado. Upserts e nomes determinísticos permitem retomada. Kafka/S3/MongoDB não compartilham transação: a garantia é **ao menos uma vez com deduplicação lógica**, não exactly-once. Uma falha entre envio Kafka e confirmação MongoDB pode republicar a mesma identidade de alerta no tópico.
- **Atrasos:** conservados na Bronze/Silver; o Spark descarta leituras que excedem o watermark apenas da agregação. O ensaio observou esse descarte nativo; a unidade de `numRowsDroppedByWatermark` é leitura por sensor. O contador de eventos atrasados é um subconjunto dos aceitos e compara o evento ao máximo de tempo do lote anterior.

## Contratos, arquivos e persistência

Evento: `evento_id`, `execucao_id`, `dataset_id`, `maquina_id`, `unidade_fabril_id`, `sku`, `origem`, `versao_esquema`, `timestamp_evento` UTC, `temp_c`, `vibracao_mms`, `pressao_bar` e `consumo_kw`. Tipos numéricos finitos, referências e chave Kafka são validados antes das regras físicas. `execucao_id` separa os ensaios; **`injected_anomaly` não integra o evento**.

| Destino | Conteúdo e identidade |
| --- | --- |
| `bronze/industrial/streaming/v1/ano=YYYY/mes=MM/dia=DD/` | Lotes Parquet brutos, nome derivado dos offsets |
| `silver/industrial/streaming/v1/lote=.../` | Leituras válidas por sensor, com faixa e indicação de desvio |
| `quarentena/industrial/streaming/v1/` | Registros rejeitados com conteúdo original e motivos |
| `gold/industrial/enriquecimento-ptax/v1/versao=.../` | Parquet de custos complementares e manifesto; não substitui Gold v1 |
| Banco `acmetech_id3` | `entregas`, `eventos`, `leituras`, `alertas`, `janelas`, `gabarito`, `estado`, `avaliacoes` |
| `artefatos/id3/estado/` | Checkpoints de ambas as consultas, Silver operacional e cache PTAX; fora do Git |

Arquivos centrais: [configuração](../../../configs/streaming-industrial-v1.json), [produtor](../../../industrial/id3/produtor.py), [qualidade](../../../industrial/id3/qualidade.py), [processamento](../../../industrial/id3/processamento.py), [consultas Spark](../../../industrial/id3/streaming.py), [PTAX](../../../industrial/id3/cambio.py), [serviço](../../../industrial/id3/servico.py), [Compose adicional](../../../infra/compose.id3.yaml), [DAG](../../../infra/airflow/dags/industrial_id3.py). O Dockerfile derivado preserva a imagem de ID2 como base; [JARs e hashes](../../../industrial/id3/jars.json) são versionados. A aba usa `monitoramento.js` e somente um novo proxy de consulta no portal.

## Batch, testes e reprodução limpa

`make batch-id3` executa `bronze → silver → gold → validar → ptax` e repete a DAG. Há duas retentativas com intervalo de 15 s; o schedule é manual. As quatro etapas industriais reutilizam integralmente a implementação de ID2. A PTAX publica apenas a saída complementar. A Gold continua com sete custos e sete capacidades, no mesmo contrato.

| Execução atual | Resultado medido |
| --- | --- |
| `make testar-id3` | 44 testes aprovados, zero falhas, 25.07 s |
| `make integrar-id3` principal | 84 eventos / 336 medições no ensaio finito; fluxo completo em 33.66 s |
| `make retomar-id3` | 15.71 s; IDs persistentes preservados; reentrega sem aumentar leituras/alertas lógicos |
| Conferência independente de janelas | 28 grupos: quantidade, média e máximo reconciliados com leituras persistidas |
| Reprodução final limpa | 178.68 s; projeto `acmetech-id3-limpo-20261215-233826`; encerrado com código 0 |
| Batch no ambiente limpo | Primeira DAG 40.76 s; reexecução 8.67 s; 22 objetos antes/depois |
| Testes no ambiente limpo | 44 aprovados; [JUnit independente](reproducao-limpa/junit-id3.xml) |
| Integração no ambiente limpo | 33.76 s; streaming, alertas, PTAX real, cache, qualidade e portal aprovados |

O ensaio limpo copia os fontes rastreados e novos da árvore modificada, exclui `.env` e bases ignoradas e usa `.env.example`. O diretório de evidências é inicialmente vazio, com bind independente. `hashes_fontes` registra os conteúdos exatos usados. As imagens base estavam disponíveis no daemon; os builds copiaram os fontes e os dados/volumes do projeto eram novos. Não é um clone do HEAD antigo apresentado como execução da implementação nova. SD e OS não foram inicializados nem revalidados nesse ensaio.

Falhas controladas: schema inválido, referência SKU/fábrica incoerente, reentrega, atraso excessivo, reinício de ID3, PTAX indisponível com/sem cache e resposta cambial inválida nos testes unitários. Os mocks de HTTP aparecem somente nos testes unitários de schema, indisponibilidade e `Retry-After`; [ptax-real.json](ptax-real.json) vem da API oficial. Uma tentativa real inicial identificou codificação incompatível dos parâmetros OData; a URL foi corrigida e as consultas posteriores tiveram sucesso.

## Avaliação dos alertas

Taxa contínua inicial: 5% dos **eventos** com desvio em um dos quatro sensores. Ensaio finito: taxa proposta de 25%, semente 20261217, 12 rodadas × 7 máquinas em rajada, com instante real de controle comum. Medições e IDs são reproduzíveis com mesma semente, ID de execução e índice; o relógio real varia no modo contínuo. Cada leitura tem gabarito separado, persistido antes da publicação. A avaliação aguarda o consumo completo e a atualização da janela.

| Medida | Ambiente principal | Ambiente limpo final |
| --- | --- | --- |
| Execução | `ensaio-4d3fe2656882` | `ensaio-ba3d551351cf` |
| Eventos / medições | 84 / 336 | 84 / 336 |
| VP / FP / FN / VN | 23 / 0 / 0 / 313 | 26 / 0 / 0 / 310 |
| Precisão / recall | 100% / 100% | 100% / 100% |
| Mediana / p95 (ms) | 3786.818 / 3818.660 | 3986.401 / 4043.242 |
| Denominador da latência | 23 alertas | 26 alertas |

Precisão = VP/(VP+FP); recall = VP/(VP+FN); p95 pelo posto mais próximo superior. Denominador zero é registrado como `null`, sem atribuir desempenho perfeito. Os resultados refletem desvios sintéticos por limite cadastral, não detecção generalizável a falhas industriais reais. IDs de execução diferentes alteram as amostras. O primeiro ensaio, anterior à configuração LogAppendTime, usou o horário real de envio do produtor e observou mediana de 9588 ms/p95 de 9884 ms. Os ensaios finais usam o ingresso no broker; as medições não constituem SLA.

## Qualidade por camada e reconciliação

Bronze preserva a entrada mesmo inválida. Silver valida schema, completude, números finitos, fuso, futuro excessivo, catálogo e chave por máquina; deduplica eventos e mantém medidas fora da faixa para emitir alertas. O subconjunto saudável alimenta as janelas. A Gold batch mantém suas validações e reconciliação anteriores; os novos custos só aceitam PTAX válida e publicada até o corte.

Snapshot principal: **1525 recebidos = 1512 aceitos + 8 rejeitados + 5 duplicados**. Os 4 eventos atrasados integram os aceitos. As 130 leituras anômalas são por sensor e abrangem várias execuções, não apenas o ensaio de 336 medições. Rejeição: 0.525%; duplicação: 0.328%. As contagens do painel continuam crescendo e podem superar as capturas congeladas.

No ambiente limpo: 260 = 257 + 2 + 1; 1 atrasado(s). A temperatura textual foi rejeitada; temperatura 211 °C foi aceita estruturalmente e gerou alerta por exceder 140 °C. As 41 rejeições históricas de ID2 não são alertas de ID3.

## PTAX: política temporal e efeito efetivo

Fonte oficial: Banco Central do Brasil, fechamento diário de venda USD/BRL. Consulta `CotacaoDolarPeriodo` com parâmetros OData, janela de busca de 30 dias e seleção da publicação mais recente **não posterior ao instante de decisão**. `dataHoraCotacao` é interpretada em America/Sao_Paulo e registrada em UTC; referência, publicação e consulta permanecem distintas.

Cotação real: **R$ 5.6934/US$**, referência **2026-12-04**, publicação **2026-12-04T16:09:23.814060+00:00**, consulta **2026-12-16T02:30:41.151782+00:00**, corte **2026-12-05T00:00:00+00:00**. O corte corresponde a 04/12 às 21h em São Paulo; a última publicação elegível é a da própria sexta-feira. A busca da última publicação também cobre fins de semana e feriados, sem calendário inventado.

Timeout de 5 s, até três tentativas em falhas transitórias, esperas exponenciais de 1 s e 2 s e limite local explícito de uma requisição por segundo, compartilhado por arquivo/bloqueio. Esse limite é uma escolha conservadora local, não uma quota publicada pelo BCB. `Retry-After` é respeitado; espera maior que 30 s interrompe novas tentativas e ativa fallback. Erros permanentes/schema inválido não são repetidos. O cache é por data/publicação, persistente e só reutilizado se válido para o corte. `cache_fallback` indica origem e data; sem cache a saída é `indisponivel`, sem cotação fictícia. O pipeline continua consumindo eventos durante o ensaio de falha.

Reutiliza-se `industrial.economia.calcular_recurso`: material base × [(1 − fração importada) + fração importada × PTAX / câmbio base]. A diferença do material é adicionada ao CPV e ao incremental já calculados, mantendo energia, MOD, CIF e capacidade. Para M-01: **R$ 12.5488000/un → R$ 12.9158896/un**, diferença **R$ 0.3670896/un**. O manifesto registra origem Gold, hash, consulta e publicação do novo artefato.

Esse é um **recálculo retrospectivo publicado agora**, complementar ao cenário sintético. Não se afirma que o novo dataset estivesse disponível no corte histórico, e ele não alimenta nem substitui os snapshots usados em OS. [Manifesto e custos efetivamente persistidos](ptax-real.json).

## Evidências visuais e demonstração

- [Monitoramento com qualidade](imagens/monitoramento.png), [janelas](imagens/janelas.png), [alerta correlacionado ao vivo](imagens/alerta-ao-vivo.png) e [tema do sistema escuro](imagens/monitoramento-escuro.png).
- [Mensagens reais no Kafka](imagens/kafka.png), [DAG com cinco tarefas em sucesso](imagens/dag-airflow.png) e [diagrama renderizado](imagens/diagrama.png).
- [Roteiro de 12 passos](roteiro-demonstracao.md), [PDF de 3 páginas](roteiro-demonstracao.pdf) e [HTML editável](roteiro-demonstracao.html).
- [Logs curtos](logs-curtos.txt), [amostra da Bronze](bronze-amostra.json), [evento e alerta](evento-alerta.json), [quarentena](quarentena.json) e [retomada](retomada.json).

Capturas vieram do Chrome sobre serviços reais. `capturas.json` registra o ID da injeção e a conferência de sua presença no portal. A apresentação ao professor e o vídeo de contingência não foram realizados.

## Recursos, incidente e limitações

Host observado: 12 CPUs lógicas, aproximadamente 31 GiB de RAM; coexistência com a plataforma anterior. Streaming limitado a 2 CPUs/2304 MiB, simulador a 0,5 CPU/256 MiB. O ensaio limpo usa portas e persistência independentes. Não há serviços de nuvem. Broker único, MongoDB único, estado local e host único limitam disponibilidade; perda de checkpoint/MongoDB exige recuperação planejada, não apagar diretórios.

Uma repetição do ensaio encontrou ENOSPC em `/home`: SeaweedFS 3.79 reservou cerca de 1 GiB após EOF por arquivo `.dat` em dois projetos temporários. Ambos foram parados; liberar somente essa reserva, mantendo tamanho lógico e SHA-256, recuperou **28 GiB**. Não houve exclusão de arquivos/volumes. [Incidente](incidente-disco.json) e [conferência dos hashes](reserva-disco.json). O teste agora exige 18 GiB livres e sempre para o projeto temporário antes de liberar suas reservas após EOF; o resultado final foi aprovado e os dados permaneceram preservados. Nenhum armazenamento original recebeu esse ajuste.

A coleta via `foreachBatch` usa o driver e está limitada a 1000 eventos por microlote. Não houve ensaio de grande escala industrial, falha física independente de fábrica ou garantia de latência máxima. As coleções de deduplicação crescem com o histórico; não foi implantada política de expurgo. O cache depende do disco local. A consulta real depende da rede, mas a indisponibilidade não interrompe o processamento industrial. O formulário de precificação e a auditoria matemática não receberam testes ou alterações de lógica nesta etapa.

## Contribuição e uso de IA

Responsável acadêmico: Rhudson Douglas Mota Sampaio. Implementação, execução dos comandos, testes e documentação desta etapa tiveram assistência do Codex/OpenAI. A revisão científica, a seleção do conteúdo do relatório e a submissão cabem ao autor. Não se atribuem ao autor apresentações, gravações ou revisões ainda não realizadas.

Foram conferidos por SHA-256 **164 arquivos protegidos** de SD, comercial/modelo, OS, contratos e evidências anteriores; todos permaneceram iguais. HEAD e tags também permaneceram iguais. [Preservação](preservacao.json). Nenhum modelo foi retreinado e nenhuma suíte de SD/OS foi executada.

## Reprodução e comandos

Preparação no Terminal 1, antes da apresentação:

```bash
cp -n .env.example .env
make subir-id3
make testar-id3
make batch-id3
make integrar-id3
make interfaces
```

Terminal 2, com `http://localhost:8083/#monitoramento` aberto:

```bash
make anomalia-id3
make atualizar-cambio-id3
make falha-api-id3
make qualidade-id3
make demo-id3
```

Ensaios adicionais: `make retomar-id3`, `make reproduzir-id3`; conferência de janelas encerradas: `docker compose -f docker-compose.yml -f infra/compose.id3.yaml --profile id --profile id3 run --rm --no-deps streaming-id3 python -m industrial.id3.conferir_janelas`. `make parar-id3` encerra só simulador/streaming, preservando persistência. `make diagramas D2=/caminho/d2` regenera os diagramas. [Operação detalhada](../../runbook.md).

## Referências oficiais para o relatório

- [Spark 3.5.5: Structured Streaming](https://archive.apache.org/dist/spark/docs/3.5.5/structured-streaming-programming-guide.html): janelas, watermark, checkpoints, `foreachBatch` e limites de encadeamento stateful.
- [Spark 3.5.5: Kafka integration](https://spark.apache.org/docs/3.5.5/structured-streaming-kafka-integration.html): conector e compatibilidade Scala/Kafka.
- [Apache Kafka 3.9: configurações de tópico](https://kafka.apache.org/39/generated/topic_config.html): partições, retenção e `message.timestamp.type`.
- [Banco Central: cotações diárias PTAX](https://dadosabertos.bcb.gov.br/dataset/dolar-americano-usd-todos-os-boletins-diarios) e [documentação OData](https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/documentacao): fonte, fechamento e campos de cotação.
- Documentos do professor consultados: enunciado, barema, modelo do relatório e roteiro de demonstração, disponíveis nos arquivos locais fornecidos. O relatório final deve conter as dez seções exigidas e apêndice de comandos; este resumo é seu suporte técnico.
