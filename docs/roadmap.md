# Roadmap Interdisciplinar AcmeTech

## Escopo e situação

Estado documental de referência: 13/12/2026. Os marcos de 21/11 e 24/11 foram informados como entregues. O código disponível implementa a Fundação, a Entrega 2 de ID e os serviços do Checkpoint 2 de SD, além do gerador/modelo comercial, da implementação técnica de OS e da entrega final de SD em kind; a entrega do Checkpoint 1 de SD não comprova a presença de serviços de SD neste repositório. Itens desmarcados representam trabalho pendente ou validação ainda não demonstrada.

## Evolução conceitual da modelagem

Referência: [Modelagem e metodologia experimental](modelagem-e-metodologia.md). O escopo evolui para precificação simultânea de uma carteira, com custo incremental, probabilidade de aceite e capacidade residual por fábrica/recurso. O cronograma acadêmico permanece inalterado.

- [x] Consolidar fundamentação preliminar, notação, hipóteses e protocolo experimental em documento próprio.
- [x] Documentar CPV versus custo incremental, CIF pela capacidade normal, exposição cambial e capacidade em expectativa.
- [ ] Validar premissas de custo, base da margem sobre receita, horizonte e unidades com as três disciplinas.
- [x] Implementar geração comercial reproduzível, com sementes, configuração e separação temporal registradas; telemetria industrial parametrizável também foi validada na Entrega 2.
- [x] Implementar fonte externa simulada de demanda regular, excluindo as cotações em otimização; forecasting próprio não é requisito e XGBoost permanece opcional.
- [x] Consolidar CPV e custo incremental separadamente, com cenários cambiais e classificação de evitabilidade.
- [x] Calcular capacidade nominal, efetiva e residual por fábrica/recurso; manter capacidade normal como referência do rateio e reportar déficits.
- [x] Treinar e avaliar regressão logística multivariada offline, verificar sensibilidade negativa ao preço e prevenir vazamento temporal; serviço de inferência validado no Checkpoint 2.
- [x] Implementar formulação não linear, gradiente com penalidades e SA; verificar viabilidade e referências SLSQP/grade sem declarar ótimo global.
- [ ] Executar comparação de markup fixo, otimização individual e conjunta em cenários de capacidade, câmbio e incerteza da demanda.

**Entregas previstas:** geradores e contratos versionados; base de custos e capacidade; modelo probabilístico avaliado; solver justificado; relatório experimental e artigo. A documentação conceitual não altera o status de implementação dos componentes ou diagramas.

**Critérios de validação:** reproduzir as entradas por configuração e semente; reconciliar custos com cálculo manual; verificar demanda sem dupla contagem, unidades e déficits; medir log loss, Brier Score, ROC-AUC e calibração; conferir margens, limites e capacidade nas soluções; medir contribuição, utilização, tempo e sensibilidade; estimar sobrecarga simulada sem apresentá-la como garantia de atendimento. Resultados comerciais offline estão em [aceite-v1](resultados/aceite-v1.md); as evidências de OS e infraestrutura estão nas respectivas entregas.

## Evolução da Fundação e do cenário comercial

Esta evolução não amplia retroativamente a Entrega 1: o catálogo, as três máquinas originais, os três SKUs e o diagrama da Fundação permanecem como entregues. A associação à matriz e os recursos sintéticos das filiais foram implementados em snapshots industriais separados na Entrega 2. Isso não demonstra infraestrutura física ou capacidade industrial real. Nenhuma data ou tag acadêmica é alterada.

| Unidade fabril | Produtos elegíveis |
| --- | --- |
| Matriz | Resinas (SKU-100), polímeros (SKU-200) e solventes (SKU-300) |
| Filial 01 | Resinas (SKU-100) e polímeros (SKU-200) |
| Filial 02 | Polímeros (SKU-200) e solventes (SKU-300) |

