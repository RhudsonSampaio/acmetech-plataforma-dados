# Material de apoio — entrega final de SD

Revisão de 15/12/2026. Este arquivo reúne fatos, decisões, resultados e comandos para o relatório autoral. O relatório técnico de seis páginas será escrito pelo responsável. A tag `entrega-final` não foi criada.

## Arquitetura implementada

![Arquitetura SD com comunicação síncrona, lotes Kafka, propriedade de dados, cache e observabilidade.](../../diagramas/sd-final.svg)

Fonte: [sd-final.d2](../../diagramas/sd-final.d2), renderizada com D2 0.11.0/TALA e inspecionada visualmente. [Visão interdisciplinar](../../diagramas/arquitetura.svg) e [implantação local](../../diagramas/implantacao.svg) mantêm as demais disciplinas. A Fundação não foi modificada.

O gateway valida a cotação, consulta a inferência e persiste seu histórico pela API de pedidos antes de responder. Na submissão assíncrona, pedidos grava o lote/outbox, publica no Kafka e o consumidor adquire a posse pela API interna. O consumidor reutiliza a inferência, persiste o resultado e só então confirma o offset. O histórico assíncrono é o resultado canônico do lote. Nenhum serviço acessa o banco de outro serviço.

## Serviços e propriedade dos dados

| Serviço | Tecnologia/versão | Responsabilidade | Dados próprios |
| --- | --- | --- | --- |
| Gateway | Python 3.13.5, FastAPI 0.115.6, httpx 0.28.1 | Validação, JWT público, correlação, fachada REST e Swagger | Sem banco; usa API de pedidos |
| Inferência | Scikit-learn 1.6.1, pipeline aceite-v1 | Predição determinística com o artefato imutável | Modelo versionado; cache derivado |
| Pedidos | FastAPI 0.115.6, PyMongo 4.10.1 | Histórico, lotes, posse e outbox | Banco `acmetech_sd`: lotes, inferências, quarentena |
| Consumidor | confluent-kafka 2.8.0 | Processamento assíncrono e confirmação após persistência | Sem banco; posse/resultados via pedidos |
| Redis | 7.4.2-alpine | Cache-aside de probabilidades, TTL 300 s, 64 MB | Descartável; não é histórico |
| MongoDB | 7.0 | Persistência comercial no kind, isolada do Compose | PVC Retain próprio |
| Kafka | Apache 3.9.0, KRaft | Tópico comercial com três partições, SASL/ACL no kind | PVC Retain; broker único |
| Ingress | Traefik 3.3.6 + Nginx unprivileged 1.28 | IngressClass/Ingress, TLS e limites HTTP | ConfigMaps/Secret TLS |
| Observabilidade | Prometheus 3.5.0, Grafana 12.2.0 | Métricas de todos os serviços de negócio e dashboard | PVs próprios, retenção limitada |
| Tracing | OTel SDK 1.30.0, Jaeger 1.76.0 | Spans reais, relações pai/filho, consulta visual | Memória, até 2.000 traces |
| Orquestração | kind 0.30.0, Kubernetes 1.34.0, Metrics Server 0.8.0, Calico 3.31.0 | Réplicas, probes, HPA, políticas e recuperação | Um control-plane e dois workers no mesmo host |

Imagens próprias SD: `acmetech-sd-{gateway,inferencia,pedidos,consumidor}:1.2.0`; Dockerfile por serviço. As dependências transitivas estão fixadas em `sd/requirements-lock.txt`. O modelo mantém SHA-256 `3e833113215405c50cdf7aa19e8b3f3e4115f0b9ca80d953253d7d47cb0240ec`.

## Auditoria U01–U07

A auditoria considera o código do commit anterior `4c2a6bd` e a implementação atual, não apenas a marcação de entregas no cronograma. O material do professor consultado foi `projeto_integrador.pdf`, `barema.pdf`, `roteiro_demo.pdf` e `modelo_relatorio.pdf` da exportação da disciplina em Downloads.

