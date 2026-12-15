# U04 — hipótese de implantação AWS e custos

Consulta em **15/12/2026**. Este cenário atende à análise acadêmica; a plataforma implementada permanece integralmente local. Nenhuma conta foi acessada e nenhum recurso foi provisionado.

## Modelo e premissas

Nuvem pública, modelo híbrido de responsabilidade: EKS gerenciado (plataforma de orquestração), EC2/EBS (infraestrutura) e S3 (armazenamento gerenciado). A AWS administra o control-plane EKS; a equipe administra aplicações, atualizações das imagens, bancos, backups, IAM, rede e custos. O portal seria acessado por ALB/HTTPS; serviços e bancos permaneceriam sem acesso público pelas regras de segurança.

- Região: **us-east-1, Norte da Virgínia**; Linux, on-demand, tenancy compartilhada, sem compromisso, créditos ou Savings Plans.
- Base mensal: **730 horas**. Hipótese comercial: **10.000 requisições/dia**, aproximadamente 300.000/mês; pico computacional distinto da demanda industrial.
- EKS com três workers `m6i.xlarge`, cada um com 4 vCPUs/16 GiB; total de 12 vCPUs/48 GiB, hipótese inicial sujeita a medição.
- Gateway, pedidos e consumidor com duas réplicas; inferência com HPA 2–4; Redis, MongoDB, Kafka, Prometheus e Grafana inicialmente com uma instância, mantendo as limitações locais de disponibilidade.
- Spark, Airflow, otimização e portal poderiam compartilhar os workers com limites próprios e janelas de processamento. Não se afirma que esse dimensionamento foi validado na AWS.
- EBS gp3: 300 GB totais para nós e persistência, sem IOPS/throughput adicionais; S3 Standard: 100 GB de Lakehouse.
- ALB: uma unidade, reserva orçamentária de **1 LCU/h**; tráfego de saída estimado em **20 GB/mês**, mais 10 GB/mês entre zonas como sensibilidade, não medição.
- Alternativa econômica sem NAT: workers com IPv4 em sub-redes públicas, com portas bloqueadas por Security Groups e acesso de aplicação exclusivamente pelo ALB. Cinco IPv4 faturáveis previstos: três workers e dois do ALB. Não expor MongoDB, Kafka, Redis ou interfaces administrativas. Uma arquitetura com workers privados exigiria acrescentar NAT/endpoints e recalcular a rede.

## Equivalência dos componentes

| Local | Hipótese AWS | Alternativa gerenciada não orçada |
| --- | --- | --- |
| kind | EKS + workers EC2 | EKS Auto Mode/Fargate |
| SeaweedFS | S3, preservando contrato de objetos | — |
| MongoDB | MongoDB em EC2/EBS, sob responsabilidade da equipe | DocumentDB exigiria análise de compatibilidade |
| Kafka | Kafka em EC2/EBS | MSK |
| Redis | Redis em pod/EC2, cache descartável | ElastiCache |
| Spark/Airflow | Containers nos workers EC2 | EMR/MWAA |
| FastAPI, otimização e portal | Deployments/Services + ALB | — |
| Prometheus/Grafana/Jaeger | Containers com armazenamento dimensionado | Serviços gerenciados alterariam o orçamento |

Os manifestos locais precisariam adaptar afinidade aos nomes dos nós, hostPath para EBS CSI, endpoints, IAM, TLS e Secrets. Não são manifestos AWS prontos para execução.

## Estimativa verificável

A [AWS Pricing Calculator](https://calculator.aws/#/estimate) foi consultada, mas a interface dinâmica não forneceu estimativa legível/exportável nesta execução. **Não foi gerado link de orçamento da calculadora.** Os preços EC2, EBS e S3 foram extraídos do catálogo público oficial; SKU, termo, região, preço e data efetiva estão em [precos-aws.json](validacao-2026-12-15/precos-aws.json).

| Item | Preço unitário verificado | Conta mensal | USD/mês |
| --- | --- | --- | ---: |
| EKS, versão em suporte padrão | 0,10/cluster/h | 730 × 0,10 | 73,00 |
| 3 × EC2 m6i.xlarge Linux | 0,192/instância/h | 3 × 730 × 0,192 | 420,48 |
| EBS gp3 comum, us-east-1 | 0,08/GB/mês | 300 × 0,08 | 24,00 |
| S3 Standard, primeira faixa | 0,023/GB/mês | 100 × 0,023 | 2,30 |
| ALB + 1 LCU/h | 0,0225/h + 0,008/LCU/h | 730 × (0,0225 + 0,008) | 22,27 |
| Cinco IPv4 públicos | 0,005/endereço/h | 5 × 730 × 0,005 | 18,25 |
| **Subtotal mensal estimado** | | Soma antes dos arredondamentos | **560,30** |

Fontes oficiais: [EKS](https://aws.amazon.com/eks/pricing/), [catálogo EC2/EBS us-east-1](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEC2/current/us-east-1/index.csv), [catálogo S3 us-east-1](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonS3/current/us-east-1/index.csv), [ALB — exemplos us-east-1](https://aws.amazon.com/elasticloadbalancing/pricing/) e [IPv4](https://aws.amazon.com/vpc/pricing/). Os valores do catálogo incluem alternativas de produto; a conta usa gp3 comum a 0,08 e armazenamento S3 Standard convencional, não variantes Multi-AZ ou Annotations.

**O subtotal não é uma fatura completa.** Acrescentar operações S3, saída de dados, transferências entre zonas, snapshots/backups, registry, impostos, domínio, suporte e eventuais endpoints/NAT. O tráfego de 20 GB/mês foi definido como premissa, mas sua tarifa efetiva não foi extraída do catálogo regional nesta execução; deve ser preenchida na calculadora, considerando a franquia aplicável à conta. Como referência de sensibilidade, um NAT e 1 GB processado no exemplo oficial de Ohio custam 0,045/h e 0,045/GB; não se transporta esse preço para us-east-1 sem confirmação regional. [Rede e NAT](https://aws.amazon.com/vpc/pricing/).

Duas réplicas de aplicação não eliminam os pontos únicos de MongoDB/Kafka. Replicá-los, contratar serviços gerenciados ou exigir disponibilidade multi-AZ aumentaria recursos e custo. A estimativa não inclui bônus de implantação cloud real.

## CapEx e OpEx

No cenário AWS on-demand, o investimento inicial em hardware próprio é zero; o subtotal e as parcelas variáveis são **OpEx** recorrente, em USD. Trabalho de implantação, manutenção e observabilidade também tem custo operacional, não quantificado. Não converter para reais sem taxa/data definidas.

Na execução local, o computador existente representa **CapEx já realizado**, sem preço inventado; energia, manutenção, conectividade e horas de operação são OpEx. A ausência de cobrança cloud não significa custo operacional zero. Para comparar, medir consumo elétrico e atribuir amortização do equipamento, além de nivelar disponibilidade e carga dos dois cenários.