- [x] Documentar fábricas, atendimento previamente fixado, precificação centralizada e perfis do gerador como hipóteses propostas.
- [x] Parametrizar novos recursos sem substituir os três SKUs ou M-01/M-02/M-03; validar elegibilidade e roteiro por fábrica.
- [x] Parametrizar produtividade, eficiência, horas, tarifas e custos por unidade/recurso; calcular CPV e custo incremental com bases de rateio próprias.
- [x] Calcular carga regular e capacidade residual por fábrica/recurso, em unidades compatíveis ou horas, sem compensação automática entre unidades.
- [x] Implementar base de 5.000 clientes, cinco segmentos e 36 meses, com ACME como Key Account e hipótese aproximada de 20% da receita; valores observados reportados sem imposição.
- [x] Parametrizar os perfis de 10 mil, 500 mil e 5 milhões, com configuração e sementes versionadas; executar apenas desenvolvimento e experimental nesta etapa.
- [ ] Calibrar quantidades, frequência e aceite à capacidade de cada período; identificar réplicas de teste para não somar carga computacional à demanda industrial.
- [x] Congelar fábrica e roteiro antes do solver; manter somente preços como decisão, sem escolha conjunta fábrica-preço.
- [ ] Executar cenários de diferenças de custos fabris, gargalos e concentração comercial; registrar a participação realizada da ACME sem impor o valor de 20%.

**Dependências:** contratos por fábrica/recurso, parque industrial configurado, custos/tempos técnicos e gerador comercial reproduzível. **Entregas:** configuração e mapeamento de atendimento, bases rastreáveis, diagrama integrado atualizado e relatórios econômicos e computacionais separados.

**Critérios de validação:** preservar identificadores originais; rejeitar atribuição de SKU a fábrica inelegível; reproduzir custos e cargas por recurso; diagnosticar déficit local mesmo com ociosidade em outra unidade; verificar atendimento fixo e restrições de preço; avaliar receita/concentração, calibração por segmento/Key Account, vazão, memória e tempo por perfil. Instâncias com mesmo histórico econômico não podem acumular demanda de réplicas computacionais. Geração e avaliação comercial offline e expansão industrial sintética estão validadas; as carteiras de OS foram dimensionadas ao horizonte publicado; calibração empresarial e cenários adicionais de concentração permanecem pendentes.

## Estratégia de desenvolvimento e entregas acadêmicas

**Prazo interno pretendido: 06/12/2026 (domingo)** para concluir a versão final integrada de ID, SD e OS, incluindo todos os requisitos funcionais, científicos e tecnológicos, experimentos e artigo científico. A meta não se limita a um MVP e não antecipa o status de conclusão. Os prazos oficiais e as etapas intermediárias continuam válidos.

| Tipo de prazo | Data | Marco |
| --- | --- | --- |
| Oficial — SD | 04/12/2026 | Checkpoint 2 |
| Interno — integração | 06/12/2026 | Versão final integrada das três disciplinas |
| Oficial — OS | 06/12/2026 | Trabalho final e artigo científico |
| Oficial — ID | 08/12/2026 | Entrega 2 |
| Oficial — SD | 14/12/2026 | Entrega final |
| Oficial — ID | 17/12/2026 | Entrega 3 |

- [ ] Concluir e validar cada etapa intermediária com documentação específica, comandos, testes e evidências de execução.
- [ ] Preservar cada entrega em tag acadêmica vinculada ao commit validado, sem mover tags anteriores ou incluir trabalho ainda não validado no escopo declarado.
- [ ] Validar até 06/12 o fluxo completo de dados, inferência, otimização e interface, incluindo Kubernetes/HPA, segurança, observabilidade, experimentos científicos e artigo de OS.
- [ ] Registrar na documentação de cada marco as versões, resultados, limitações e pendências efetivamente observadas.
- [ ] Após domingo, concentrar o planejamento nas submissões, apresentações, estudos e eventuais correções, preservando os marcos oficiais.

O planejamento não altera entregas históricas e não comprova que a meta integrada foi cumprida. Se houver pendência em 06/12, registrá-la explicitamente, sem reduzir o escopo ou marcar requisitos como concluídos.

## Arquitetura distribuída, portabilidade e implantação local

Diretriz definitiva: [ADR-003](adr/003-portabilidade-e-implantacao-aws.md). O [diagrama de implantação](diagramas/implantacao.svg) distingue Fundação, serviços comerciais de SD e pipeline/portal industrial existentes dos componentes locais pendentes. Não se exige host físico por fábrica. AWS e outras infraestruturas externas ficam fora desta versão acadêmica; a portabilidade futura é preservada.