| Unidade | Situação inicial | Implementação atual e justificativa | Alternativa/trade-off | Evidência |
| --- | --- | --- | --- | --- |
| U01 — comunicação | Satisfeita em HTTP/Kafka; histórico síncrono ausente | REST síncrono, Kafka assíncrono, outbox, UUID/hash, resultados persistidos, quarentena antes do commit | gRPC desnecessário ao contrato atual; entrega ao menos uma vez exige deduplicação, sem promessa de exactly-once global | `integracao.json`, `compose-integracao.json`; `sd/http.py`, `sd/mensageria.py`, `sd/consumidor.py` |
| U02 — coordenação | Posse atômica existente; prova concorrente ausente | `find_one_and_update` com prazo e token; conclusão/falha exige posse vigente; 16 concorrentes dirigidos às duas réplicas | ZooKeeper/etcd acrescentariam operação; lease exige prazo superior ao processamento e fencing contra proprietário antigo | `coordenacao.json`; `sd/repositorio.py`, `scripts/validar_entrega_sd.py` |
| U03 — dados/consistência | Banco compartilhado por gateway/consumidor; sem cache | Pedidos é proprietário exclusivo do banco. Redis por modelo/atributos, TTL e fallback. Histórico consulta resultado canônico | Banco por processo sem estado seria artificial; API proprietária adiciona salto HTTP. Redis único pode falhar, mas a predição continua | `falhas.json`, `seguranca-fronteiras.json`, `junit-sd.xml`; ADR-007 |
| U04 — nuvem | Execução local decidida; análise acadêmica incompleta | Hipótese pública AWS, EKS/EC2/S3, responsabilidade compartilhada, custos/premissas documentados | EKS/MSK/MWAA gerenciados custariam mais; não houve implantação cloud | [Análise AWS](aws-hipotetica.md), `precos-aws.json` |
| U05 — containers/Kubernetes | Compose/kind/HPA/probes existentes; entrada sem controlador Ingress | Dockerfiles próprios, Ingress Traefik efetivo, ConfigMaps/Secrets, requests/limits, HPA 2–4 | Compose é ambiente integrado de ID/OS; kind isola falhas de SD. Três nós no mesmo host não são HA física | `escalabilidade.json`, `clone-limpo.json`; `infra/kubernetes/` |
| U06 — microsserviços/resiliência | Gateway, inferência e consumidor; fronteira de dados parcial | Quatro serviços próprios, sem acesso ao banco alheio; timeout de cinco segundos, outbox, retentativas e deduplicação | Não adicionar circuit breaker de negócio quando timeout/retentativa satisfazem o requisito. Há indisponibilidade explícita quando inferência ou persistência falham | `falhas.json`, `integracao.json`, `portal-preservado.json` |
| U07 — observabilidade/segurança | Prometheus/Grafana/logs existentes; token estático e rastros sem backend | JWT RS256/claims; spans OTel exportados ao Jaeger; logs correlacionados; dashboard provisionado | Chave privada só no host, tokens curtos e renovação operacional. Amostragem de 5% e armazenamento volátil limitam retenção de traces | `integracao.json`, `observabilidade.json`, `trace-jaeger.json`, `logs-correlacionados.jsonl`, imagens |

Todos os caminhos JSON/XML sem prefixo nesta seção são relativos a [validacao-2026-12-15/](validacao-2026-12-15/). As decisões completas estão no [ADR-007](../../adr/007-fronteiras-cache-jwt-e-traces.md), que complementa o [ADR-006](../../adr/006-kubernetes-local-seguranca-e-observabilidade.md).

### Cache e segurança

