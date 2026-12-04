# SD — Checkpoint 2, 04/12/2026

## Escopo e arquitetura

Entrega local de gateway, inferência síncrona FastAPI e lotes assíncronos Kafka, com consumidor independente, persistência MongoDB, interfaces administrativas e dados comerciais no SeaweedFS. A Fundação, as máquinas/SKUs e o [modelo experimental](../../modelos/aceite-v1/) foram preservados; não houve retreinamento.

| Componente | Responsabilidade |
| --- | --- |
| Gateway | Contrato público, Swagger local, inferência HTTP, submissão e consulta de lotes |
| Inferência | Carregamento do pipeline e predição individual/vetorizada; integridade e dependências verificadas |
| Kafka/KRaft | Transporte de referências de lotes comerciais, três partições e armazenamento persistente |
| Consumidor | Chamada ao mesmo serviço de inferência, persistência do resultado e commit posterior |
| MongoDB | Conteúdo dos lotes, outbox, estados, resultados e quarentena de mensagens inválidas |
| SeaweedFS | Parquets comerciais versionados, cenários independentes e manifesto reconciliado |
| Kafka UI / Mongo Express / Filer / Master | Inspeção local dos tópicos, documentos, objetos e volumes |

O [Compose padrão](../../docker-compose.yml) reúne Fundação e SD. Gateway, inferência e consumidor usam [Dockerfile do gateway](../../sd/docker/gateway/Dockerfile), [da inferência](../../sd/docker/inferencia/Dockerfile) e [do consumidor](../../sd/docker/consumidor/Dockerfile), respectivamente. As imagens usam Python 3.13.5, dependências fixadas em [requirements-lock.txt](../../sd/requirements-lock.txt) e uma thread numérica. Os limites dos serviços novos somam aproximadamente 3,25 GiB de memória para APIs, consumidor, Kafka e Kafka UI, além da Fundação; os limites não representam consumo reservado ou requisito mínimo. A execução utilizou um host com 31 GiB totais e aproximadamente 18 GiB disponíveis no início. Não há AWS, Spark, Airflow, Kubernetes, solver ou interface final de precificação nesta entrega.

## Auditoria final

A [auditoria em clone limpo](auditoria-checkpoint-2/README.md) validou o empacotamento corrigido, os 53 testes, os fluxos reais e a persistência após parada normal, sem reiniciar ou apagar os volumes originais. O Compose padrão inicializa a plataforma completa e cada serviço Python de SD possui Dockerfile próprio. As evidências abaixo preservam a execução inicial; a auditoria acrescenta registros separados.

## Reprodução

Na raiz do repositório, prepare Docker/Compose v2, Make e `.env` conforme o [runbook](../runbook.md). A primeira construção baixa imagens, dependências e Swagger UI fixados; a execução das APIs/Swagger usa assets locais e dispensa CDN.

```bash
cp -n .env.example .env
make help
make subir
make interfaces
make logs SERVICO_LOG=gateway
```

Também é possível iniciar com `docker compose up --build`, sem arquivos adicionais `-f`; `make subir` é a interface operacional recomendada. O arquivo `.env` é ignorado e opcional para os padrões locais; `.env.example` é versionado. Aguarde `http://localhost:8080/health/ready` retornar 200. A subida não retreina o modelo nem gera automaticamente as bases comerciais grandes. O tópico é criado pelo serviço `kafka-init` de forma repetível. `make parar` encerra preservando MongoDB, SeaweedFS e Kafka; `make derrubar` apaga os três volumes.

```bash
make testar
make testar-sd
make integrar-sd
make demo-sd
```

`testar` executa o teste da Fundação em seu container original; `testar-sd` executa toda a suíte incluindo os testes anteriores. `integrar-sd` usa HTTP, Kafka e MongoDB reais e verifica interfaces; não usa mocks para substituir serviços. `demo-sd` mede chamadas síncronas e lote, com comparação por cotação. Ambos registram JSONs pequenos em `docs/entregas/`; bases e predições por linha permanecem fora do Git.

O ensaio de falhas executa Docker pelo host e exige o ambiente Python de SD:

```bash
python3 -m venv .venv-sd
.venv-sd/bin/python -m pip install -r sd/requirements-lock.txt
make validar-falhas-sd PYTHON_SD=.venv-sd/bin/python
```

Esse comando para e restaura inferência, consumidor, Kafka e MongoDB, um de cada vez, sem apagar volumes. Execute sem outra demonstração concorrente. Na execução registrada foi usado `/tmp/acmetech-sd-venv/bin/python`; não foi necessário modificar a `.venv` anterior.

## Contrato de inferência

`POST /v1/inferencias` no gateway:

