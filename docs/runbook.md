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

[Entrega específica](entregas/checkpoint-2.md), [evidências de integração](entregas/integracao-sd.json) e [guia de estudos](estudos/README.md) detalham contratos, comandos, estados, limitações e preparação para apresentação.

Portas podem ser alteradas pelas variáveis `PORTA_*` do `.env.example`. `make interfaces` lê a configuração efetiva do Compose. Para executar uma segunda cópia no mesmo host, use outro `COMPOSE_PROJECT_NAME` e portas livres; containers e volumes são nomeados por projeto. Não execute `down -v` no projeto original durante auditorias.
