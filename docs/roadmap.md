# Roadmap Interdisciplinar AcmeTech

## Escopo e situação

Estado documental de referência: 04/12/2026. Os marcos de 21/11 e 24/11 foram informados como entregues. O código disponível implementa a Fundação de ID e o gerador/modelo comercial offline de SD; a entrega do Checkpoint 1 de SD não comprova a presença de serviços de SD neste repositório. Itens desmarcados representam trabalho pendente ou validação ainda não demonstrada.

## Evolução conceitual da modelagem

Referência: [Modelagem e metodologia experimental](modelagem-e-metodologia.md). O escopo evolui para precificação simultânea de uma carteira, com custo incremental, probabilidade de aceite e capacidade residual por fábrica/recurso. O cronograma acadêmico permanece inalterado.

- [x] Consolidar fundamentação preliminar, notação, hipóteses e protocolo experimental em documento próprio.
- [x] Documentar CPV versus custo incremental, CIF pela capacidade normal, exposição cambial e capacidade em expectativa.
- [ ] Validar premissas de custo, base da margem sobre receita, horizonte e unidades com as três disciplinas.
- [x] Implementar geração comercial reproduzível, com sementes, configuração e separação temporal registradas; telemetria parametrizável permanece pendente.
- [ ] Implementar fonte externa simulada de demanda regular, excluindo as cotações em otimização; forecasting próprio não é requisito e XGBoost permanece opcional.
- [ ] Consolidar CPV e custo incremental separadamente, com cenários cambiais e classificação de evitabilidade.
- [ ] Calcular capacidade nominal, efetiva e residual por fábrica/recurso; manter capacidade normal como referência do rateio e reportar déficits.
- [x] Treinar e avaliar regressão logística multivariada offline, verificar sensibilidade negativa ao preço e prevenir vazamento temporal; serviço de inferência permanece pendente.
- [ ] Validar conjunto viável e comparar métodos de solução antes da escolha definitiva, incluindo análise da projeção se gradiente projetado for considerado.
- [ ] Executar comparação de markup fixo, otimização individual e conjunta em cenários de capacidade, câmbio e incerteza da demanda.

**Entregas previstas:** geradores e contratos versionados; base de custos e capacidade; modelo probabilístico avaliado; solver justificado; relatório experimental e artigo. A documentação conceitual não altera o status de implementação dos componentes ou diagramas.

**Critérios de validação:** reproduzir as entradas por configuração e semente; reconciliar custos com cálculo manual; verificar demanda sem dupla contagem, unidades e déficits; medir log loss, Brier Score, ROC-AUC e calibração; conferir margens, limites e capacidade nas soluções; medir contribuição, utilização, tempo e sensibilidade; estimar sobrecarga simulada sem apresentá-la como garantia de atendimento. Resultados comerciais offline estão em [aceite-v1](resultados/aceite-v1.md); experimentos de otimização/infraestrutura não foram executados.

## Expansão planejada da Fundação e do cenário comercial

Esta evolução não amplia retroativamente a Entrega 1: o catálogo, as três máquinas originais, os três SKUs e o diagrama da Fundação permanecem como entregues. A associação conceitual das máquinas à matriz ainda requer implementação. As filiais e seus recursos não constam como infraestrutura disponível. Nenhuma data ou tag acadêmica é alterada.

| Unidade planejada | Produtos elegíveis |
| --- | --- |
| Matriz | Resinas (SKU-100), polímeros (SKU-200) e solventes (SKU-300) |
| Filial 01 | Resinas (SKU-100) e polímeros (SKU-200) |
| Filial 02 | Polímeros (SKU-200) e solventes (SKU-300) |

- [x] Documentar fábricas, atendimento previamente fixado, precificação centralizada e perfis do gerador como hipóteses propostas.
- [ ] Parametrizar novos recursos sem substituir os três SKUs ou M-01/M-02/M-03; validar elegibilidade e roteiro por fábrica.
- [ ] Parametrizar produtividade, eficiência, horas, tarifas e custos por unidade/recurso; calcular CPV e custo incremental com bases de rateio próprias.
- [ ] Calcular carga regular e capacidade residual por fábrica/recurso, em unidades compatíveis ou horas, sem compensação automática entre unidades.
- [x] Implementar base de 5.000 clientes, cinco segmentos e 36 meses, com ACME como Key Account e hipótese aproximada de 20% da receita; valores observados reportados sem imposição.
- [x] Parametrizar os perfis de 10 mil, 500 mil e 5 milhões, com configuração e sementes versionadas; executar apenas desenvolvimento e experimental nesta etapa.
- [ ] Calibrar quantidades, frequência e aceite à capacidade de cada período; identificar réplicas de teste para não somar carga computacional à demanda industrial.
- [ ] Congelar fábrica e roteiro antes do solver; manter somente preços como decisão, sem escolha conjunta fábrica–preço.
- [ ] Executar cenários de diferenças de custos fabris, gargalos e concentração comercial; registrar a participação realizada da ACME sem impor o valor de 20%.