- [x] Documentar produtores independentes, centralização analítica/comercial e execução integralmente local.
- [x] Registrar componentes, persistência, portabilidade e critérios de validação no ADR e no diagrama.
- [ ] Implementar produtores IoT por unidade, com identificação de fábrica, máquina, origem e evento; preservar o cadastro original.
- [x] Implementar Kafka/KRaft local para lotes comerciais, com contratos, correlação, confirmação após persistência, reentrega e recuperação validados no Checkpoint 2.
- [x] Implementar tópicos e contrato próprios de telemetria industrial em ID3; Kafka comercial permanece separado.
- [ ] Containerizar os serviços restantes e versionar dependências/imagens; externalizar configuração e credenciais, sem segredos no código.
- [x] Publicar e reconciliar Parquet/manifestos comerciais e industriais no SeaweedFS, usando API S3, com versões independentes e Silver/Gold industriais validadas. A portabilidade fora do ambiente atual não foi ensaiada.
- [ ] Definir volumes, offsets, backups, restauração e retenção; verificar idempotência após falhas.
- [x] Implantar SD em kind com HPA, dados isolados, limites de recursos e topologia registrada na entrega final.
- [ ] Completar ensaios com produtores IoT por fábrica; carga, latência e recuperação de consumidores/pods/broker comerciais foram validadas em SD.
- [x] Implementar Prometheus/Grafana para SD, com métricas e logs correlacionados; monitoramento industrial adicional pertence à Entrega 3.
- [ ] Validar procedimentos locais reproduzíveis de implantação, restauração, rollback e encerramento, com controle de recursos e segurança.
- [ ] Validar armazenamento, pipelines, inferência, otimização e interface web de precificação via localhost.

**Dependências:** serviços funcionais, contratos estáveis, persistência, ambiente local dimensionado e controles de acesso. Compose mantém a operação local; kind cobre os requisitos de replicação, HPA e recuperação. A retirada da AWS não remove nenhum requisito acadêmico.

**Critérios de validação:** reproduzir uma cotação de ponta a ponta, reconciliar versões/dados após restauração e medir latência, vazão, lag, perdas/duplicatas e recuperação por fábrica. Demonstrar continuidade dos demais produtores em falha isolada e registrar consumo local de CPU/memória/disco. Distinguir falhas lógicas em kind de falha física do host. Limitação de recursos exige registrar o ensaio não realizado, sem declará-lo entregue.

## Gerenciamento centralizado pelo Makefile

`make help` é o catálogo dos comandos efetivamente disponíveis. Os alvos abaixo não implicam que a plataforma completa já exista.

| Operação disponível | Comando | Condição |
| --- | --- | --- |
| Construir e subir Fundação e SD | `make subir` | Docker Compose e `.env` preparados |
| Encerrar preservando volumes | `make parar` | Docker Compose disponível |
| Reset com exclusão de volumes | `make derrubar` | Exportar previamente dados/evidências necessários |
| Logs e interfaces configuradas | `make logs`, `make interfaces` | Logs exigem serviços em execução; interfaces apenas lista URLs |
| Inspecionar e reexecutar Bronze | `make inspecionar`, `make pipeline-bronze` | Fundação saudável e catálogo carregado; reexecução gera novos eventos |
| Gerar dados comerciais | `make gerar-comercial` | Ambiente Python de SD e diretório de saída novo |
| Treinar e avaliar modelo | `make treinar-comercial` | Dados gerados; avaliação e baseline fazem parte do treinamento |
| Testes da Fundação / suíte local | `make testar`, `make testar-comercial` | Container da Fundação / ambiente Python de SD |
| Testes de SD e integração real | `make testar-sd`, `make integrar-sd` | Imagem SD construída; integração exige serviços saudáveis |
| Demonstração e falhas de SD | `make demo-sd`, `make validar-falhas-sd` | Falhas exigem ambiente Python de SD no host e sessão exclusiva |
| Publicação comercial no lakehouse | `make publicar-comercial` | Base local gerada e SeaweedFS saudável |
| Spark, Airflow e portal industrial | `make subir-id`, `make pipeline-id`, `make testar-id`, `make integrar-id`, `make demo-id` | Perfil `id`; DAG real, Gold e dados sintéticos versionados |
| SD isolado em Kubernetes | `make subir-k8s`, `make status-k8s`, `make parar-k8s` | Ferramentas, espaço Docker e RAM verificados; dados próprios |
| Segurança, carga e recuperação no kind | `make validar-sd-final`, `make carga-sd-final`, `make falhas-sd-final` | Cluster saudável; executar os ensaios separadamente |
| Observabilidade SD | `make interfaces-k8s`, `make logs-k8s` | Credenciais locais e serviços kind iniciados |
| Regressões preservando evidências antigas | `make testar-sd-final`, `make regredir-compose-sd-final` | Compose saudável; JUnits e integração em pasta própria |
| Regenerar SVGs | `make diagramas` | D2 0.9+ com TALA |

