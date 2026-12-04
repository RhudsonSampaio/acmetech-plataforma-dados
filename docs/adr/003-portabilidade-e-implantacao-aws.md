# ADR-003: Arquitetura Distribuída, Portabilidade e Implantação na AWS

* **Status:** Aceito como diretriz; topologia e implantação propostas, ainda não implementadas
* **Data:** 2026-12-04
* **Contexto:** A expansão da AcmeTech prevê matriz e duas filiais com geração independente de telemetria, processamento analítico central e precificação comercial centralizada. O desenvolvimento deve funcionar localmente e permitir implantação final da plataforma completa na AWS, respeitando créditos, permissões e limites da conta AWS Academy. A Fundação existente utiliza Docker Compose, MongoDB, SeaweedFS e ingestão Python em lotes; não contém Kafka, Spark, Airflow, Kubernetes, inferência, otimização ou aplicação web de precificação implementados.

## Decisão

### Arquitetura lógica distribuída

1. Representar matriz, Filial 01 e Filial 02 por produtores IoT independentes, com configuração, identidade e ciclo de execução próprios. A separação é lógica: processos ou containers podem compartilhar a mesma máquina hospedeira. Não se exige infraestrutura física independente por fábrica.
2. Utilizar Kafka para comunicação assíncrona entre produtores e consumidores centrais. Processamento analítico, consolidação de custos/capacidade, inferência, otimização e interface de precificação permanecem centralizados logicamente, mesmo quando executados em múltiplas réplicas ou nós.
3. Manter fábrica de atendimento e roteiro produtivo como parâmetros prévios da otimização. Distribuir a execução dos serviços não inclui escolher conjuntamente fábrica e preço, nem cria capacidade industrial adicional.
4. Separar contratos de telemetria e de lotes de inferência, com tópicos, esquemas e consumidores definidos por finalidade. Compartilhar Kafka não significa misturar eventos industriais e requisições comerciais.

O envelope de telemetria proposto deverá conter `evento_id`, `unidade_fabril_id`, `maquina_id`, `origem`, `timestamp_evento`, versão do esquema e medições. O consumidor acrescentará o instante de recepção/ingestão; mensagens de lote também terão identificador de correlação. Os nomes são contratos planejados, sem alteração dos campos atuais ou dos identificadores das máquinas nesta etapa.

Definir uma chave de particionamento baseada na identidade fabril/máquina para a ordem necessária por recurso, sem assumir ordem global entre fábricas. Confirmações de publicação, política de retentativa, retenção, replicação, persistência de offsets e tratamento de mensagens inválidas deverão ser configurados e testados. Kafka não comprova, isoladamente, processamento exatamente uma vez: controlar reentrega e efeitos duplicados nos consumidores e na escrita Bronze. Permanecem pendentes a validação da idempotência da Bronze e a parametrização de anomalias.

### Ambientes local e de nuvem

Adotar desenvolvimento local e implantação final na AWS. Os ambientes devem preservar contratos e comportamento funcional, com configuração própria e sem dependência obrigatória de serviços AWS para executar localmente. As colunas representam alternativas de implantação, não replicação automática ou execução simultânea entre ambientes.

| Componente | Local | AWS (proposta) |
| --- | --- | --- |
| Lakehouse | SeaweedFS | Amazon S3 |
| MongoDB | Docker | EC2 |
| Kafka | Docker | EC2 |
| Spark | Docker | EC2 |
| Airflow | Docker | EC2 |
| Microsserviços | Docker Compose | Kubernetes em EC2 |
| Machine Learning | Scikit-learn | Scikit-learn |
| Otimização | Python | Python |
| Precificação | Aplicação web local | Aplicação web na AWS |

Na proposta AWS, MongoDB, Kafka, Spark e Airflow serão executados como serviços open source containerizados em EC2; a quantidade de instâncias, a colocação dos serviços e os volumes ainda serão definidos. Kubernetes em EC2 será autogerido, sem pressupor EKS. Não se assumem permissões para MSK, MWAA ou outros serviços gerenciados. Inferência, otimização e interface web deverão integrar a implantação final, juntamente com armazenamento e pipelines; publicar apenas um endpoint não conclui essa entrega.