**Dependências:** contratos por fábrica/recurso, parque industrial configurado, custos/tempos técnicos e gerador comercial reproduzível. **Entregas:** configuração e mapeamento de atendimento, bases rastreáveis, diagrama integrado atualizado e relatórios econômicos e computacionais separados.

**Critérios de validação:** preservar identificadores originais; rejeitar atribuição de SKU a fábrica inelegível; reproduzir custos e cargas por recurso; diagnosticar déficit local mesmo com ociosidade em outra unidade; verificar atendimento fixo e restrições de preço; avaliar receita/concentração, calibração por segmento/Key Account, vazão, memória e tempo por perfil. Instâncias com mesmo histórico econômico não podem acumular demanda de réplicas computacionais. Geração e avaliação comercial offline estão validadas; expansão industrial e experimentos de otimização permanecem pendentes.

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

Esta revisão registra o planejamento; não cria tags, não altera entregas históricas e não comprova que a meta integrada foi cumprida. Se houver pendência em 06/12, registrá-la explicitamente, sem reduzir o escopo ou marcar requisitos como concluídos.

## Arquitetura distribuída, portabilidade e implantação local

Diretriz definitiva: [ADR-003](adr/003-portabilidade-e-implantacao-aws.md). O [diagrama de implantação](diagramas/implantacao.svg) separa a Fundação e o modelo offline existentes dos componentes locais pendentes. Não se exige host físico por fábrica. AWS e outras infraestruturas externas ficam fora desta versão acadêmica; a portabilidade futura é preservada.

- [x] Documentar produtores independentes, centralização analítica/comercial e execução integralmente local.
- [x] Registrar componentes, persistência, portabilidade e critérios de validação no ADR e no diagrama.
- [ ] Implementar produtores IoT por unidade, com identificação de fábrica, máquina, origem e evento; preservar o cadastro original.
- [ ] Implementar Kafka local com tópicos, chaves, esquemas, grupos, correlação, confirmações e recuperação para telemetria e lotes comerciais.
- [ ] Containerizar os serviços restantes e versionar dependências/imagens; externalizar configuração e credenciais, sem segredos no código.
- [ ] Validar leitura/escrita, listagem e autenticação S3 no SeaweedFS, mantendo formatos e contratos portáveis.
- [ ] Definir volumes, offsets, backups, restauração e retenção; verificar idempotência após falhas.
- [ ] Implantar Kubernetes local com kind e HPA; dimensionar nós/réplicas à CPU, memória e disco e registrar a topologia efetiva.
- [ ] Executar ensaios de escalabilidade, latência, interrupção de produtor e recuperação de consumidor/nó/broker.
- [ ] Implementar Prometheus e Grafana, correlacionando métricas com logs, eventos e requisições.
- [ ] Validar procedimentos locais reproduzíveis de implantação, restauração, rollback e encerramento, com controle de recursos e segurança.
- [ ] Validar armazenamento, pipelines, inferência, otimização e interface web de precificação via localhost.

**Dependências:** serviços funcionais, contratos estáveis, persistência, ambiente local dimensionado e controles de acesso. Compose mantém a operação local; kind cobre os requisitos de replicação, HPA e recuperação. A retirada da AWS não remove nenhum requisito acadêmico.

**Critérios de validação:** reproduzir uma cotação de ponta a ponta, reconciliar versões/dados após restauração e medir latência, vazão, lag, perdas/duplicatas e recuperação por fábrica. Demonstrar continuidade dos demais produtores em falha isolada e registrar consumo local de CPU/memória/disco. Distinguir falhas lógicas em kind de falha física do host. Limitação de recursos exige registrar o ensaio não realizado, sem declará-lo entregue.

## Gerenciamento centralizado pelo Makefile

`make help` é o catálogo dos comandos efetivamente disponíveis. Os alvos abaixo não implicam que a plataforma completa já exista.

