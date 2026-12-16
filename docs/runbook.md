# Runbook Operacional — Fundação e Checkpoint 2 de SD

## 1. Pré-requisitos
* Docker e Docker Compose v2 instalados (com acesso ao daemon sem `sudo` via grupo `docker`).
* `make` instalado.
* Python 3 padrão para `make interfaces`; a subida pelo Compose não exige ambiente virtual no host.
* Portas livres na máquina local:
  * `8080` — gateway/Swagger de SD
  * `8082` — Kafka UI
  * `19092` — Kafka para clientes do host
  * `27017` — MongoDB
  * `8081` — Mongo Express (interface web do MongoDB)
  * `8333` — API S3 do SeaweedFS
  * `8888` — SeaweedFS Filer UI (navegação de buckets e arquivos)
  * `9333` — SeaweedFS Master UI (status e volumes do cluster)

Use `make help` para consultar os comandos disponíveis e `make interfaces` para listar as URLs configuradas. O Makefile é o ponto central de operação; componentes ainda pendentes não possuem alvos.

## 2. Subida e Execução do Pipeline
1. Configurar variáveis de ambiente (sem sobrescrever caso `.env` já exista):
   ```bash
   cp -n .env.example .env
   ```
2. Construir as imagens e subir MongoDB, SeaweedFS, Mongo Express, ingestão inicial e os serviços de SD:
   ```bash
   make subir
   ```
3. Acompanhar os logs da sincronização do catálogo e da gravação na camada Bronze:
   ```bash
   make logs
   ```
   Saída esperada:
   * `[catalogo] Sincronizado: 3 máquinas, 3 SKUs.`
   * `[bronze] Lote 1/3`, `2/3` e `3/3` gravados em `s3://acmetech-lake/bronze/sensores/ano=YYYY/mes=MM/dia=DD/`.

## 3. Verificação, Testes e Inspeção
1. Executar os testes automatizados dentro do container:
   ```bash
   make testar
   ```
   Saída esperada: `1 passed`.
2. Inspecionar os objetos Parquet gravados na Bronze e visualizar amostra tabular no terminal:
   ```bash
   make inspecionar
   ```
3. Conferir visualmente no navegador:
   * **SeaweedFS Filer UI:** http://localhost:8888 *(caminho `buckets/acmetech-lake/bronze/sensores/`)*
   * **SeaweedFS Master UI:** http://localhost:9333
   * **Mongo Express:** http://localhost:8081 *(banco `acmetech`, coleções `maquinas` e `custos_sku`)*
4. (Opcional) Consultar o MongoDB diretamente via `mongosh`:
   ```bash
   docker compose exec mongodb mongosh -u acmetech -p acmetech123 --authenticationDatabase admin acmetech
   ```

## 4. Reexecução, Carga Customizada e Reset
* **Reexecução (`make subir`):** `popular_catalogo.py` realiza `upsert` idempotente por `maquina_id` e `sku` (sem duplicar documentos), enquanto `ingestao_bronze.py` grava novos lotes em modo *append-only* na Bronze.
* **Reexecutar a ingestão Bronze pelo Makefile, com os serviços saudáveis e catálogo carregado:**
  ```bash
  make pipeline-bronze LOTES=5
  ```
  A execução gera novos eventos e lotes; não valida idempotência.
* **Execução manual com parâmetros personalizados:**
  ```bash
  docker compose run --rm ingestao python ingestao_bronze.py --lotes 5 --intervalo 1 --amostras 20
  ```
* **Encerrar preservando os volumes locais:**
  ```bash
  make parar
  ```
* **Encerrar e apagar todos os volumes locais (`dados_mongo`, `dados_seaweedfs` e `dados_kafka`):**
  ```bash
  make derrubar
  ```

## 5. Solução de Problemas Comuns
* **`permission denied` em `/var/run/docker.sock`:** adicione seu usuário ao grupo `docker` (`sudo usermod -aG docker "$USER"`) e recarregue a sessão com `newgrp docker` ou abrindo um novo terminal.
* **`acmetech-seaweedfs is unhealthy`:** consulte `docker logs acmetech-seaweedfs` e verifique se as portas `8333`, `8888` e `9333` estão livres no host.
* **Erro de autenticação S3:** confirme que `CHAVE_ACESSO_S3` e `CHAVE_SECRETA_S3` no `.env` correspondem às credenciais configuradas em `infra/seaweedfs/s3.json`.