Prever um cluster Kubernetes local multinó com **kind**, condicionado à disponibilidade de CPU, memória e disco. Avaliar uma configuração com control plane e workers, registrar a configuração efetivamente utilizada e reduzir a topologia quando necessário. A Fundação em Compose continuará sendo a base executável; os futuros serviços deverão preservar um caminho funcional local mesmo se AWS ou kind multinó estiverem indisponíveis. O [kind executa nós Kubernetes em containers](https://kind.sigs.k8s.io/docs/user/quick-start/) e oferece [configuração multinó](https://kind.sigs.k8s.io/docs/user/configuration/); nós no mesmo host não representam domínios físicos independentes de falha.

A topologia AWS definitiva dependerá de verificação das permissões, tipos/quantidade de instâncias, regiões, créditos e limites efetivamente disponíveis no laboratório. Não há orçamento numérico ou serviço gerenciado garantido por este ADR. Se o ambiente impedir a implantação completa, registrar a limitação e manter a demonstração local, sem declarar como concluída a implantação final AWS.

### Requisitos de portabilidade

| Requisito | Diretriz proposta | Critério de validação futuro |
| --- | --- | --- |
| Containerização | Empacotar pipelines e serviços com pontos de entrada reproduzíveis | Executar as mesmas versões das imagens nos ambientes suportados |
| Configuração externa | Separar endereços, portas, região, buckets, tópicos e diretórios das regras de negócio | Alterar ambiente por configuração sem trocar lógica de custo ou modelo |
| Credenciais externas | Usar variáveis, arquivos não versionados ou mecanismos de identidade permitidos | Não publicar segredos em código, imagens, diagramas ou logs |
| Dependências versionadas | Fixar bibliotecas, imagens, versões do modelo e parâmetros do solver | Registrar versões/digests e reproduzir uma execução |
| API S3 | Preservar formatos Parquet, prefixos Medalhão e operações S3 utilizadas | Testar escrita, leitura, listagem e autenticação em SeaweedFS e S3 |
| Configurações por ambiente | Manter perfis local e AWS separados, com contratos comuns | Subir localmente com AWS indisponível e sem credenciais de nuvem |
| Persistência | Usar volumes externos ao filesystem efêmero dos containers e backup | Reiniciar serviços e restaurar dados, offsets e metadados conforme política |
| Ciclo de vida reproduzível | Documentar implantação, migração, verificação e encerramento | Repetir o procedimento sem passos manuais não registrados |
| Custos e segurança | Dimensionar recursos e restringir acessos conforme orçamento/permissões | Registrar custos, inventário, acessos e encerramento dos recursos temporários |

A Fundação atende parcialmente a essas diretrizes: possui imagem de pipeline, dependências Python fixadas, variáveis de ambiente e volumes nomeados. Ainda há valores padrão locais e configuração de credenciais no código/Compose e no arquivo S3; a imagem do Mongo Express usa `latest`. Portanto, a externalização completa e o versionamento de todas as imagens são requisitos futuros, não funcionalidades concluídas.

A migração S3 exigirá revisar a configuração do cliente atual, que fornece explicitamente credenciais, endpoint e região local. Não basta trocar o nome do bucket: validar resolução de endpoint/região, credenciais temporárias e token de sessão quando aplicável, endereçamento e políticas de acesso. Compatibilidade com a API S3 não implica equivalência de todos os recursos ou desempenho entre SeaweedFS e Amazon S3. O [ADR-001](001-lakehouse-medalhao.md) continua descrevendo o lakehouse e a implementação local; este ADR acrescenta a alternativa de implantação em nuvem.

Para acesso ao S3 na AWS, preferir identidade temporária e perfil de instância quando permitidos, utilizando as permissões já autorizadas no laboratório; não pressupor poder criar papéis IAM. A diretriz segue a [documentação de papéis IAM para EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/iam-roles-for-amazon-ec2.html). Aplicar acesso mínimo, proteção dos buckets, criptografia e transporte seguro conforme os recursos permitidos, em linha com as [práticas de segurança do S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/security-best-practices.html). Não reutilizar as credenciais de demonstração local em uma exposição pública.

MongoDB, Kafka e metadados do Airflow exigem persistência e recuperação próprias. Em Kubernetes, definir armazenamento persistente, política de retenção e restauração; um PersistentVolume tem ciclo de vida distinto do pod, mas não fornece sozinho backup ou tolerância a falhas de disco/host, conforme o [modelo de volumes persistentes do Kubernetes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/). Volumes locais do kind devem sobreviver aos ciclos previstos ou ter restauração documentada antes de excluir o cluster. Na EC2, definir volumes, retenção e cópias conforme permissões, sem depender do filesystem efêmero de um container. O alvo local atual `make derrubar` utiliza `docker compose down -v` e remove os volumes; os procedimentos de migração/encerramento deverão prever backup antes dessa exclusão.

### Implantação, migração e encerramento — procedimentos a implementar

1. **Preparar:** inventariar versões, imagens, contratos, dados de teste e necessidades de recursos; conferir permissões, cotas e orçamento sem assumir serviços disponíveis. Documentar a topologia escolhida e manter perfis locais independentes.
2. **Implantar:** configurar rede, persistência e credenciais permitidas; iniciar armazenamento, mensageria, pipelines, inferência, otimização e interface web, com dependências e verificações de saúde. Não há manifestos ou automação AWS implementados por este ADR.
3. **Migrar:** produzir backups do catálogo e metadados necessários, manifesto de objetos Parquet com contagens, tamanhos e hashes calculados, versão do modelo e configurações. Planejar o corte da escrita, registrar offsets e evitar dois consumidores com efeitos não controlados. Não presumir que copiar objetos migre automaticamente MongoDB, Kafka ou Airflow.
4. **Validar:** restaurar em destino, reconciliar objetos/registros e amostras, verificar leitura/escrita S3, reprocessamento e correlação de lotes; demonstrar uma cotação da interface ao resultado com versões de custo, capacidade e modelo. Testar retorno à execução local e documentar rollback antes do corte definitivo.
5. **Encerrar:** exportar evidências e backups necessários; inventariar e encerrar recursos temporários conforme a política definida; verificar instâncias, volumes, snapshots, objetos e demais componentes que possam manter custos. Parar um container ou encerrar uma sessão do laboratório não constitui, por si só, comprovação de ausência de custos.

Durante a execução futura, registrar região, período, recursos, armazenamento e tráfego considerados na estimativa, consumo observado de créditos e limites de parada. Não fixar preços ou tamanhos de instância sem validar as condições da conta. Usar o inventário para controlar o ciclo de vida e identificar recursos remanescentes.

### Validação distribuída e critérios de conclusão

Prever experimentos de variação de produtores, taxa de eventos, consumidores, réplicas e nós; medir latência ponta a ponta, vazão, lag e uso de recursos. Interromper um produtor de cada vez e verificar continuidade dos demais, rastreabilidade do intervalo sem dados e retomada. Avaliar falhas de consumidor, pod/nó e broker conforme a topologia efetivamente implantada; registrar perdas, duplicatas, indisponibilidade e tempo de recuperação. Uma topologia com um broker não demonstra tolerância a falha de broker por replicação.

Comparar resultados locais e AWS com versões, sementes, carteira, modelo e critérios econômicos fixados. Diferenciar tempo de cálculo de inferência/otimização do tempo de rede, fila e processamento analítico. Não apresentar desempenho de nós kind compartilhando um host como evidência de disponibilidade entre hosts independentes. O protocolo está em [Modelagem e metodologia](../modelagem-e-metodologia.md); a execução permanece pendente no [roadmap](../roadmap.md).

O diagrama de [implantação](../diagramas/implantacao.d2) mostra a proposta e o estado local existente. Nenhum recurso AWS foi provisionado, serviço instalado ou código funcional alterado nesta etapa. As entregas históricas de ID e SD e as decisões dos ADRs anteriores permanecem preservadas.

## Alternativas Consideradas

* **Uma infraestrutura física por fábrica:** não exigida; aumenta custo e reduz a reprodutibilidade acadêmica sem ser necessária à independência lógica dos produtores.
* **Dependência de EKS, MSK ou MWAA:** não adotada como requisito, pois disponibilidade, permissões e créditos da conta não foram demonstrados; priorizar serviços open source em EC2.
* **Executar apenas na AWS:** descartado por comprometer a continuidade do desenvolvimento diante de indisponibilidade do laboratório.
* **Publicar somente inferência ou interface web:** insuficiente como implantação final, que deve incluir armazenamento, pipelines, inferência, otimização e interface.
* **Manter apenas Docker Compose:** preservado como caminho local; isoladamente não cobre os experimentos Kubernetes previstos. kind multinó será condicionado aos recursos disponíveis, e Kubernetes em EC2 permanece a proposta final.

## Consequências

* **Positivas:** preserva execução local, contratos portáveis, menor dependência de serviços gerenciados, rastreabilidade entre unidades e experimentos reproduzíveis de comunicação e recuperação.
* **Negativas:** operação de Kafka, MongoDB, Spark, Airflow e Kubernetes autogeridos exige persistência, segurança, observabilidade e procedimentos de recuperação; diferenças entre ambientes podem afetar desempenho e exigem validação.
* **Pendências:** implementar produtores por unidade, contratos Kafka, serviços centrais, interface, perfis de implantação, armazenamento persistente, testes de migração e plano de custos; confirmar a topologia autorizada na AWS Academy. A decisão documental não comprova implantação, alta disponibilidade ou portabilidade já validadas.