Evolução dos comandos, sem criar alvos fictícios:

- [x] Adicionar execução de Spark/Silver/Gold e DAGs somente após pipelines e reexecução validados.
- [x] Adicionar execução da otimização após solver e verificações de viabilidade disponíveis.
- [x] Adicionar implantação, consulta e parada kind preservando volumes, com manifestos e testes da entrega final.
- [x] Adicionar operação de Prometheus/Grafana e interfaces da entrega final de SD.
- [x] Disponibilizar demonstração e integração real do Checkpoint 2 de SD, com evidências de latência, equivalência de probabilidades, reentrega, falhas e interfaces.
- [x] Adicionar demonstrações de ID e OS após validação dos respectivos requisitos.
- [ ] Concluir demonstração final com os requisitos pendentes de SD/ID.

**Critério de inclusão:** alvo executa funcionalidade existente, documenta pré-requisitos, propaga falhas e aparece em `make help`. Validar os comandos do roteiro de cada entrega e guardar resultados junto à documentação do marco.

## Cronograma e dependências

| Data | Disciplina e entrega | Dependências | Evidência de conclusão |
| --- | --- | --- | --- |
| 21/11/2026 | SD — Checkpoint 1, entregue | Escopo acadêmico do checkpoint | Entrega informada; artefatos não identificados no repositório |
| 24/11/2026 | ID — Entrega 1, entregue | Docker Compose, MongoDB, SeaweedFS | Catálogo, ingestão Bronze, teste do simulador, ADRs e runbook presentes |
| 04/12/2026 | SD — Checkpoint 2 | Contrato de inferência, modelo e infraestrutura de mensageria | Compose, gateway, inferência síncrona e lote assíncrono via Kafka demonstrados |
| 06/12/2026 | OS — Trabalho final e artigo científico | Custo de ID, probabilidade de SD e restrições acordadas | Modelagem, implementação, experimentos e artigo científico |
| 08/12/2026 | ID — Entrega 2 | Fundação, regras de qualidade e cálculo de custos | Spark, Silver, Gold, Airflow e dashboard validados |
| 14/12/2026 | SD — Entrega final | Checkpoint 2 e métricas de carga | Kubernetes, HPA, resiliência, segurança e observabilidade demonstrados |
| 17/12/2026 | ID — Entrega 3 | Entrega 2, fonte de streaming e API externa definida | Streaming, alertas, integração externa e qualidade validados |

## Fundação — ID, Entrega 1

A reprodução histórica mantém o simulador legado. Idempotência e taxa de anomalias foram resolvidas para o novo protocolo Bronze industrial da Entrega 2, em namespace separado; não se atribui essa propriedade retroativamente aos lotes aleatórios anteriores.

- [x] Disponibilizar MongoDB, SeaweedFS, ingestão e interfaces de inspeção no Compose.
- [x] Implementar catálogo de 3 máquinas, 4 sensores por máquina e 3 SKUs com índices e upserts.
- [x] Gerar eventos e gravar Parquet na Bronze com partições de data e metadados de rastreabilidade.
- [x] Disponibilizar teste de quantidade e campos do simulador, ADRs e instruções de execução.
- [ ] Validar a idempotência da Bronze: definir identidade de evento/lote e reproduzir o mesmo lote, inclusive após falha, verificando ausência de duplicação lógica ou tratamento explícito das duplicatas.
- [ ] Parametrizar a taxa de anomalias, atualmente fixa em `0.05`, e validar limites, padrão e cenários reproduzíveis com taxas 0 e 1.

**Critério de validação:** executar os comandos do [runbook](runbook.md), inspecionar catálogo e Parquet e registrar resultados. O teste atual não cobre reprocessamento Bronze, integração com armazenamento nem parametrização de anomalias. Upsert do catálogo e geração de novos lotes não substituem a validação de idempotência.

## SD — Checkpoint 2, 04/12

