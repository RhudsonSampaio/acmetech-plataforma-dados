# ADR-007: Persistência comercial, cache, JWT e traces distribuídos

* **Status:** Aceito; complementa o ADR-006.
* **Data:** 2026-12-15
* **Contexto:** A auditoria U01–U07 identificou acesso compartilhado ao banco comercial, ausência de histórico síncrono, cache e JWT, entrada sem controlador Ingress e correlação de logs sem spans exportados.

## Decisão

Pedidos é proprietário exclusivo do banco comercial: lotes, resultados, histórico síncrono, quarentena e outbox. Gateway e consumidor acessam sua API interna; apenas pedidos recebe a credencial MongoDB. As consultas de histórico assíncrono leem o resultado canônico do lote, evitando escrita dupla sem transação. A posse é adquirida atomicamente no MongoDB e protegida por token e prazo. Confirma-se o offset Kafka somente após persistir o resultado ou a quarentena. A entrega é ao menos uma vez, com deduplicação lógica por UUID/hash.

Redis armazena apenas a probabilidade calculada, com chave SHA-256 dos atributos do contrato e fábrica, prefixada pelo SHA-256 do modelo. Identificadores de transporte não entram no valor nem na chave; a resposta recompõe a correlação de cada solicitação. TTL de 300 segundos limita retenção e memória; a versão imutável invalida logicamente modelos anteriores. Mesmas entradas e modelo produzem o mesmo resultado, sem inconsistência de dados mutáveis. Cache-aside usa timeout de 100 ms e pausa de dois segundos após falha, recorrendo ao pipeline local. Redis é descartável, sem persistência; o histórico MongoDB é a fonte durável.

JWT RS256 protege as rotas comerciais no kind. Verificar assinatura, algoritmo permitido, emissor, audiência, expiração, início de validade, sujeito, identificador e escopo. Tokens públicos não autorizam rotas internas. A chave privada permanece no host, em arquivo ignorado 0600; somente a chave pública entra no ConfigMap. Tokens internos de 24 horas são renovados por `make subir-k8s`, junto do rollout; `make token-sd` emite token público de dez minutos. Não existe servidor OAuth2, cadastro de usuários ou renovação automática. O Compose preserva o modo de desenvolvimento confiável no loopback, sem exigir JWT das chamadas de OS.

OpenTelemetry SDK exporta spans por OTLP/HTTP para Jaeger local. Propagar o contexto W3C e a decisão de amostragem entre HTTP, outbox e Kafka; logs JSON usam os mesmos trace/span IDs. A amostragem padrão é 5%, respeitando a decisão do pai. Os testes enviam um contexto explicitamente amostrado. Jaeger mantém até 2.000 traces em memória: capturas e JSON versionados são as evidências permanentes.

Traefik implementa o controlador Kubernetes Ingress, com certificado local e IngressClass próprios. Nginx permanece responsável por limite de corpo/taxa e autenticação administrativa. RBAC do controlador permite descoberta de recursos e leitura de Secrets somente no namespace; serviços de negócio não recebem token Kubernetes. NetworkPolicies retiram acesso MongoDB de gateway e consumidor e autorizam apenas os fluxos necessários.

## Alternativas consideradas

| Alternativa | Decisão e consequência |
| --- | --- |
| Compartilhar o banco entre gateway e consumidor | Recusada: rompe a fronteira de dados. A API de pedidos acrescenta um salto HTTP e um ponto de indisponibilidade explícito. |
| Banco físico por processo | Desnecessário para componentes sem estado; pedidos tem uma única propriedade lógica e duas réplicas. |
| Cache local por réplica | Evitaria Redis, mas duplicaria armazenamento e não demonstraria falha do cache distribuído. |
| Token estático ou JWT HS256 | O token estático não atende ao requisito; RS256 evita compartilhar a chave de assinatura com verificadores. |
| OAuth2 completo, service mesh e cloud real | Fora do requisito mínimo; aumentariam operação e risco sem necessidade. |
| Logs correlacionados sem backend | Insuficientes para U07; Jaeger permite inspecionar relações de spans reais. |

## Consequências e validação

Permanecem os limites de um host físico, MongoDB/broker únicos, tráfego interno sem mTLS e credenciais acessíveis ao administrador do host. A inferência responde 503/504 diante da dependência indisponível; o cache não substitui a persistência do histórico. A análise AWS é exclusivamente hipotética para U04.

Resultados reais em [material para o relatório](../entregas/sd-final/material-relatorio.md) e [validação de 15/12](../entregas/sd-final/validacao-2026-12-15/).

Referências: [Redis](https://redis.io/docs/latest/develop/clients/redis-py/produsage/), [PyJWT](https://pyjwt.readthedocs.io/en/2.10.1/usage.html), [OpenTelemetry](https://opentelemetry.io/docs/languages/python/instrumentation/), [Jaeger](https://www.jaegertracing.io/docs/1.76/deployment/), [Traefik Ingress](https://doc.traefik.io/traefik/v3.3/providers/kubernetes-ingress/).