| Operação disponível | Comando | Condição |
| --- | --- | --- |
| Construir e subir a Fundação | `make subir` | Docker Compose e `.env` preparados |
| Encerrar preservando volumes | `make parar` | Docker Compose disponível |
| Reset com exclusão de volumes | `make derrubar` | Exportar previamente dados/evidências necessários |
| Logs e interfaces configuradas | `make logs`, `make interfaces` | Logs exigem serviços em execução; interfaces apenas lista URLs |
| Inspecionar e reexecutar Bronze | `make inspecionar`, `make pipeline-bronze` | Fundação saudável e catálogo carregado; reexecução gera novos eventos |
| Gerar dados comerciais | `make gerar-comercial` | Ambiente Python de SD e diretório de saída novo |
| Treinar e avaliar modelo | `make treinar-comercial` | Dados gerados; avaliação e baseline fazem parte do treinamento |
| Testes da Fundação / suíte local | `make testar`, `make testar-comercial` | Container da Fundação / ambiente Python de SD |
| Regenerar SVGs | `make diagramas` | D2 0.9+ com TALA |

Evolução dos comandos, sem criar alvos fictícios:

- [ ] Adicionar execução de Spark/Silver/Gold e DAGs somente após pipelines e reexecução validados.
- [ ] Adicionar execução da otimização após solver e verificações de viabilidade disponíveis.
- [ ] Adicionar implantação/remoção kind após manifestos, persistência, HPA e recuperação testados.
- [ ] Adicionar operação de Prometheus/Grafana e novas interfaces após configuração e evidências disponíveis.
- [ ] Adicionar demonstrações por ID, SD, OS e integração após roteiros reproduzíveis e critérios de aceite atendidos.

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

- [x] Disponibilizar MongoDB, SeaweedFS, ingestão e interfaces de inspeção no Compose.
- [x] Implementar catálogo de 3 máquinas, 4 sensores por máquina e 3 SKUs com índices e upserts.
- [x] Gerar eventos e gravar Parquet na Bronze com partições de data e metadados de rastreabilidade.
- [x] Disponibilizar teste de quantidade e campos do simulador, ADRs e instruções de execução.
- [ ] Validar a idempotência da Bronze: definir identidade de evento/lote e reproduzir o mesmo lote, inclusive após falha, verificando ausência de duplicação lógica ou tratamento explícito das duplicatas.
- [ ] Parametrizar a taxa de anomalias, atualmente fixa em `0.05`, e validar limites, padrão e cenários reproduzíveis com taxas 0 e 1.

**Critério de validação:** executar os comandos do [runbook](runbook.md), inspecionar catálogo e Parquet e registrar resultados. O teste atual não cobre reprocessamento Bronze, integração com armazenamento nem parametrização de anomalias. Upsert do catálogo e geração de novos lotes não substituem a validação de idempotência.

## SD — Checkpoint 2, 04/12

**Primeira etapa validada:** geração comercial Parquet e configuração v1, histórico causal, Pipeline/ColumnTransformer/OneHotEncoder/LogisticRegression, cortes temporais 70/15/15 com purga, baseline, recortes, calibração, seleção do indicador Key Account e monotonicidade. [Execução e resultados](resultados/aceite-v1.md): 10 mil/500 mil cotações, 27 testes aprovados. Perfil de 5 milhões não executado. A referência da matriz não comprova capacidade industrial e as filiais permanecem sem validação.

- [x] Implementar contrato Python de predição, persistência e versionamento da regressão logística offline; contrato de rede permanece pendente.
- [ ] Disponibilizar Compose com gateway, serviço de inferência, Kafka e consumidor de lotes.
- [ ] Expor inferência síncrona pelo gateway.
- [ ] Implementar submissão e consulta de resultados de lotes assíncronos via Kafka.

**Dependências:** dados de treinamento e variável de aceite definidos, modelo disponível, esquema de mensagens e identificadores de requisição/lote acordados. A infraestrutura Compose da Fundação pode servir de base, mas ainda não contém os serviços de SD.

**Critérios de validação:** iniciar a composição; obter probabilidade no intervalo `[0, 1]` para entrada válida; rejeitar entrada inválida; submeter lote e correlacionar entradas e resultados; demonstrar tratamento de reentrega de mensagens e registrar latência síncrona e tempo de processamento do lote.

## ID — Entrega 2, 08/12

