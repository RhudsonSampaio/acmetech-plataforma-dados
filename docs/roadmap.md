# Roadmap Interdisciplinar AcmeTech

## Escopo e situação

Estado documental de referência: 04/12/2026. Os marcos de 21/11 e 24/11 foram informados como entregues. O código disponível implementa a Fundação de ID; a entrega do Checkpoint 1 de SD não comprova a presença de serviços de SD neste repositório. Itens desmarcados representam trabalho pendente ou validação ainda não demonstrada.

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

## Arquitetura distribuída, portabilidade e implantação — planejadas

Diretriz: [ADR-003](adr/003-portabilidade-e-implantacao-aws.md). O [diagrama de implantação](diagramas/implantacao.svg) separa a Fundação local implementada dos serviços e ambientes propostos. Não se exige host físico por fábrica, e a disponibilidade da AWS não deverá impedir o funcionamento local.

- [x] Documentar produtores independentes, centralização analítica/comercial e estratégia local/AWS.
- [x] Registrar mapa de componentes, requisitos de portabilidade, validação e encerramento em ADR e diagrama específicos.
- [ ] Implementar produtores IoT por unidade, com identificação de fábrica, máquina, origem e evento; preservar o cadastro original.
- [ ] Definir e implementar tópicos, chaves, esquemas, grupos, correlação, confirmações e políticas de recuperação Kafka para telemetria e lotes comerciais.
- [ ] Containerizar os serviços restantes, versionar dependências/imagens e separar configurações locais e AWS, sem segredos no código.
- [ ] Validar operações S3 nos dois armazenamentos, adaptando futuramente endpoint, região e resolução de credenciais do cliente atual.
- [ ] Definir volumes, offsets, backups, restauração e retenção fora do ciclo dos containers; verificar idempotência após falhas.
- [ ] Dimensionar kind multinó conforme CPU/memória/disco e registrar o perfil realmente executado; manter um caminho local funcional.
- [ ] Executar ensaios de escalabilidade, latência, interrupção de produtor e recuperação de consumidor/nó/broker conforme a topologia disponível.
- [ ] Conferir créditos, permissões, regiões e cotas da AWS Academy; definir EC2/S3 e Kubernetes autogerido sem exigir EKS, MSK ou MWAA.
- [ ] Preparar procedimentos reproduzíveis de implantação, migração com reconciliação de dados, rollback e encerramento com inventário de custos.
- [ ] Validar a plataforma completa na AWS: armazenamento, pipelines, inferência, otimização e interface web de precificação; demonstrar também execução local com AWS indisponível.

| Marco existente | Relação com a evolução proposta |
| --- | --- |
| SD — 04/12, Checkpoint 2 | Preservar Compose, gateway, inferência síncrona e lote Kafka como escopo; registrar contratos que permitam portabilidade futura |
| ID — 08/12, Entrega 2 | Preservar Spark, Silver/Gold, Airflow e dashboard; planejar armazenamento e configuração portáveis |
| SD — 14/12, final | Planejar Kubernetes, HPA, segurança, observabilidade e falhas; usar kind multinó conforme recursos e definir topologia de nuvem autorizada |
| ID — 17/12, Entrega 3 | Integrar telemetria assíncrona das unidades, streaming, alertas, API externa e qualidade, com rastreabilidade |
| OS — prazo a confirmar | Empacotar inferência consumida/solver e integrar a interface, mantendo atendimento fixo e resultados reproduzíveis |
| Implantação final completa | Compatibilizar as entregas integradas e a conta AWS Academy; data operacional a confirmar, sem alterar os prazos acadêmicos acima |

**Dependências:** serviços funcionais e contratos estáveis, persistência, ambiente local dimensionado, permissões/créditos AWS confirmados e plano de custos/segurança. Não se pressupõe que uma única EC2 comporte toda a plataforma, nem que existam instâncias suficientes para alta disponibilidade.

**Critérios de validação:** executar a mesma cotação de ponta a ponta nos ambientes; reconciliar dados migrados e versões; medir latência, vazão, lag, perdas/duplicatas e recuperação por fábrica; demonstrar continuidade dos demais produtores durante falha isolada; recuperar estado persistente; registrar custo e encerramento dos recursos temporários. Distinguir falhas lógicas em kind de falhas entre hosts. Se AWS ou ensaios multinó não forem possíveis, registrar bloqueios e preservar a demonstração local, sem marcar esses itens como entregues.

## Cronograma e dependências

| Data | Disciplina e entrega | Dependências | Evidência de conclusão |
| --- | --- | --- | --- |
| 21/11/2026 | SD — Checkpoint 1, entregue | Escopo acadêmico do checkpoint | Entrega informada; artefatos não identificados no repositório |
| 24/11/2026 | ID — Entrega 1, entregue | Docker Compose, MongoDB, SeaweedFS | Catálogo, ingestão Bronze, teste do simulador, ADRs e runbook presentes |
| 04/12/2026 | SD — Checkpoint 2 | Contrato de inferência, modelo e infraestrutura de mensageria | Compose, gateway, inferência síncrona e lote assíncrono via Kafka demonstrados |
| 08/12/2026 | ID — Entrega 2 | Fundação, regras de qualidade e cálculo de custos | Spark, Silver, Gold, Airflow e dashboard validados |
| 14/12/2026 | SD — Entrega final | Checkpoint 2 e métricas de carga | Kubernetes, HPA, resiliência, segurança e observabilidade demonstrados |
| 17/12/2026 | ID — Entrega 3 | Entrega 2, fonte de streaming e API externa definida | Streaming, alertas, integração externa e qualidade validados |
| A confirmar | OS — Entrega | Custo de ID, probabilidade de SD e restrições acordadas | Modelagem, implementação, experimentos e artigo científico |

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

- [ ] Disponibilizar implantação Kubernetes e configuração dos serviços.
- [ ] Configurar HPA com métricas e limites de recursos.
- [ ] Implementar resiliência para falhas de serviços e mensageria.
- [ ] Implementar controles de segurança e gestão de credenciais.
- [ ] Disponibilizar logs, métricas e rastreamento de requisições.

**Dependências:** Checkpoint 2, ambiente Kubernetes e definição de metas de desempenho e disponibilidade.

**Critérios de validação:** demonstrar implantação reproduzível, escalonamento sob carga e recuperação após falha; verificar proteção de endpoints e credenciais; correlacionar requisições com logs, métricas e rastros; registrar resultados frente às metas acordadas.

## ID — Entrega 3, 17/12

- [ ] Incorporar ingestão e processamento de streaming.
- [ ] Implementar alertas de anomalias com regras e destinatários definidos.
- [ ] Integrar API externa com contrato, limites de acesso e tratamento de indisponibilidade.
- [ ] Automatizar verificações de qualidade e rastreabilidade dos dados.

**Dependências:** Entrega 2, API externa selecionada e contrato de eventos. A eventual reutilização do Kafka de SD deve ter tópicos, esquemas e responsabilidades definidos; não é uma integração já implementada.

**Critérios de validação:** medir atraso entre evento e disponibilização; demonstrar eventos válidos, duplicados, fora de ordem e anômalos; verificar disparo de alertas; simular falha da API externa; registrar indicadores de completude, validade e unicidade.

## OS — Prazo a confirmar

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