A chave do cache inclui SHA do modelo e hash canônico de SKU, quantidade, preço relativo, segmento, histórico anterior, Key Account e fábrica atribuída. O valor é só a probabilidade. Alterar UUID/cliente/cotação preserva reutilização sem misturar correlação. TTL de 300 s controla retenção; versão do modelo invalida logicamente o namespace. Valores inválidos são tratados como miss. Timeout Redis de 100 ms e pausa de dois segundos após falha permitem continuar pelo modelo; não se usa cache para substituir histórico persistente.

JWT exige RS256, assinatura, `iss`, `aud`, `sub`, `exp`, `nbf`, `iat`, `jti` e `scope`. A audiência pública não autoriza a API interna. Tokens públicos duram dez minutos e os internos 24 horas; `make subir-k8s` os renova e faz rollout. A chave privada fica fora dos containers/Git; o ConfigMap contém apenas a pública. Compose mantém o modo local confiável utilizado por OS, com portas em loopback; não se declara autenticação obrigatória nesse modo de desenvolvimento.

O Ingress usa certificado local; Nginx limita corpo/taxa e autentica as interfaces administrativas. Os serviços comerciais não montam token Kubernetes. MongoDB só aceita o fluxo do proprietário; Kafka separa tópico comercial do futuro industrial. Mantêm-se Pod Security restricted e filesystem somente leitura.

## Resultados consolidados

| Ensaio | Resultado | Evidência |
| --- | --- | --- |
| Regressões | **68 SD + 23 ID + 51 OS = 142 execuções aprovadas**, com Fundação repetida entre suítes | JUnits SD/ID/OS |
| JWT | Ausente/inválido/expirado: **401**; válido: **200** | integracao.json |
| Síncrono, 30 chamadas | p50 **10.53 ms**, p95 **12.06 ms** | integracao.json |
| Lote, 100 cotações | **0.548 s** após a aceitação, uma conclusão e probabilidades consistentes | integracao.json |
| Coordenação | **16 concorrentes, 2 réplicas, 1 vencedor**, token antigo recusado | coordenacao.json |
| Cache | Hit/miss reais; Redis parado: **3 respostas 200**, probabilidades preservadas | falhas.json |
| Carga, 12 concorrentes | **29,172 chamadas / 150.06 s**, **194.40 req/s**, todas 200 | escalabilidade.json |
| Latência sob carga | p50 **47.07 ms**, p95 **119.25 ms** | escalabilidade.json |
| HPA | **2 → 4 → 2 réplicas prontas** | escalabilidade.json |
| Inferência indisponível | **504** em **5.01 s**; retomada observada em **11.22 s** | falhas.json |
| Remoção de pod | **30 respostas 200** durante acompanhamento; recuperação observada em **5.72 s** | falhas.json |


Os tempos de carga são medidos dentro do kind, pelo gerador `scripts/carga_sd.py`, sem passar pelo limitador do Ingress. A medição síncrona curta atravessa HTTPS/Ingress e gateway. São ensaios exploratórios locais, sem intervalo de confiança, teste de longa duração ou inferência de SLA. O HPA escala CPU computacional; não altera capacidade fabril. A carga varia quantidade e preço para não medir apenas hits de cache.

A série de carga foi coletada antes do ajuste final que preserva a decisão de amostragem do contexto OTel. Esse ajuste não modifica contratos, predição ou persistência; as regressões e a integração foram repetidas após ele. Não comparar os tempos como benchmark causal de versões.

### Imagens e artefatos para inserir no relatório

- [Grafana: réplicas, taxa, latência e erros](validacao-2026-12-15/imagens/grafana.png).
- [Jaeger: trace distribuído real](validacao-2026-12-15/imagens/jaeger.png).
- [Arquitetura em SVG](../../diagramas/sd-final.svg), preferível à captura raster para exportação.
- [Trecho de logs com trace/span IDs](validacao-2026-12-15/logs-correlacionados.jsonl), correspondente ao [JSON do Jaeger](validacao-2026-12-15/trace-jaeger.json).
- Autenticação em `integracao.json`; hit/miss/Redis indisponível em `falhas.json`; exclusividade em `coordenacao.json`.
- [Roteiro preenchido em PDF](roteiro-demonstracao.pdf), com fonte [HTML](roteiro-demonstracao.html), seguindo os 12 passos e checklists do professor.