## 6. Checkpoint 2 — operação de SD

`make subir` executa o `docker-compose.yml` padrão, que reúne Fundação e SD; `docker compose up --build` também inicializa a plataforma completa. `docker-compose.sd.yml` permanece vazio para compatibilidade com os comandos antigos de dois arquivos. Aguarde `http://localhost:8080/health/ready` retornar 200; processos iniciais (`ingestao` e `kafka-init`) podem terminar com código zero. Consulte `make logs SERVICO_LOG=gateway`, `inferencia`, `consumidor` ou `kafka` para diagnosticar dependências. Não use `--remove-orphans` para apagar componentes de SD ao operar a Fundação.

- Gateway/Swagger: http://localhost:8080/docs; OpenAPI: http://localhost:8080/openapi.json. Assets servidos localmente.
- Kafka UI: http://localhost:8082. Broker para clientes do host: `localhost:19092`; nos containers: `kafka:9092`.
- `make testar-sd`: todos os testes na imagem SD, incluindo a Fundação e a etapa comercial anterior.
- `make integrar-sd`: HTTP, MongoDB e Kafka reais, reentrega e interfaces. Exige serviços saudáveis.
- `make demo-sd`: inferência síncrona, lote, equivalência de probabilidades e métricas locais.
- `make publicar-comercial PERFIL_COMERCIAL=desenvolvimento` ou `experimental`: publica base existente em `artefatos/comercial/<perfil>` no SeaweedFS, sem treinamento ou geração adicional.
- `make validar-falhas-sd PYTHON_SD=.venv-sd/bin/python`: roteiro de parada/retomada pelo host com dependências de `sd/requirements-lock.txt`; use sessão exclusiva. Restaura serviços sem excluir volumes.

Use o Swagger para `POST /v1/inferencias`, `POST /v1/lotes`, `GET /v1/lotes/{lote_id}` e reprocessamento de lotes falhos. Repetir o UUID de lote exige o mesmo conteúdo. Com Kafka indisponível, a outbox persistida aguarda publicação; com MongoDB indisponível, novas submissões retornam 503. O fluxo síncrono depende da inferência, não do MongoDB/Kafka. Readiness agregada pode retornar 503 sem impedir operações que não usam a dependência falha.

Se uma API retornar 503, consulte health/logs da dependência. Timeout retorna 504; não tratar erro de infraestrutura como recusa comercial. Modelo adulterado ou bibliotecas incompatíveis impedem readiness da inferência. Não retreine para resolver uma falha de rede: confira imagem, configuração e artefato versionado.

A [entrega específica](entregas/checkpoint-2.md) e as [evidências de integração](entregas/integracao-sd.json) detalham contratos, comandos, estados e limitações.

Portas podem ser alteradas pelas variáveis `PORTA_*` do `.env.example`. `make interfaces` lê a configuração efetiva do Compose. Para executar uma segunda cópia no mesmo host, use outro `COMPOSE_PROJECT_NAME` e portas livres; containers e volumes são nomeados por projeto. Não execute `down -v` no projeto original durante auditorias.

## 7. Entrega 2 de ID: Spark, Airflow e portal

Use `make subir-id` para construir a imagem industrial e iniciar o perfil `id`. Spark roda em `local[2]`, com limite de 3 GiB; portal, 512 MiB; Airflow webserver, 1 GiB; scheduler, 1,5 GiB; PostgreSQL, 384 MiB. Esses são limites configurados, não requisitos mínimos universais. Os serviços da Fundação e SD permanecem disponíveis.

```bash
make subir-id
make testar-id
make pipeline-id
make integrar-id
make demo-id
make interfaces
```

O portal fica em `http://localhost:8083`; Airflow, em `http://localhost:8084`. As portas são configuradas por `PORTA_PORTAL` e `PORTA_AIRFLOW`. O Airflow usa `USUARIO_AIRFLOW` e `SENHA_AIRFLOW` do `.env.example`; padrão local de demonstração: `acmetech` / `acmetech-local`.