```json
{
  "cotacao_id": "DEMO-001",
  "cliente_id": "CLI-00000",
  "instancia_id": 0,
  "sku": "SKU-100",
  "unidade_fabril_id": "MATRIZ",
  "quantidade": 80,
  "preco_candidato": 22.0,
  "preco_referencia": 22.0,
  "segmento": "Fabricantes de engenhocas",
  "historico_aceite": 0.5,
  "key_account": true
}
```

`requisicao_id` é UUID opcional, gerado se ausente e devolvido na resposta. A resposta contém IDs de cotação/cliente/instância, fábrica, probabilidade, `modelo_id` e `modelo_sha256`. Quantidade deve ser inteira positiva; preços e razão devem ser positivos/finitos; histórico é `[0,1]` ou nulo para cliente sem desfechos anteriores. Campos desconhecidos são rejeitados. SKU-100 é inelegível na Filial 02 e SKU-300 na Filial 01. A fábrica permanece parâmetro, sem seleção automática.

O preço relativo é calculado como `preco_candidato / preco_referencia`, reutilizando `comercial.modelo.validar_atributos` e `prever_probabilidade`. O histórico é fornecido pelo chamador: o serviço não recalcula dados comerciais nem pode certificar a causalidade de um valor arbitrário recebido. Contextos fora do domínio experimental exigem avaliação adicional; a validação de tipos não comprova validade comercial de extrapolação.

O pipeline servido é `aceite-1.0.0-3e8331132154`, com SHA-256 `3e833113215405c50cdf7aa19e8b3f3e4115f0b9ca80d953253d7d47cb0240ec`. O indicador Key Account pode ser recebido, mas o artefato selecionado não o utiliza. A inicialização verifica hash, versões de bibliotecas, código comercial e atributos declarados nos metadados.

| Situação | HTTP |
| --- | --- |
| Predição válida | 200 |
| Entrada ou fábrica inválida | 422 |
| Serviço de inferência desconectado ou indisponível | 503 |
| Timeout da inferência | 504 |
| Resposta de inferência incompatível | 502 |

Timeout configurável padrão de 10 s por operação HTTP. A função de erro preserva a distinção entre indisponibilidade e recusa comercial: não retorna probabilidade zero para mascarar falha.

## Lotes, correlação e reentrega

`POST /v1/lotes` recebe `{"lote_id":"UUID", "cotacoes":[...]}` e retorna 202 com o estado persistido. Sem UUID, um novo é criado. Para repetir uma submissão idempotente, reutilize o UUID e o mesmo conteúdo; conteúdo diferente retorna 409. O limite é 100 cotações, com `(instancia_id, cotacao_id)` único dentro do lote. Lotes distintos podem simular preços para a mesma cotação, sem representar novos pedidos industriais.

Consulte `GET /v1/lotes/{lote_id}`; UUID válido inexistente retorna 404. Estados: `pendente_publicacao`, `na_fila`, `processando`, `aguardando_retentativa`, `concluido` e `falhou`. Resultados preservam cotação/instância/cliente/fábrica, UUID de correlação e versão do modelo.

A outbox está embutida no documento MongoDB. O dispatcher publica referência no tópico `acmetech.comercial.inferencia.lotes.v1`, com versão de schema, UUID e hash. Não há tópico industrial implementado ou mistura com a futura telemetria. O produtor é idempotente e espera confirmação; falha antes de marcar publicação pode repetir a mensagem. O consumidor precisa adquirir posse temporária com token e só confirma o offset após persistência. Resultado concluído não é recalculado na reentrega.

MongoDB e Kafka não compartilham transação distribuída. A garantia demonstrada é transporte com possibilidade de reentrega e efeito lógico idempotente do lote, não exatamente uma vez em toda a infraestrutura. Mensagens inválidas, inclusive valores nulos Kafka, são colocadas em quarentena MongoDB antes do commit; a integração real demonstrou esse caso. Falha na persistência mantém a mensagem sem confirmação.

São previstas até 15 tentativas de inferência, intervalo de 2 s, posse de pelo menos 30 s e `max.poll.interval.ms=300000`. Após falha terminal persistida, `POST /v1/lotes/{id}/reprocessar` recoloca o mesmo conteúdo na outbox; o contador de tentativas reinicia para essa nova rodada. O teste unitário cobre o limite; o ensaio real demonstrou falha transitória e retomada.

## Dados comerciais no Lakehouse

Para bases já geradas nos caminhos padrão:

```bash
make publicar-comercial PERFIL_COMERCIAL=desenvolvimento
make publicar-comercial PERFIL_COMERCIAL=experimental
```

Em uma instalação nova, gere antes cada perfil com `make gerar-comercial`, usando o ambiente Python e as instruções da [etapa offline](../resultados/aceite-v1.md). Não gere 5 milhões para esta reprodução. A publicação não treina nem altera o modelo.

