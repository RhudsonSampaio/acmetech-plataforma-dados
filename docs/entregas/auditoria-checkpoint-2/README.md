# Auditoria final — Checkpoint 2 de SD, 04/12/2026

## Resultado e correções

A reprodução em clone limpo aprovou 53 testes, o teste separado da Fundação e os fluxos reais síncrono/assíncrono. Inicialização, interfaces, reentrega, quarentena e persistência após parada normal foram verificadas. O escopo funcional do checkpoint não foi ampliado e o modelo não foi retreinado.

A auditoria identificou e corrigiu dois problemas de empacotamento:

- O arquivo padrão executava apenas a Fundação; SD exigia outro `-f`. Agora `docker-compose.yml` contém os serviços necessários e `docker compose up --build` inicializa a plataforma. O arquivo `docker-compose.sd.yml` permanece vazio apenas para compatibilidade com os comandos antigos.
- Gateway, inferência e consumidor utilizavam um único Dockerfile. Agora possuem Dockerfiles próprios em `sd/docker/<servico>/Dockerfile`, mantendo as dependências fixadas, o pipeline e as camadas de construção comuns. A Fundação usa `pipelines/Dockerfile`; as ferramentas usam `sd/Dockerfile`. Componentes de infraestrutura usam suas imagens de distribuição, sem Dockerfiles artificiais no repositório.

Foram removidos nomes globais fixos de containers e parametrizadas as portas do host, permitindo auditoria em outro projeto sem colisão. O Makefile segue como interface principal e `make interfaces` lê as portas efetivamente configuradas no Compose. O `.env` continua ignorado; `.env.example` é versionado e contém os parâmetros locais. Os padrões permitem iniciar sem `.env`.

## Ambiente realmente utilizado

O commit de código auditado foi `f52ef3e4bf478e30f0e2d652e6d1111372c8c065`, clonado por Git local com `--no-local`, sem copiar arquivos ignorados. A árvore estava limpa antes da execução e não continha `.env`, `.venv` ou bases em `artefatos/`. O host e o cache Docker já existiam: não se declara uma reinstalação do sistema operacional nem download de todas as camadas sem cache.

A cópia usou o projeto `acmetech-auditoria-cp2-20261204`, rede e volumes novos. Somente as portas foram alteradas para coexistir com a plataforma original:

```bash
git clone --no-local /caminho/para/acmetech-plataforma-dados /tmp/acmetech-auditoria-checkpoint-2
cd /tmp/acmetech-auditoria-checkpoint-2
export COMPOSE_PROJECT_NAME=acmetech-auditoria-cp2-20261204
export PORTA_MONGO=27018 PORTA_S3=28333 PORTA_FILER=28888 PORTA_MASTER=29333
export PORTA_MONGO_EXPRESS=28081 PORTA_GATEWAY=28080 PORTA_KAFKA_UI=28082 PORTA_KAFKA=29092
docker compose up --build -d
make interfaces
make testar
make testar-sd
make integrar-sd
make demo-sd
make inspecionar
```

Em uma máquina sem conflitos, basta clonar a `main` publicada e executar `make subir` ou `docker compose up --build`; não são necessários esses parâmetros de isolamento. O modo `-d` usado na auditoria apenas deixa os containers em segundo plano. A subida não depende de bases comerciais locais nem de ambiente virtual no host. `make interfaces` utiliza Python 3 padrão, sem bibliotecas adicionais; geração/treinamento offline seguem seus pré-requisitos documentados.

## Evidências

| Verificação | Resultado |
| --- | --- |
| Fundação em sua imagem | 1 teste aprovado, 0,37 s |
| Suíte completa | 53 testes aprovados, 2,30 s; um aviso de depreciação TestClient/AnyIO |
| Inferência válida / inválida | HTTP 200 / 422 |
| Lote e consulta | Conclusão e resultados persistidos, com correlação por cotação/instância |
| Probabilidades dos dois fluxos | Diferença máxima `5,55 × 10⁻¹⁷`, tolerância `10⁻¹²` |
| Reentrega | Offset confirmado após reentrega e um único processamento lógico |
| Mensagem Kafka nula | Quarentena persistida |
| Interfaces administrativas | Mongo Express, Filer, Master e Kafka UI retornaram HTTP 200 |
| Parada e retomada | Mesmo lote concluído e três volumes nomeados preservados |
| Plataforma original | Mesmos IDs/instantes de inicialização dos 10 containers e mesmas identidades dos três volumes nomeados |

A amostra de integração teve mediana síncrona de 7,470 ms, p95 de 10,127 ms e lote de 20 cotações em 812,687 ms. A demonstração mediu mediana de 8,881 ms e lote em 205,372 ms. São amostras locais, com espera de fila/outbox e polling, sem aquecimento formal ou interpretação como SLA.

Arquivos: [registro da auditoria](auditoria.json), [JUnit](junit-sd.xml), [integração real](integracao-sd.json), [demonstração](demo-sd.json) e [retomada](retomada.json). O registro inclui hashes do código/configuração, Dockerfiles, portas, comandos, identidades dos containers/volumes originais e o estado da tag antes da publicação. Evidências anteriores permanecem no diretório pai.

A parada foi executada com `make parar`, sem `-v`, seguida de nova subida e consulta ao lote. Ao final, apenas a cópia de auditoria foi encerrada; seus volumes foram mantidos. A plataforma original continuou em execução e não foi reiniciada. Não foram executados `down -v`, exclusão de volumes ou limpeza global do Docker.

## Versionamento

A consulta remota inicial confirmou `checkpoint-2` ausente no GitHub. A tag local anterior apontava para `5f9e1c39169ec8aebc5da944e2df8959665b27c8`. Seu objeto e destino foram registrados na evidência. O alinhamento ao commit final auditado aplica-se apenas à tag local ainda não publicada; a publicação deve ser sem força e recusada se outra tag tiver surgido no remoto. `entrega-1` permanece preservada.

O commit final das evidências deve manter o mesmo código/configuração validado no clone, verificado pelo fingerprint registrado. A confirmação de publicação é feita pelos refs remotos de `main` e `checkpoint-2`, após o push, sem confundir criação local com publicação no GitHub.