- [ ] Processar Bronze com Spark e produzir Silver com tipagem, deduplicação, validação e enriquecimento cadastral.
- [ ] Produzir Gold com indicadores, CPV por SKU (material, MOD, energia e CIF pela capacidade normal) e custo incremental separado, incluindo exposição cambial.
- [ ] Orquestrar ingestão e transformações no Airflow com dependências e retentativas.
- [ ] Disponibilizar dashboard de indicadores e custos.

**Dependências:** Fundação operacional, critérios de qualidade e regra de associação entre máquina, produção, período e SKU. Definir como integrar potência ao longo do tempo e converter energia em custo unitário.

**Critérios de validação:** reconciliar contagens Bronze/Silver e registros rejeitados; verificar deduplicação e limites dos sensores; comparar custo Gold com cálculo manual de uma amostra; reexecutar a DAG sem duplicação lógica; conferir consistência entre dashboard e Gold.

## SD — Entrega final, 14/12

- [ ] Disponibilizar implantação Kubernetes local com kind e configuração dos serviços.
- [ ] Configurar HPA com métricas e limites de recursos.
- [ ] Implementar resiliência para falhas de serviços e mensageria.
- [ ] Implementar controles de segurança e gestão de credenciais.
- [ ] Disponibilizar Prometheus, Grafana, logs, métricas e rastreamento de requisições.

**Dependências:** Checkpoint 2, ambiente Kubernetes e definição de metas de desempenho e disponibilidade.

**Critérios de validação:** demonstrar implantação reproduzível, escalonamento sob carga e recuperação após falha; verificar proteção de endpoints e credenciais; correlacionar requisições com logs, métricas e rastros; registrar resultados frente às metas acordadas.

## ID — Entrega 3, 17/12

- [ ] Incorporar ingestão e processamento de streaming.
- [ ] Implementar alertas de anomalias com regras e destinatários definidos.
- [ ] Integrar API externa com contrato, limites de acesso e tratamento de indisponibilidade.
- [ ] Automatizar verificações de qualidade e rastreabilidade dos dados.

**Dependências:** Entrega 2, API externa selecionada e contrato de eventos. A eventual reutilização do Kafka de SD deve ter tópicos, esquemas e responsabilidades definidos; não é uma integração já implementada.

**Critérios de validação:** medir atraso entre evento e disponibilização; demonstrar eventos válidos, duplicados, fora de ordem e anômalos; verificar disparo de alertas; simular falha da API externa; registrar indicadores de completude, validade e unicidade.

## OS — Trabalho final e artigo científico, 06/12

- [ ] Validar variáveis, objetivo e restrições da carteira: limites comerciais, margem sobre receita e capacidade residual em expectativa, com unidades e horizonte definidos.
- [ ] Avaliar programação não linear e gradiente projetado como alternativas em discussão.
- [ ] Implementar o método escolhido após justificar hipóteses e critérios de seleção.
- [ ] Integrar custo estimado de ID e probabilidade de aceite de SD.
- [ ] Executar experimentos reproduzíveis e análise de sensibilidade.
- [ ] Redigir artigo científico com modelo, método, resultados e limitações.

**Dependências:** CPV e custo incremental por SKU/período em ID, demanda regular externa simulada e capacidade residual por fábrica/recurso, atendimento previamente fixado, inferência condicionada ao preço em SD, dados e modelo versionados, limites de preço e base da margem sobre receita acordados.

**Critérios de validação:** comparar com preços de referência e busca em grade em casos controlados; verificar viabilidade das soluções, ganho esperado e critério de parada; reportar tempo, sensibilidade e limitações. Não há decisão definitiva sobre formulação ou algoritmo.

## Integração entre disciplinas

- [ ] Acordar contrato de custo e capacidade: SKU/fábrica/recurso, roteiro fixo, horas técnicas por unidade, CPV, custo incremental em BRL, exposição cambial, horizonte, capacidade normal/efetiva/residual, demanda regular, versão e qualidade.
- [ ] Acordar contrato de inferência: cotação, cliente/segmento/Key Account, fábrica atribuída, preço candidato, contexto, probabilidade de aceite e versão do modelo.
- [ ] Acordar contrato da otimização: carteira com atendimento fixo, restrições por fábrica/recurso, preços centralizados recomendados, contribuição esperada, diagnóstico de inviabilidade e versões das entradas.
- [ ] Demonstrar fluxo ID → OS → SD → OS com rastreabilidade de uma recomendação.

**Critério de validação:** reconstruir uma recomendação a partir do custo, modelo e restrições utilizados, com unidades compatíveis e entradas inválidas ou indisponíveis tratadas explicitamente.