A DAG `acmetech_industrial_v1` executa Bronze, Silver, Gold e validação. `make integrar-id` dispara duas execuções reais, aguarda os resultados e grava evidências em `docs/entregas/entrega-2/`. Não dispara treinamento comercial. `make pipeline-id` executa as mesmas etapas diretamente, sem criar uma execução Airflow.

Para outro cenário, versione os parâmetros em `configs/industrial-v1.json`, construa a imagem com `make subir-id` e execute novamente. O hash da configuração identifica outro dataset; reutilizar o mesmo identificador com conteúdo diferente é recusado. Não altere manifestos publicados para corrigir entradas. Experimentos devem congelar um manifesto específico; o portal acompanha somente a versão promovida em `gold/industrial/v1/atual.json`.

Em caso de falha, consulte `make logs SERVICO_LOG=spark` e `make logs SERVICO_LOG=airflow-scheduler`. O Airflow tenta novamente duas vezes. Reexecutar a DAG concluída reutiliza os manifestos imutáveis e revalida hashes/contratos. Um prefixo sem manifesto não é publicação concluída. O pipeline não remove objetos de tentativas interrompidas ou dados das entregas anteriores.

Se o portal retornar 503, confira a conclusão da tarefa `validar`, o manifesto Gold e a conexão com o SeaweedFS. Não substitua indicadores indisponíveis por zero. `make parar` encerra também o perfil `id`, preservando os volumes do Airflow e os anteriores. A [documentação da entrega](entregas/entrega-2.md) detalha fórmulas, contratos, hipóteses e limitações.


## 8. Otimização e recomendação no portal

```bash
make subir-os
make testar-os
make integrar-os
make demo-os
make experimentar-os
```

O portal de `http://localhost:8083` permite escolher cenário, método e semente. O serviço interno usa o perfil `os`; não publica outra porta no host. A recomendação depende do modelo v1 e de conferência HTTP da inferência. Falha de inferência ou divergência de versão retorna 503 e impede liberação do resultado. Carteira sem preço/capacidade admissível retorna diagnóstico de inviabilidade.

O snapshot científico fica em `docs/resultados/os-v1/`, com hash, corte de 05/12 às 00:00 UTC e horizonte de 07/12 às 08:00 UTC a 08/12 às 08:00 UTC. O uso é retrospectivo. Não misturar esse snapshot com outra Gold do ponteiro corrente. `make congelar-os` consulta fontes publicadas e escreve em `artefatos/otimizacao/v1/`; outro cenário temporal exige novo congelamento válido.

`make experimentar-os` preserva os resultados versionados e grava a reprodução em `artefatos/otimizacao/experimentos/`, com 30 repetições por cenário. `REPETICOES_OS=2` reduz somente a execução de verificação. Consulte `make logs SERVICO_LOG=otimizacao` para falhas; `make parar` preserva os volumes. Fórmulas, entradas e limitações estão na [entrega de OS](entregas/otimizacao-de-sistemas.md).


## Portal comercial, laboratório e auditoria

Depois de publicar os dados comerciais e a Gold pelos procedimentos anteriores, execute `make subir-os`. Acesse `http://localhost:8083`: Indústria preserva os indicadores; Precificação permite pesquisar clientes, simular preços e editar a carteira; Laboratório apresenta os resultados científicos existentes e novas execuções identificadas à parte.

Na Precificação, selecione cliente, SKU, fábrica elegível, recurso, quantidade e preço. A base econômica e a curva vêm de OS; a probabilidade é conferida no serviço de SD. Adicione as cotações e use Otimizar carteira para considerar a competição pelo mesmo recurso. A referência individual pode ser inviável em conjunto.

Abra Auditoria matemática para uma cotação ou marque até duas cotações do mesmo recurso na carteira. Também há duas instâncias prontas: a já validada em grade e uma com restrição produtiva ativa. Execute gradiente ou Annealing. Os controles pausam e navegam pela apresentação; a computação no backend segue até concluir. Consulte o histórico para reproduzir a execução e exporte JSON ou CSV. A opção de tela cheia amplia o quadro.

`make validar-portal` verifica HTTP, sete recursos, carteira, eventos, referências e dependências locais. A evidência fica em `artefatos/otimizacao/validacao-portal.json`. Os históricos completos ficam em `artefatos/otimizacao/auditorias/<id>/`, preservados pela parada normal. O serviço admite uma auditoria computacional por vez; outra solicitação recebe 429. Um reinício durante o cálculo deixa o histórico parcial identificado como interrompido, sem retomada automática.

