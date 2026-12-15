# ADR-006: Kubernetes local isolado, segurança e observabilidade

* **Status:** Aceito; complementado pelo [ADR-007](007-fronteiras-cache-jwt-e-traces.md) em 15/12/2026.
* **Data:** 2026-12-13
* **Contexto:** O Checkpoint 2 já disponibiliza inferência, gateway, Kafka e processamento idempotente de lotes. A entrega final exige Kubernetes, HPA, recuperação, segurança e observabilidade, preservando a operação do portal e da otimização em Compose.

## Decisão

Manter o Compose como ambiente integrado de ID/OS e disponibilizar uma implantação independente dos serviços de SD no cluster `acmetech-sd`, namespace homônimo. Os três nós kind compartilham um host físico. O kubeconfig, as credenciais e os dados do cluster ficam em `artefatos/kubernetes`, fora do Git; nenhum volume do Compose é montado no kind.

Versionar manifestos, configurações e versões em `infra/kubernetes`, `infra/observabilidade` e `configs/kubernetes-v1.json`. O Makefile aciona preparação, implantação, consulta, testes e encerramento. A preparação verifica memória e espaço na partição do Docker, sem remover volumes automaticamente. Carregar imagens SD somente nos workers e MongoDB/Kafka somente no worker de persistência.

Executar gateway, inferência e consumidor com duas réplicas, distribuição obrigatória por revisão entre dois workers, requests/limits, probes e PDB com uma réplica mínima disponível para interrupções voluntárias. O HPA `autoscaling/v2` ajusta apenas a inferência entre duas e quatro réplicas, com alvo de CPU de 60% do request de 100m. Metrics Server fornece a métrica; Prometheus coleta a telemetria da aplicação.

MongoDB e Kafka/KRaft permanecem instâncias únicas, com volumes `Retain` próprios, vinculados ao segundo worker. Reutilizar outbox, posse por token, confirmação após persistência, retentativas e deduplicação do Checkpoint 2. Não declarar disponibilidade contínua desses serviços ou tolerância à perda do host.

### Segurança

- Expor a entrada HTTPS e o Grafana somente em `127.0.0.1`; MongoDB, Kafka e inferência usam serviços ClusterIP.
- Exigir JWT RS256, conforme ADR-007, nas rotas comerciais de gateway e inferência no kind, sem mudar os corpos dos contratos. Swagger recebe o mecanismo de autorização correspondente.
- Gerar segredos aleatórios em arquivos locais `0600`, diretório `0700`, e transferi-los para Secrets sem imprimir seus valores. Montar apenas as chaves necessárias em cada serviço.
- Usar conta MongoDB com `readWrite` exclusivamente no banco de SD; Kafka com SASL/PLAIN e ACLs para tópico/grupo comerciais e publicação idempotente.
- Aplicar Pod Security `restricted`, usuário sem privilégios, filesystem da imagem somente para leitura, capacidades removidas, seccomp e ausência de token Kubernetes nos serviços. Prometheus recebe somente leitura de pods no namespace para descoberta.
- Aplicar NetworkPolicies de negação por padrão com Calico/VXLAN e permissões explícitas de fluxo. Limitar tamanho e frequência de requisições na entrada.

O Compose mantém o contrato local utilizado por OS, sem exigir token nas chamadas internas existentes. Suas portas publicadas ficam restritas ao loopback. Essa rede de containers pressupõe host e usuários locais confiáveis; não é uma configuração para exposição pública.

### Observabilidade

Coletar contadores HTTP, histogramas de duração, CPU/memória do processo, publicações, persistências, confirmações e retentativas. Evitar identificadores de cotação, lote ou cliente nos labels das métricas. Provisionar dashboard Grafana e regras de alerta Prometheus. Limitar a retenção do Prometheus a 24 horas/256 MB.

Registrar eventos da aplicação em JSON e propagar `traceparent`/`x-request-id` entre gateway, inferência, outbox e consumidor. A implementação inicial correlacionava logs por W3C; o ADR-007 acrescenta spans reais OpenTelemetry e Jaeger local. Não registrar corpo comercial, token ou senha.

## Alternativas consideradas

* **Migrar a plataforma inteira para Kubernetes nesta entrega:** amplia o risco operacional de ID/OS sem necessidade para validar SD. O portal e os pipelines permanecem em Compose.
* **Compartilhar MongoDB/Kafka e volumes do Compose:** simplifica recursos, mas mistura ensaios destrutivos de falha com a operação de OS. Foram adotados dados e credenciais independentes.
* **Cloud real e service mesh:** fora do escopo local. O ADR-007 acrescenta Jaeger para cumprir a visualização de traces exigida em U07.

## Consequências e limites

A implantação demonstra distribuição lógica, escalabilidade e recuperação de processos no mesmo computador. Requer Linux amd64, Docker, Python 3 e OpenSSL; o primeiro preparo depende de downloads oficiais de ferramentas/imagens. O teste foi dimensionado para 12 CPUs lógicas e 31 GiB de RAM, com teto agregado de 6 CPUs/7,5 GiB para os nós kind.

O certificado HTTPS é local e autoassinado; os testes confiam explicitamente nesse certificado. Metrics Server usa `--kubelet-insecure-tls` somente no kind com certificados locais. Kafka usa SASL_PLAINTEXT dentro da rede isolada; não há mTLS nem criptografia interna generalizada. Secrets não equivalem a um cofre externo ou proteção contra administrador do host. Rotação de credenciais persistentes exige atualização coordenada do serviço e dos clientes.

Volumes persistentes não substituem backup. Os tamanhos declarados dos PVs hostPath não impõem quota ao filesystem. A capacidade industrial e os resultados científicos não aumentam com réplicas computacionais. Streaming industrial continua pertencendo à Entrega 3 de ID.

## Validação e referências

Resultados, incidente de disco, comandos e limites estão na [entrega final de SD](../entregas/sd-final.md). A Fundação, o modelo v1, os contratos comerciais, os experimentos e o artigo de OS são preservados.

Referências oficiais: [kind](https://kind.sigs.k8s.io/docs/user/configuration/), [HPA](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/), [Pod Security](https://kubernetes.io/docs/concepts/security/pod-security-standards/), [NetworkPolicies](https://kubernetes.io/docs/concepts/services-networking/network-policies/), [ACLs Kafka 3.9](https://kafka.apache.org/39/security/authorization-and-acls/), [instrumentação Prometheus](https://prometheus.io/docs/practices/instrumentation/) e [W3C Trace Context](https://www.w3.org/TR/trace-context/).