**Validado localmente em 04/12/2026.** [Entrega e reprodução](entregas/checkpoint-2.md), [integração real](entregas/integracao-sd.json) e [falhas](entregas/falhas-sd.json). A evidência comercial anterior permanece em [aceite-v1](resultados/aceite-v1.md), sem retreinamento. O perfil de 5 milhões não foi executado.

- [x] Implementar contrato Python/HTTP e servir o pipeline experimental com verificação de integridade/metadados/dependências.
- [x] Disponibilizar Compose com gateway FastAPI, inferência independente, Kafka/KRaft e consumidor de lotes.
- [x] Expor inferência síncrona, Swagger local, health checks, validação de fábrica/atributos e tratamento de timeout/indisponibilidade.
- [x] Implementar submissão/consulta de lotes e persistir estados/resultados no MongoDB, com correlação e outbox.
- [x] Validar reentrega real Kafka sem duplicação lógica e confirmação posterior à persistência.
- [x] Medir latência síncrona e tempo do lote, equivalência de probabilidades e retomada de inferência/consumidor/Kafka/MongoDB.
- [x] Preservar interfaces da Fundação e acrescentar Kafka UI; validar resposta HTTP das interfaces administrativas.
- [x] Publicar os Parquets comerciais de 10 mil/500 mil cotações com manifesto, versão e instâncias independentes no SeaweedFS.
- [x] Disponibilizar comandos Make e documentação específica com evidências reais.

**Dependências atendidas:** pipeline experimental versionado, contrato comercial, MongoDB, Kafka e serviço de inferência. **Limites:** broker único, um host, dados sintéticos, sem alta disponibilidade física; a expansão industrial não está validada. A tag `checkpoint-2` identifica o commit desta entrega após validação; publicação depende do acesso ao GitHub. Não modifica `entrega-1`.

**Critérios de validação:** executar `make testar`, `make testar-sd`, `make integrar-sd`, `make demo-sd` e o roteiro separado de falhas, guardando JSONs e configuração utilizada. Kubernetes/HPA, segurança ampliada e observabilidade são registrados separadamente na entrega final, sem alterar o escopo deste checkpoint.

## ID — Entrega 2, 08/12

**Validada localmente em 04/12/2026.** [Reprodução e contratos](entregas/entrega-2.md), [integração real](entregas/entrega-2/integracao-id.json), [testes](entregas/entrega-2/junit-id.xml) e [ADR-004](adr/004-pipeline-industrial-e-contratos-gold.md). Foram aprovados 23 testes industriais/Fundação e os 53 testes anteriores. A DAG e sua reexecução preservaram os 22 objetos do dataset e os 68 objetos anteriores conferidos.

- [x] Processar Bronze com Spark e produzir Silver com tipagem, deduplicação, validação e enriquecimento cadastral.
- [x] Produzir Gold com indicadores, CPV por SKU (material, MOD, energia e CIF pela capacidade normal) e custo incremental separado, incluindo exposição cambial.
- [x] Orquestrar ingestão e transformações no Airflow com dependências e retentativas.
- [x] Disponibilizar dashboard de indicadores e custos.

**Dependências atendidas:** Fundação operacional, catálogo industrial versionado, regras de qualidade, produção registrada e integração energética com cobertura explícita. O catálogo legado e as tags anteriores permanecem preservados; a nova nomenclatura `entrega-2` segue o marco `entrega-1` de ID.

**Critérios verificados:** 690 amostras de telemetria = 649 aprovadas + 41 rejeitadas; 21 registros produtivos e sete de demanda aprovados; sete custos e sete capacidades Gold; cálculo manual independente de M-01; duas execuções Airflow concluídas; filtros do portal e leitura Gold conferidos no navegador. A menor cobertura energética foi 82,2917%.

**Pendências reais:** calibrar o gerador comercial à nova capacidade antes de OS; avaliar versão posterior do aceite intragrupo; executar experimentos econômicos e cenários ampliados. Dados e capacidades continuam sintéticos, sem comprovação industrial real. Streaming definitivo, API externa, Kubernetes, solver e observabilidade final não integram esta entrega.

## SD — Entrega final, 14/12

**Validada localmente em 13/12/2026.** [Entrega, comandos e limitações](entregas/sd-final.md), [ADR-006](adr/006-kubernetes-local-seguranca-e-observabilidade.md) e [evidências](entregas/sd-final/).