Os benchmarks e experimentos anteriores não são atualizados por esses comandos. Tempos instrumentados, valores arredondados na tela e malha visual não substituem os resultados científicos. Contratos e detalhes estão em [portal-e-auditoria](entregas/portal-e-auditoria.md).

## Entrega final de SD — kind isolado

A [entrega final](entregas/sd-final.md) e o [ADR-006](adr/006-kubernetes-local-seguranca-e-observabilidade.md) registram a topologia, os controles, as evidências e os limites. O Compose permanece disponível para ID, OS e o portal; o kind usa MongoDB, Kafka, credenciais, kubeconfig e volumes próprios.

```bash
make preparar-k8s
make subir-k8s
make status-k8s
make interfaces-k8s
make testar-sd-final
make regredir-compose-sd-final
make validar-sd-final
make carga-sd-final
make falhas-sd-final
make logs-k8s
make parar-k8s
```

Execute carga e falhas separadamente, depois de concluir o rollout e as regressões. Os testes de falha atuam somente no namespace `acmetech-sd` e restauram as réplicas no encerramento. As evidências novas ficam em `docs/entregas/sd-final/validacao-2026-12-15/`; os arquivos das entregas anteriores não são sobrescritos. `make validar-portal` e `make inspecionar-portal` continuam disponíveis para a regressão funcional e visual de OS.

O cluster utiliza `artefatos/kubernetes/kubeconfig`; os comandos Make não modificam o contexto Kubernetes pessoal. Ferramentas ficam em `artefatos/ferramentas/bin`. `make parar-k8s` para os containers dos três nós e mantém seus volumes. `make subir-k8s` retoma o cluster e reaplica os manifestos. Não é necessário executar `kind delete cluster`, `docker volume prune` ou `make derrubar` para encerrar esta entrega.

### Acesso e credenciais

- Gateway/Swagger: `https://localhost:18443/docs`. O certificado autoassinado está em `artefatos/kubernetes/segredos/tls.crt`; os roteiros Python confiam explicitamente nele.
- Rotas comerciais no kind exigem JWT RS256. Execute `make token-sd`; o token público de dez minutos fica em `artefatos/kubernetes/segredos/token-demo`. No Swagger, use **Authorize** e informe seu conteúdo. Não publique o token em exemplos, prints ou commits.
- Jaeger: `https://localhost:18443/jaeger/`. Usuário `acmetech`; senha no mesmo arquivo do Grafana.
- Prometheus: `https://localhost:18443/prometheus/`. Usuário `acmetech`; senha em `artefatos/kubernetes/segredos/grafana-admin`.
- Grafana: `http://localhost:13000/d/acmetech-sd`. Mesmo usuário e senha local; dashboard provisionado automaticamente.
- Os endpoints Compose continuam nas portas habituais, publicados em `127.0.0.1`. A chamada interna de OS à inferência mantém o contrato local.

Para localizar uma operação, use o `trace_id` do cabeçalho `traceparent` ou de `integracao.json`:

```bash
make logs-k8s RASTRO=identificador_do_rastro
```

### Espaço e recuperação operacional

Confira a partição usada pelo Docker, além da partição do repositório. O preparo exige 25 GiB livres para criar um cluster e 4 GiB para retomar o existente, além de 8 GiB de RAM disponível. Esses valores são verificações preventivas, não quotas nem garantia de dimensionamento para outras máquinas.

Um incidente real de disco interrompeu o Kafka do Compose durante a validação. A recuperação preservou os volumes, removeu apenas imagens intermediárias desta sessão e caches sem uso nos nós e retomou o Kafka original. O procedimento passou a carregar imagens apenas onde utilizadas; logs de SD/Kafka no Compose têm rotação. Evidência em [incidente-disco.json](entregas/sd-final/incidente-disco.json). Não execute limpezas globais ou exclusão de volumes como procedimento padrão.