O prefixo é `bronze/comercial/versao=<gerador>/perfil=<perfil>/dataset=<hash>/`. Cada `instancia=NNNN/cotacoes.parquet` preserva seu cenário. `clientes.parquet`, configuração, manifesto original e `manifesto-lakehouse.json` identificam perfil, versão, hashes e contagens. O último manifesto é escrito após releitura/reconciliação dos objetos. Publicação parcial sem ele não é considerada concluída.

Foram publicados e reconciliados 10.000 cotações em uma instância e 500.000 em 50 instâncias. As bases não são somadas como demanda industrial única. Evidências: [desenvolvimento](publicacao-desenvolvimento.json) e [experimental](publicacao-experimental.json). Não há capacidade fabril validada para as filiais nem Silver/Gold implementadas.

## Evidências de execução

[Integração real](integracao-sd.json), [demonstração](demo-sd.json), [falhas e recuperação](falhas-sd.json) e [ambiente e testes](validacao-sd.json) registram a validação inicial, preservada; a auditoria final registra a reprodução do empacotamento corrigido em diretório próprio. Os valores medidos não constituem SLA ou benchmark estatístico; são amostras locais em host compartilhado. Mediana/p95/p99 incluem a primeira chamada da amostra, sem aquecimento formal.

A suíte final aprovou **53 testes**, incluindo os 27 anteriores, em 2,28 s no container SD, com um aviso de depreciação do TestClient. O [relatório JUnit](junit-sd.xml) preserva os casos executados. O teste original da Fundação também foi executado separadamente em sua imagem, com um teste aprovado. Os ensaios reais de integração e falhas passaram sem substituição dos serviços por mocks.

| Execução | Mediana síncrona (ms) | p95 (ms) | p99 (ms) | Lote ponta a ponta (ms) | Trabalhador antes da gravação (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Integração | 7,405 | 8,691 | 19,991 | 1.621,007 | 10,510 |
| Demonstração | 11,171 | 57,729 | 58,351 | 811,456 | 8,527 |

A diferença máxima entre as probabilidades foi `5,55 × 10⁻¹⁷`, abaixo da tolerância `10⁻¹²`. O resultado e o contador do lote permaneceram únicos após reentrega, com offset confirmado 4 após mensagem no offset 3. As quatro interfaces administrativas responderam HTTP 200. O ensaio final retomou o lote após a volta da inferência em aproximadamente 1,88 s, com duas tentativas; esse tempo inclui espera do roteiro e não é garantia de recuperação.

O roteiro mede 20 chamadas síncronas para latência e compara outras 20 cotações, com SKUs, preços, quantidades, históricos e instâncias variados, entre fluxos. O tempo ponta a ponta do lote inclui persistência, espera da outbox/fila, inferência e polling de consulta. `processamento_ms` mede o trabalhador até antes da gravação final; não inclui o tempo da própria escrita MongoDB. Consulte os JSONs para valores exatos.

A reentrega é verificada publicando novamente a referência e esperando o offset confirmado do grupo superar o da nova mensagem, antes de conferir resultado e contador únicos. UUID repetido com conteúdo alterado retorna 409. O ensaio real confirmou HTTP 503 com inferência parada, retomada do lote, consumo após reinício do consumidor, publicação após retomada Kafka e persistência de resultados após reinício MongoDB. A inferência síncrona continuou respondendo quando Kafka ou MongoDB estavam parados. O mapeamento 504 foi verificado por teste unitário, sem ensaio real de atraso artificial.

## Interfaces e apresentação

| Interface | Endereço |
| --- | --- |
| Gateway / Swagger local | http://localhost:8080/docs |
| Saúde agregada de SD | http://localhost:8080/health/ready |
| Kafka UI | http://localhost:8082 |
| Mongo Express | http://localhost:8081 |
| SeaweedFS Filer | http://localhost:8888 |
| SeaweedFS Master | http://localhost:9333 |

Roteiro de apresentação: explicar os dois processos HTTP; enviar cotação no Swagger; executar `make demo-sd`; localizar o UUID no Kafka UI/Mongo Express; consultar o lote; abrir Parquet/manifesto no Filer; explicar reentrega e falhas pelas evidências. O [guia progressivo](../estudos/README.md) relaciona teoria oficial, código, exercícios e perguntas.

## Limitações e próximos marcos

Broker único, fator de replicação 1, MongoDB standalone e containers no mesmo host não comprovam alta disponibilidade física. Há autenticação local de demonstração na Fundação; hardening, segurança ampliada, Kubernetes/HPA e Prometheus/Grafana ficam na entrega final de SD. A imagem gera um aviso de depreciação do TestClient/AnyIO nos testes, sem falhas funcionais.

O volume persiste entre reinícios; backup/restauração após perda do host, retenção operacional, lotes maiores, autenticação das APIs e contratos industriais ainda exigem trabalho. Não há Spark, Airflow, CPV, solver, Kubernetes ou interface final antecipados. A meta interna continua 06/12/2026 para conclusão integral das três disciplinas, com os prazos oficiais preservados no [roadmap](../roadmap.md).
