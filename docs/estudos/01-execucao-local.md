# 1. Docker, Docker Compose e Makefile

## Docker

### Fundamentação

Container é um processo isolado que usa o kernel do host; imagem é o conjunto de camadas e metadados usado para iniciá-lo. Containers não equivalem a máquinas físicas independentes. O filesystem gravável do container pode ser descartado, por isso dados persistentes exigem volumes. Referências oficiais: [containers](https://docs.docker.com/get-started/docker-overview/) e [volumes](https://docs.docker.com/engine/storage/volumes/).

### Aplicação e arquivos

A [imagem de SD](../../sd/Dockerfile) usa Python 3.13.5, instala [dependências fixadas](../../sd/requirements-lock.txt) e inclui o modelo experimental. Gateway, inferência e consumidor reutilizam a imagem, mas executam processos independentes por comandos diferentes. Isso não transforma os três serviços em um único processo. A imagem da [Fundação](../../pipelines/Dockerfile) continua separada, preservando a entrega anterior.

`PYTHONPATH` permite importar os módulos; limites de threads numéricas evitam multiplicação de threads da regressão em um host compartilhado. A [.dockerignore](../../.dockerignore) exclui `.env`, grandes bases, ambientes virtuais e Git do contexto de construção. Os assets do Swagger são baixados e verificados por hash na construção, não durante uma requisição.

### Roteiro

1. Execute `make subir` e `make interfaces`.
2. Compare os comandos de `docker compose -f docker-compose.yml -f docker-compose.sd.yml ps -a` com os `CMD`/`command` dos arquivos.
3. Execute `make logs SERVICO_LOG=inferencia`; identifique carregamento do modelo e requisições HTTP. Interromper a visualização com Ctrl+C não encerra o serviço.
4. Execute `make parar` e depois `make subir`. Consulte um lote anterior: o estado está no volume do MongoDB, não no container da API.

### Perguntas para apresentação

- Por que a mesma imagem pode executar três serviços independentes?
- O que se perde ao remover um container e o que permanece no volume?
- Por que três containers no mesmo notebook não demonstram tolerância à falha física do host?
- Qual a diferença entre retreinar o pipeline e reconstruir a imagem que contém o mesmo artefato?

## Docker Compose

### Fundamentação

Compose descreve serviços, redes, volumes, dependências e configuração de uma aplicação. O DNS da rede local resolve nomes de serviços; uma porta interna não é necessariamente publicada no host. Dependência de inicialização e health check não substituem tratamento de falhas durante a operação. Referências: [modelo Compose](https://docs.docker.com/compose/intro/compose-application-model/) e [ordem de inicialização](https://docs.docker.com/compose/how-tos/startup-order/).

### Aplicação e arquivos

[docker-compose.yml](../../docker-compose.yml) mantém a Fundação. [docker-compose.sd.yml](../../docker-compose.sd.yml) acrescenta Kafka/KRaft, inicialização do tópico, APIs, consumidor, Kafka UI e ferramentas. Os arquivos são combinados pelo `COMPOSE_SD` do Makefile. `kafka-init` é um processo de configuração que termina com código zero; não é um broker adicional.

O gateway chama `http://inferencia:8000` pela rede Docker. O navegador usa `http://localhost:8080/docs`. Kafka anuncia `kafka:9092` aos containers e `localhost:19092` aos clientes no host. Confundir esses endereços pode permitir conectar ao bootstrap e falhar ao obter metadados do broker. Kafka é limitado a 1 GiB, APIs/consumidor a 512–768 MiB e Kafka UI a 512 MiB; não são requisitos mínimos universais.

### Roteiro

1. Compare `make -n subir` com `docker compose -f docker-compose.yml -f docker-compose.sd.yml config --services`.
2. No Compose, encontre `depends_on`, `healthcheck`, `ports`, `mem_limit` e `dados_kafka`.
3. Abra Kafka UI e confirme um cluster, um broker e o tópico comercial com três partições.
4. Observe `make logs SERVICO_LOG=gateway` durante `make demo-sd`.

### Perguntas para apresentação

- Por que `localhost` dentro do gateway não identifica o container de inferência?
- Por que a API precisa de timeout mesmo com `depends_on`?
- Qual a função do controller no KRaft e por que um broker único limita a resiliência?
- Como preservar a Fundação ao acrescentar uma composição de serviços?

## Makefile

### Fundamentação

Make executa receitas e relaciona alvos/pré-requisitos. Alvos `.PHONY` representam ações, não arquivos a produzir. Variáveis de linha de comando parametrizam receitas. Referência oficial: [manual GNU Make](https://www.gnu.org/software/make/manual/make.html), seções sobre alvos phony, variáveis e receitas.

### Aplicação e arquivos

O [Makefile](../../Makefile) centraliza a composição dos ambientes, testes, demonstração e publicação de dados. `make` sem argumentos executa `help`. `testar` seleciona a Fundação na imagem antiga; `testar-sd` executa toda a suíte na imagem SD. `integrar-sd` exige serviços saudáveis. `treinar-comercial` inclui avaliação, mas não é parte da subida dos serviços: servir o modelo não dispara treinamento.

### Roteiro

1. Compare `make help` e `make -n demo-sd`; explique a receita sem executá-la ainda.
2. Execute `make testar`, `make testar-sd` e `make demo-sd`.
3. Consulte `make interfaces`. Para gerar outra base, escolha diretório novo em `DADOS_COMERCIAIS`; o gerador recusa sobrescrita.
4. Localize `make parar` e `make derrubar`: somente o segundo usa `down -v`.

### Perguntas para apresentação

- Por que declarar `subir` como `.PHONY`?
- Como uma variável altera o perfil sem modificar a receita?
- Qual o efeito de um comando de teste terminar com código diferente de zero?
- Por que não existem alvos de Spark, kind ou otimização neste checkpoint?