Se o broker parar após falta de espaço, restaure espaço suficiente antes de `docker compose start kafka`; confira `docker compose ps`, `make regredir-compose-sd-final` e o portal. Em falhas do kind, use `make status-k8s`, `make logs-k8s` e os eventos do namespace. Credenciais persistentes não devem ser regeneradas ou alteradas isoladamente: MongoDB, Kafka e clientes precisam de atualização coordenada.


### Complementação obrigatória U01–U07 — 15/12

Pedidos é o único proprietário do MongoDB comercial. Gateway e consumidor usam sua API interna, com timeout. O histórico pode ser consultado em `GET /v1/historico/{requisicao_id}`; para lotes, use o UUID do lote. Redis mantém probabilidades derivadas por modelo/atributos durante 300 segundos e é dispensável para a inferência. O Jaeger recebe spans OpenTelemetry; seus dados são voláteis e devem ser capturados antes de reiniciar ou saturar a retenção.

`make subir-k8s` renova os JWT internos de 24 horas e reinicia os serviços. A chave privada permanece no host, fora do Secret. Não altere isoladamente as credenciais dos bancos persistentes. A [decisão](adr/007-fronteiras-cache-jwt-e-traces.md) registra os limites de segurança e cache.

```bash
make validar-sd-final
make coordenacao-sd-final
make carga-sd-final
make falhas-sd-final
node scripts/capturar_sd_final.cjs
```

Execute os ensaios sequencialmente. As falhas são induzidas exclusivamente no kind e restauradas em `finally`. A validação de coordenação pausa temporariamente os consumidores; a fila permanece persistida. `make validar-sd-final` coleta um trace novo antes da inspeção no Jaeger. Capturas exigem Chrome e Node com `ws`; a plataforma não depende deles.

Para reproduzir a plataforma integrada em clone limpo:

```bash
cp -n .env.example .env
make subir
make subir-id                       # constrói a imagem Spark antes de usar a mesma imagem no portal
make gerar-comercial PYTHON_COMERCIAL='docker compose run --rm --no-deps ferramentas-sd python' DADOS_COMERCIAIS=/dados/comercial/desenvolvimento
make publicar-comercial
make pipeline-id
make subir-os
make integrar-sd
make validar-portal
```

Os Parquets comerciais são gerados e publicados por perfil/versão/instância; não são incluídos no Git. Não execute treinamento para reproduzir SD: o pipeline validado já é versionado. Um ambiente vazio precisa do processamento industrial para disponibilizar Gold ao portal/OS. Os volumes do Compose e do kind são independentes. `make parar` e `make parar-k8s` preservam os dados.

Evidências atuais e roteiro PDF: [material-relatorio.md](entregas/sd-final/material-relatorio.md). A análise AWS atende exclusivamente U04 e não altera a decisão de execução local.


**Limite confirmado no clone limpo:** SD, geração/publicação comercial, Spark, Airflow, portal industrial e pipeline Bronze/Silver/Gold foram reproduzidos. A precificação de OS utiliza o snapshot científico histórico: uma Gold recém-gerada tem outro manifesto e seu hash é recusado por `make integrar-os`; o catálogo do portal de OS também depende dos objetos comerciais históricos. Não substituir o snapshot ou remover a validação para contornar esse limite. A instalação original, seus objetos e o portal com auditoria foram preservados. Consulte `clone-limpo.json` nas novas evidências para a falha real e as etapas aprovadas.

## ID — Entrega 3: operação do monitoramento

Pré-requisitos: Docker/Compose, `.env` local a partir de `.env.example`, portas de ID disponíveis e espaço para persistência. `make subir-id3` usa `docker-compose.yml` + `infra/compose.id3.yaml`, constrói a imagem base de ID e a imagem derivada de ID3. Os conectores Spark/Kafka são obtidos e conferidos por SHA-256 no build. A execução não baixa JARs.

Terminal 1, antes da apresentação:

```bash
make subir-id3
make testar-id3
make batch-id3
make integrar-id3
make interfaces
```

Abra o portal em `http://localhost:8083/#monitoramento`, Kafka UI em `http://localhost:8082` e Airflow em `http://localhost:8084`. A DAG adicional é `acmetech_industrial_id3`; a DAG da Entrega 2 permanece disponível. O batch mantém o cenário original e acrescenta uma tarefa PTAX complementar. A falha da API gera um estado explícito, sem impedir o sucesso das etapas industriais.