- [x] Disponibilizar implantação Kubernetes local com kind e configuração dos serviços, isolada do Compose.
- [x] Configurar HPA com métricas, requests/limits e demonstrar aumento e redução sob carga HTTP real.
- [x] Validar resiliência para interrupção de consumidor, inferência e Kafka, recriação de pods e persistência do MongoDB.
- [x] Implementar token nos endpoints comerciais, TLS local, controle de hosts/corpo/taxa, SASL/ACLs, NetworkPolicies e gestão de credenciais.
- [x] Disponibilizar Prometheus, dashboard Grafana, logs JSON, métricas e correlação HTTP/outbox/Kafka/consumidor.
- [x] Executar regressões SD/ID/OS, integração do Compose e inspeção do portal com auditoria matemática.

**Dependências atendidas:** Checkpoint 2 preservado, Metrics Server, rede Calico e topologia com um control-plane e dois workers. Cada revisão mantém réplicas distribuídas nos workers; o HPA atua somente na inferência. Os dados e credenciais de SD no kind são próprios.

**Critérios de validação:** `make testar-sd-final`, `make regredir-compose-sd-final`, `make validar-sd-final`, `make carga-sd-final` e `make falhas-sd-final`. Registrar tempos, códigos HTTP, réplicas, offsets e hashes. Resultados não constituem SLA ou tolerância à perda de host físico.

**Limites:** um computador, MongoDB/broker únicos e certificado autoassinado. O ensaio consolidado observou uma resposta 503 em 35.663 chamadas; a causa exata permanece em acompanhamento, sem declaração de SLA. O incidente de espaço na partição Docker interrompeu um ensaio; a recuperação e a prevenção estão documentadas. Nenhum volume ou tag anterior foi excluído. O streaming industrial foi implementado posteriormente em ID3; essa evidência de SD permanece histórica.

## ID — Entrega 3, 17/12

Implementação validada em 15/12/2026 (horário de São Paulo), com [evidências próprias](entregas/entrega-3/resumo.md). O prazo oficial de 17/12 e a meta interna histórica de 06/12 permanecem registrados, sem declarar que a meta anterior foi cumprida.

- [x] Consumir telemetria real de Kafka com Spark Structured Streaming e preservar Bronze particionada.
- [x] Produzir janelas de um minuto, watermark de dois minutos, checkpoints e deduplicação lógica.
- [x] Emitir alertas por sensor, com gabarito separado, injeção ao vivo e avaliação finita.
- [x] Consultar PTAX oficial, respeitar o corte temporal, persistir custos complementares e tratar falhas/cache.
- [x] Validar schema, tipos, completude, referências, duplicatas, atrasos e reconciliação; registrar quarentena.
- [x] Acrescentar Monitoramento Industrial ao portal, sem redesenhar as demais abas.
- [x] Executar testes de ID, integração, retomada, DAG idempotente e reprodução da árvore modificada em projeto limpo.
- [x] Preparar métricas, capturas reais, diagrama editável e roteiro em Markdown/PDF.
- [ ] Finalizar e revisar o relatório acadêmico de 6–10 páginas, com declaração de uso de IA e evidências.
- [ ] Ensaiar/apresentar os 12 passos, gravar contingência e conferir os PDFs finais.
- [ ] Após revisão, incluir PDFs finais, versionar, criar `entrega-3` e submeter no Canvas.

**Dependências:** Entrega 2 e configuração industrial preservadas; Kafka, MongoDB, SeaweedFS, Spark, Airflow e portal locais. Tópicos e resultados industriais independem dos comerciais. A reprodução limpa não executa nem revalida SD/OS.

**Critérios comprovados:** janelas com contagem/média/máximo conferidos; atraso descartado pelo watermark nativo; duplicata e reinício sem alerta lógico adicional; VP/FP/FN/TN e latências reais; PTAX real e fallback com/sem cache; registro inválido em quarentena; DAG repetida sem alteração de objetos. Relatório final e apresentação não são declarados concluídos pela implementação.

## OS: trabalho final e artigo científico, 06/12

Implementação e experimentos técnicos validados em cenário sintético. [Reprodução e evidências](entregas/otimizacao-de-sistemas.md), [substrato do artigo](artigo-os/substrato.md), [resultados](resultados/os-v1/) e [ADR-005](adr/005-otimizacao-comercial-com-penalidades.md). Artigo definitivo e revisão de submissão permanecem pendentes; não foi criada tag final de OS.

