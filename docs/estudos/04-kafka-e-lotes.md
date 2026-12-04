# 4. Kafka e processamento assíncrono

## Fundamentação

Kafka mantém logs particionados. O offset identifica a posição de uma mensagem na partição; um grupo de consumidores registra o progresso por partição. Ordem dentro de uma partição não implica ordem global. KRaft administra metadados por controllers, dispensando ZooKeeper. Referências oficiais: [design Kafka 3.9](https://kafka.apache.org/39/design/design/), [KRaft](https://kafka.apache.org/39/operations/kraft/) e [cliente Python Confluent](https://docs.confluent.io/kafka-clients/python/current/overview.html).

A confirmação do produtor indica aceitação pelo broker conforme sua configuração. O commit do consumidor registra progresso de consumo. Nenhum dos dois, isoladamente, torna uma escrita externa no MongoDB exatamente uma vez. Referência adicional: [configuração de consumidor](https://kafka.apache.org/39/configuration/consumer-configs/).

## Aplicação específica

[docker-compose.sd.yml](../../docker-compose.sd.yml) executa Apache Kafka 3.9.0 em um broker/controller, três partições e fator de replicação 1. O volume `dados_kafka` preserva o log entre reinícios. Isso permite demonstrar persistência/retomada local, sem alegar alta disponibilidade de broker ou falha física independente.

O tópico `acmetech.comercial.inferencia.lotes.v1` contém referências a lotes, com versão do esquema, UUID e hash. O conteúdo completo está no MongoDB. A chave é o UUID, mantendo reentregas do mesmo lote na mesma partição. A futura telemetria industrial terá contrato/tópico próprios; este checkpoint não publica leituras de fábrica no Kafka.

[Kafka UI v0.7.2](https://github.com/provectus/kafka-ui/tree/v0.7.2) fornece inspeção do cluster, tópicos, mensagens e grupos. É uma interface administrativa; não é consumidor de resultados para o processo comercial nem interface final de precificação.

## Arquivos e funções

| Arquivo / função | Responsabilidade |
| --- | --- |
| `sd/repositorio.py::criar` | Persistir conteúdo, hash, estado e intenção de publicação em um documento |
| `sd/mensageria.py::despachar_pendentes` | Ler intenções ainda não publicadas, enviar referência e marcar confirmação |
| `sd/mensageria.py::Publicador.publicar` | Usar produtor idempotente, aguardar delivery callback e devolver partição/offset |
| `sd/consumidor.py::processar_evento` | Adquirir posse, validar conteúdo, chamar inferência e persistir resultado ou falha |
| `sd/consumidor.py::consumir_mensagem` | Confirmar offset somente após resultado durável, falha terminal ou quarentena persistida |
| `scripts/integrar_sd.py` | Republicar referência e conferir avanço real do offset e ausência de duplicação |
| `scripts/validar_falhas_sd.py` | Parar e restaurar serviços com verificações e evidências |

O gateway usa uma **outbox embutida no documento do lote**: a intenção existe antes da publicação e é retomada se Kafka estiver indisponível. Há uma janela entre confirmação Kafka e marcação MongoDB que pode publicar novamente; o consumidor precisa ser idempotente mesmo com produtor idempotente.

O consumidor adquire posse temporária com token, chama o mesmo serviço de inferência do fluxo síncrono e grava todos os resultados atomicamente no documento. O commit Kafka vem depois. Falha entre persistência e commit provoca reentrega, que encontra o lote concluído e apenas confirma o progresso. A deduplicação é por UUID de lote e conteúdo; uma cotação pode aparecer em novas simulações/lotes sem ser um pedido industrial adicional.

Falha transitória libera a posse e mantém o offset sem confirmação. A configuração padrão limita a 15 tentativas de inferência, com intervalo de 2 s; esgotamento ou erro permanente grava `falhou` antes do commit. `POST /v1/lotes/{id}/reprocessar` recoloca lotes falhos na outbox, mantendo o conteúdo. Mensagens inválidas são registradas em `mensagens_rejeitadas` antes do commit; falha de persistência não autoriza descartá-las.

## Roteiro prático

1. Execute `make subir` e consulte a saúde do gateway. Abra Kafka UI em `http://localhost:8082`.
2. Localize o tópico comercial, as três partições e o grupo `acmetech-comercial-inferencia-v1`.
3. Execute `make demo-sd`. Relacione o UUID impresso com a chave da mensagem no Kafka UI e o `_id` no Mongo Express.
4. Consulte `GET /v1/lotes/{lote_id}` no Swagger; encontre correlação de cada cotação, instância, fábrica e versão do modelo.
5. Execute `make integrar-sd`. O roteiro envia uma segunda referência ao mesmo lote e espera o offset confirmado ultrapassar o da reentrega. Compare um único resultado lógico no MongoDB.
6. Em uma sessão exclusiva, execute o roteiro de falhas. Com consumidor parado, um lote fica na fila; com inferência parada, há retentativa; com Kafka parado, o documento aguarda publicação; com MongoDB parado, novas submissões recebem 503.
7. Leia os JSONs em `docs/entregas/` e explique a diferença entre tempo de inferência do lote e tempo total incluindo fila/outbox e polling do roteiro.

## Perguntas conceituais e práticas

- Qual diferença entre mensagem entregue, inferência concluída, resultado persistido e offset confirmado?
- Por que um produtor idempotente não elimina duplicatas de uma outbox?
- O que ocorreria se o consumidor confirmasse antes de persistir e caísse logo depois?
- Como o token impede um trabalhador antigo de sobrescrever o resultado após perda da posse?
- Por que três partições e um broker não fornecem três cópias independentes do log?
- O que pode acontecer ao reusar um UUID com preço diferente? Por que o gateway retorna 409?
- Como um teste demonstra que a reentrega foi realmente consumida, em vez de apenas aguardar dois segundos?
- Quais mudanças seriam necessárias para lotes muito grandes, múltiplos brokers e recuperação após perda do host?