Terminal 2, durante a demonstração:

```bash
make anomalia-id3          # Copie evento_id; filtre M-01 e S-01-TEMP na nova aba
make atualizar-cambio-id3  # Consulta real ao Banco Central e persistência complementar
make falha-api-id3         # Simula erro só no cliente PTAX; mostra cache_fallback
make qualidade-id3        # Envia medida textual; mostra motivo de rejeição
make demo-id3             # Consulta estado, leituras, janelas, alertas e qualidade
```

O painel atualiza a cada 5 s. A leitura por máquina e o trigger também começam em 5 s; não são garantias de latência máxima. A janela de 1 min usa tempo de evento e saída `update`, portanto aparece antes do fechamento. O watermark tolera inicialmente 2 min. Uma medida fora da faixa gera alerta antes da filtragem das médias; um erro estrutural vai para quarentena.

Os tópicos `acmetech.industrial.telemetria.v1` e `acmetech.industrial.alertas.v1` são criados explicitamente, com três partições e chave por máquina. Kafka comercial não é alterado. `configs/streaming-industrial-v1.json` versiona os parâmetros; o simulador aceita `--rodadas`, `--intervalo`, `--semente`, `--taxa-anomalias` e `--execucao`. A reprodução exata das medições requer os mesmos valores, ID de execução e índice; o horário real continua variável no modo contínuo. Exemplo de um ensaio adicional isolado por identificador:

```bash
docker compose -f docker-compose.yml -f infra/compose.id3.yaml --profile id --profile id3 exec -T simulador-id3 python -m industrial.id3.produtor --rodadas 3 --intervalo 5 --semente 7 --taxa-anomalias 0.2 --execucao exemplo-id3
```

Persistência nova: banco `acmetech_id3`, prefixos `bronze/industrial/streaming/v1/`, `silver/industrial/streaming/v1/`, `quarentena/industrial/streaming/v1/` e `gold/industrial/enriquecimento-ptax/v1/`. Checkpoints, intermediários e cache PTAX ficam em `artefatos/id3/estado`, no disco de `/home`, fora do Git. O gabarito fica na coleção `gabarito`; o detector não o consulta. Não remova essa persistência para tentar corrigir offsets. Os snapshots industriais v1 e os dados de OS não são sobrescritos.

```bash
make retomar-id3       # Reinício apenas de ID3; prova reentrega e IDs persistentes
make reproduzir-id3   # Árvore modificada copiada para projeto novo e portas próprias
make parar-id3        # Para só simulador e streaming; mantém portal, batch e todos os dados
```

O teste limpo exige inicialmente 18 GiB livres no disco do repositório devido às reservas do SeaweedFS 3.79; ao encerrar o projeto, libera somente a reserva além do fim dos arquivos temporários, preservando tamanhos e hashes. O teste limpo cria diretório ignorado em `artefatos/entrega-3/`, cópia dos fontes atuais sem `.env`, persistência própria e portas 28081–28084, 28333, 28888, 29092, 29333 e 37017. Parte de `.env.example` e não executa SD ou OS. O projeto temporário é parado ao terminar; seus dados não são apagados. Não execute os testes de falha e a demonstração simultaneamente. As evidências novas vão a `docs/entregas/entrega-3/`; os alvos antigos que escrevem em `entrega-2/` não são usados por ID3.

Para inspeção:

```bash
docker compose -f docker-compose.yml -f infra/compose.id3.yaml --profile id --profile id3 logs --tail 30 streaming-id3 simulador-id3
docker compose exec -T mongodb mongosh --quiet --username "$USUARIO_MONGO" --password "$SENHA_MONGO" --authenticationDatabase admin --eval 'db.getSiblingDB("acmetech").industrial_maquinas.findOne({maquina_id:"M-01"})'
```

O segundo comando exige variáveis exportadas no terminal; use as credenciais locais do `.env`, sem registrá-las em evidências. Consulte [resumo e limitações](entregas/entrega-3/resumo.md) e [roteiro de apresentação](entregas/entrega-3/roteiro-demonstracao.md). O relatório final e o roteiro estão revisados e versionados na tag `entrega-3`; apresentação ao vivo, vídeo de contingência e envio no Canvas permanecem pendentes.