### Reprodução limpa e limitações reais

Um clone Git sem `.env`, ambiente virtual ou bases foi executado em projeto Compose independente, com portas e volumes próprios. `make subir`, `make subir-id` (construção industrial antes do portal), geração de 10.000 cotações, publicação comercial, integração SD e pipeline industrial foram executados. Os volumes foram preservados ao encerrar o projeto temporário. [Execuções e resultado](validacao-2026-12-15/clone-limpo.json).

**OS no clone vazio tem uma pré-condição histórica ainda não automatizada:** o snapshot científico exige os manifestos/objetos originais com hashes conhecidos. A Gold recém-gerada possui outro manifesto, recusado pela validação; o catálogo comercial de OS responde 503 sem os objetos históricos esperados. Essa tentativa real permanece registrada. Não houve troca de snapshot, edição científica ou afrouxamento das validações. Na instalação original, os testes de OS e o portal com auditoria foram novamente verificados. Esse limite não é tratado como reprodução integral de OS concluída.

Outros limites: um host físico, broker/MongoDB únicos, certificados locais, sem mTLS interno, Secrets acessíveis ao administrador e traces Jaeger em memória. Não foram testadas perda do host, recuperação de backup, falha prolongada de disco ou cloud real. A análise AWS tem subtotal verificável e custos variáveis não fechados na calculadora. Não foram executados bônus, streaming de ID3, retreinamento ou novos experimentos científicos de OS.

A comparação dos 146 arquivos protegidos não encontrou divergências; os 116 objetos originais do Lakehouse mantêm chaves, ETags e tamanhos, e as tags anteriores permanecem idênticas. O portal original verificou sete recursos e auditorias de gradiente/annealing com erro monetário de exibição zero. Ver `preservacao.json`, `lakehouse-preservado.json` e `portal-preservado.json`.

A suíte SD apresentou apenas o aviso de depreciação AnyIO/Starlette já conhecido. Durante preparação foram corrigidos Host interno da sonda, permissões de descoberta do Ingress, fixtures de autenticação e propagação de amostragem. As tentativas iniciais com falha não são contadas como evidências aprovadas.

## Comandos para o Apêndice A

```bash
cp -n .env.example .env
make subir
make subir-id
make gerar-comercial PYTHON_COMERCIAL='docker compose run --rm --no-deps ferramentas-sd python' DADOS_COMERCIAIS=/dados/comercial/desenvolvimento
make publicar-comercial
make pipeline-id
make subir-os
make integrar-sd
# A reprodução científica de OS requer os objetos do snapshot histórico; ver limite acima.
make testar-sd-final
make preparar-k8s
make subir-k8s
make status-k8s
make token-sd
make validar-sd-final
make carga-sd-final
make falhas-sd-final
node scripts/capturar_sd_final.cjs
make interfaces-k8s
make logs-k8s RASTRO=trace_id_da_evidencia
make diagramas D2=/caminho/para/d2
# Encerramento preserva os dados:
make parar-k8s
make parar
```

Não executar os ensaios em paralelo ou durante rollout. Não usar `make derrubar`, exclusão do cluster ou limpeza global de volumes. Para o PDF: Chrome headless com `--no-pdf-header-footer --print-to-pdf=...`, abrindo a fonte HTML versionada. Credenciais ficam em `artefatos/kubernetes/segredos`, ignoradas pelo Git; não incluí-las em comandos publicados ou capturas.

A submissão ainda exige o relatório autoral, revisão dos slides/Canvas e criação da tag final pelo fluxo definido pelo responsável. Os prazos oficiais e a meta interna original não foram alterados retroativamente.