- [x] Validar preços como únicas decisões, CPV no piso de margem sobre receita e custo incremental no objetivo.
- [x] Implementar programação não linear por gradiente com penalidades e SA comparativo, com parâmetros e critérios de parada registrados.
- [x] Validar probabilidades contra pipeline/inferência e gradientes por diferenças finitas.
- [x] Integrar contratos Gold congelados e modelo v1 preservado ao portal local.
- [x] Tratar custo indisponível, horizonte incompatível, piso acima do teto, déficit e inviabilidade produtiva.
- [x] Comparar markup, individual e conjunta; manter referência comercial viável e identificar violações originais.
- [x] Executar 30 carteiras pareadas em cada cenário, SLSQP, grade pequena e simulação de aceites com números aleatórios comuns.
- [x] Produzir tabelas CSV/LaTeX, quatro figuras PDF/SVG e substrato técnico para o artigo.
- [x] Separar Indústria, Precificação e Laboratório; pesquisar clientes, simular preços e editar carteiras com atendimento fixo.
- [x] Validar instrumentação opcional, equivalência numérica, reprodução e exportação da auditoria para uma ou duas cotações no mesmo recurso.
- [x] Inspecionar as três áreas no navegador, em temas claro/escuro e tela móvel, com dependências servidas localmente. [Evidências do portal](entregas/portal-e-auditoria.md).
- [ ] Redigir e revisar o artigo definitivo, confirmar template, parecer da proposta e condições de submissão.
- [ ] Publicar a tag definitiva de OS somente após revisão autoral do artigo e dos requisitos.

**Dependências atendidas:** Gold publicada, modelo v1, fábrica/recurso e horizonte fixos, contexto anterior ao corte, política de margem e limites explícitos. A capacidade continua restrita em expectativa, sem garantia operacional.

**Limitações:** dados sintéticos, risco de sobrecarga realizada, hipótese de independência na simulação e ausência de certificado global. Kubernetes, streaming e observabilidade não foram antecipados. Meta interna de 06/12 e prazos oficiais preservados.

## Integração entre disciplinas

- [x] Acordar contrato de custo e capacidade: SKU/fábrica/recurso, roteiro fixo, horas técnicas por unidade, CPV, custo incremental em BRL, exposição cambial, horizonte, capacidade normal/efetiva/residual, demanda regular, versão e qualidade.
- [x] Reutilizar contrato de inferência: cotação, cliente/segmento/Key Account, fábrica atribuída, preço candidato, contexto, probabilidade de aceite e versão do modelo.
- [x] Implementar contrato da otimização: carteira com atendimento fixo, restrições por fábrica/recurso, preços centralizados recomendados, contribuição esperada, diagnóstico de inviabilidade e versões das entradas.
- [x] Demonstrar fluxo ID → OS → SD → OS com rastreabilidade de uma recomendação.

**Critério de validação:** reconstruir uma recomendação a partir do custo, modelo e restrições utilizados, com unidades compatíveis e entradas inválidas ou indisponíveis tratadas explicitamente.


## Auditoria final SD — 15/12/2026

O prazo oficial de 14/12 e a meta interna de 06/12 permanecem registrados; a complementação e suas evidências são posteriores. O marco final não recebe tag antes da inclusão do relatório autoral.

- [x] Pedidos proprietário do banco comercial; gateway e consumidor sem acesso MongoDB.
- [x] Histórico síncrono e consulta dos resultados assíncronos.
- [x] Redis com TTL, chave versionada e continuidade da inferência sem cache.
- [x] JWT RS256 com assinatura, expiração, audiência e escopo validados.
- [x] Ingress Kubernetes com Traefik e TLS; ConfigMaps, Secrets e políticas de rede.
- [x] OpenTelemetry/Jaeger com spans reais e correlação aos logs JSON.
- [x] Exclusividade entre réplicas, reentrega, quarentena e regressões SD/ID/OS.
- [ ] Incluir o relatório técnico autoral em PDF e revisar a submissão.
- [ ] Criar/publicar `entrega-final` após a inclusão do relatório e confirmação do autor.

[Resultados, limites e roteiro de demonstração](entregas/sd-final/material-relatorio.md). A análise hipotética AWS atende U04; não representa infraestrutura implementada. As entregas anteriores e suas evidências permanecem preservadas.
