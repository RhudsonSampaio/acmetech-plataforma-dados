# ID II: Entrega 2, 08/12/2026

Escopo: expansão industrial sintética, Bronze reproduzível, Spark/Silver/Gold, Airflow e portal industrial. Preservam-se a Fundação, o Checkpoint 2 de SD, o modelo de aceite v1 e a meta interna de 06/12/2026 para conclusão integral do projeto. O prazo oficial desta entrega permanece 08/12.

## Reprodução local

Pré-requisitos: Docker com Compose, serviços da Fundação e SD disponíveis e portas 8083/8084 livres. Não apagar volumes para reproduzir. Configure as portas e as credenciais locais do Airflow no `.env`, a partir de `.env.example`.

```bash
make subir
make subir-id
make testar-id
make pipeline-id
make integrar-id
make demo-id
make interfaces
```

`make subir-id` constrói a imagem industrial e inicia Spark, portal, PostgreSQL, inicialização do Airflow, webserver e scheduler. Aguarde a interface do Airflow estar disponível. O login local padrão de demonstração é `acmetech` / `acmetech-local`; configure `USUARIO_AIRFLOW` e `SENHA_AIRFLOW` para alterá-lo. O Makefile não retreina o modelo comercial ao iniciar a plataforma.

`make pipeline-id` executa as quatro etapas diretamente pelo serviço de processamento. `make integrar-id` dispara duas execuções reais da DAG `acmetech_industrial_v1`, aguarda as quatro tarefas, compara os objetos das camadas e reconcilia os dados. A DAG também pode ser iniciada pela interface do Airflow. Os logs de cada tarefa registram etapa, dataset e resultado; falhas propagam estado de erro e têm duas retentativas, com intervalo de 15 segundos e timeout de 12 minutos por tarefa.

```bash
make logs SERVICO_LOG=spark
make logs SERVICO_LOG=airflow-scheduler
make logs SERVICO_LOG=portal
make parar
```

`make parar` encerra os serviços, inclusive os do perfil `id`, preservando todos os volumes. `make derrubar` é destrutivo e não faz parte do roteiro de reprodução.

## Estrutura dos arquivos

| Arquivo | Responsabilidade |
| --- | --- |
| `configs/industrial-v1.json` | Hipóteses, sementes, unidades, recursos, intervalos, tarifas, custos e corte temporal |
| `industrial/configuracao.py` | Validação e snapshots cadastrais separados do legado |
| `industrial/gerar.py` | Telemetria, produção, horas e demanda regular independente da carteira |
| `industrial/armazenamento.py` | Persistência MongoDB/S3, imutabilidade e publicação de Parquet |
| `industrial/silver.py` | Leitura Spark/S3A, enriquecimento MongoDB e qualidade |
| `industrial/energia.py` | Integração da potência apenas em intervalos válidos |
| `industrial/economia.py`, `industrial/gold.py` | Fórmulas econômicas e publicação dos contratos |
| `industrial/contratos.py` | Validação de custos, capacidade e corte informacional |
| `contratos/gold-industrial-v1.schema.json` | Schema público dos contratos Gold |
| `infra/airflow/dags/industrial.py` | Dependências, retentativas e execução efetiva das etapas |
| `industrial/portal.py`, `industrial/portal.html` | Portal de indicadores e interfaces administrativas |
| `industrial/validar_integracao.py` | DAG real, reexecução, hashes, reconciliação e amostra manual |
| `industrial/testes/` | Testes de geração, custos, contratos, Spark e integração energética |

## Hipóteses industriais

Os valores adicionais são sintéticos. Não constituem capacidade validada de fábricas reais. O arquivo de configuração registra todos os parâmetros; alterar configuração ou semente gera outro dataset. Os três SKUs e M-01 a M-03 conservam os dados originais, inclusive sensores, tarifas, produtividade, material e MOD. A associação à matriz existe somente nas novas coleções industriais, sem modificar `maquinas` ou `custos_sku` da Fundação.

| Recurso | Fábrica | SKU | Produtividade (un/h) | Eficiência | Tarifa (BRL/kWh) |
| --- | --- | --- | ---: | ---: | ---: |
| M-01 | MATRIZ | SKU-100 | 120 | 0,80 | 0,85 |
| M-02 | MATRIZ | SKU-200 | 200 | 0,82 | 0,85 |
| M-03 | MATRIZ | SKU-300 | 350 | 0,83 | 0,82 |
| M-04 | FILIAL-01 | SKU-100 | 100 | 0,76 | 0,92 |
| M-05 | FILIAL-01 | SKU-200 | 180 | 0,80 | 0,92 |
| M-06 | FILIAL-02 | SKU-200 | 220 | 0,84 | 0,78 |
| M-07 | FILIAL-02 | SKU-300 | 300 | 0,86 | 0,78 |

Há quatro sensores por máquina, 8 horas programadas e 7,2 horas produtivas normais equivalentes por recurso no horizonte. Diferenças de eficiência, tarifa, material, MOD, CIF e fração importada representam heterogeneidade experimental entre unidades. O contrato v1 permite um recurso dedicado por SKU/fábrica e rejeita roteiros ambíguos. Quantidades produzidas são geradas por horas, produtividade e eficiência, independentemente da potência.

A configuração observa três dias iniciados em 30/11, com amostragem de 15 minutos. O corte informacional é 05/12/2026 às 00:00 UTC e o horizonte produtivo vai de 07/12 às 08:00 UTC a 08/12 às 08:00 UTC, com um turno de oito horas. A demanda regular já está disponível em 04/12 às 00:00 UTC. Esses instantes são parâmetros do cenário sintético, não relógios de uma produção real. Para novos experimentos, definir outro corte/horizonte e registrar sua configuração; não utilizar uma versão publicada depois do instante real de decisão.

Anomalias têm probabilidade 0,05 por amostra; lacunas e duplicatas, 0,01. As taxas são configuráveis, inclusive os extremos 0 e 1 das anomalias. Identificadores, sementes por fábrica/recurso e Parquets reproduzem a mesma entrada. Reexecutar o mesmo dataset confere os bytes, sem sobrescrever objetos divergentes. O simulador legado da Entrega 1 continua disponível para reprodução histórica; seus lotes aleatórios não são convertidos retroativamente neste protocolo.

## Demanda e ACME Corporation

`industrial_clientes` registra ACME Corporation (`CLI-00000`) como cliente cativo intragrupo, com AcmeTech como fornecedor exclusivo. Os compromissos regulares da ACME são separados da demanda concorrencial e da carteira ainda em precificação. A fração de 20% das unidades regulares é hipótese de composição da demanda desta configuração; não equivale à participação de 20% no faturamento histórico comercial e não força essa participação.

O gerador não lê nem incorpora cotações da carteira futura; identifica a fonte como `regular-fora-carteira-v1`. Reservas correspondem a necessidades regulares já comprometidas ou previstas, com fábrica e horizonte fixos. Novas cotações da ACME continuam sujeitas ao modelo probabilístico comercial v1. Alterar o mecanismo de aceite exige versão posterior e validação antes dos experimentos de OS.

## Regras de Silver e Gold

Silver lê Parquet do SeaweedFS por S3A e enriquece as linhas com o snapshot MongoDB do mesmo dataset. Valida chaves, versão, tipos numéricos finitos, duplicatas, limites dos quatro sensores, fábrica/SKU/máquina, datas e disponibilidade no corte. Produção deve ser inteira e coerente com horas e eficiência; demanda deve reconciliar compromissos e previsão concorrencial, excluindo a carteira. Rejeitados mantêm valores brutos e todos os motivos, com reconciliação por tabela.

A energia integrada utiliza retenção de ordem zero: potência da amostra à esquerda multiplicada pelo intervalo até a próxima amostra válida, dentro do mesmo período produtivo. Intervalos maiores que 1,01 vezes o passo configurado são lacunas e ficam fora da integral; não se atravessam dias ou períodos sem operação. O último ponto não cria consumo posterior.

`cobertura_energia = horas_cobertas / horas_operacao`. Para cobertura de pelo menos 80%, estima-se a energia do período por `energia_integrada / cobertura`, assumindo potência média representativa nos intervalos válidos. A estimativa e a integral observada são publicadas separadamente. Abaixo do limiar ou sem produção suficiente, o custo fica indisponível, com nulos e motivos; não é substituído por zero. A ausência de demanda torna a capacidade residual indisponível, sem invalidar um custo calculável. A ausência não aleatória de medições pode enviesar essa extrapolação.

O CPV agrega material ajustado pelo cenário cambial, MOD, energia e CIF. O CIF fixo do horizonte é dividido pela capacidade normal do mesmo horizonte, nunca pela residual. Custos fixos não alocados no período observado são reportados separadamente. A configuração padrão mantém produção abaixo da capacidade normal. O custo incremental considera material e energia adicionais; a fração evitável da MOD é zero nesta hipótese, e CIF comprometido fica excluído. Alterar evitabilidade exige justificar e versionar os parâmetros.

`MP = MP_base × ((1 - fração_importada) + fração_importada × câmbio_cenário / câmbio_base)`. Os cenários 5,00 e 5,20 BRL/USD são hipóteses sintéticas. Não há API cambial nesta etapa.

Capacidade nominal: `r × H`. Efetiva: `r × H × eficiência`. Normal: `r × horas_normais_equivalentes`. Carga regular: `demanda_regular / r`. Residual em horas: `H × eficiência - carga_regular`. Déficits permanecem negativos, com indicação explícita; não são compensados pela ociosidade de outra fábrica. Fábrica e roteiro continuam parâmetros prévios, sem solver.

## Contratos Gold para OS

Raiz: `s3://acmetech-lake/gold/industrial/v1/dataset=<sha256>/`. `manifesto.json` identifica os Parquets, hashes, snapshot Silver, configuração e instante físico de publicação. `validacao.json` registra as verificações. O ponteiro `gold/industrial/v1/atual.json` é promovido somente após validação e serve ao portal; experimentos de OS devem congelar um manifesto específico.

| Contrato | Chave e informações principais |
| --- | --- |
| Custos | Dataset, fábrica, recurso, SKU e horizonte; CPV e incremental em BRL/unidade; parcelas, tarifa, fração importada, câmbio, cobertura e qualidade |
| Capacidade | Mesma chave; roteiro fixo, horas por unidade, capacidades nominal/efetiva/normal/residual, carga regular, compromisso ACME, demanda concorrencial e déficit |

Versão do contrato: `gold-industrial-1.0.0`. O [schema JSON](../../contratos/gold-industrial-v1.schema.json) e os modelos Pydantic definem os campos obrigatórios. A [amostra publicada](entrega-2/contratos-gold.json) é evidência pequena, não uma base fictícia usada pelo dashboard. Os Parquets permanecem no lakehouse. Consumidores devem validar período, fábrica, qualidade, versão e publicação anterior à decisão, rejeitando entradas futuras ou indisponíveis.

## Evidências e limitações

Resultados efetivos em [integração real](entrega-2/integracao-id.json) e [testes](entrega-2/junit-id.xml): 23 testes industriais/Fundação aprovados, além dos 53 testes anteriores. Silver reconciliou 690 amostras em 649 aprovadas e 41 rejeitadas; produção e demanda tiveram 21 e sete registros aprovados. Gold publicou sete custos e sete capacidades; a menor cobertura energética foi 82,2917%.

A primeira DAG concluiu em 34,17 s e a reexecução em 8,94 s, com as quatro tarefas em sucesso e uma tentativa por tarefa. Os 22 objetos do dataset permaneceram idênticos; 68 objetos anteriores e o catálogo legado foram preservados. A amostra manual de M-01 reconciliou CPV de 15,2310310579 BRL/un, incremental de 12,9921421690 BRL/un e residual de 2,7666666667 h, com tolerância absoluta de 1e-9 e relativa de 1e-10. Os tempos são descritivos do host local, com serviços compartilhados, sem benchmark de escalabilidade.

Portal, Swagger, Kafka UI, Mongo Express, Filer, Master e Airflow responderam HTTP 200. A inspeção no navegador validou filtros, sete recursos, seis links administrativos, temas claro/escuro e tela de 390 px sem rolagem horizontal da página ou erros de JavaScript. Evidências visuais: [claro](entrega-2/portal-claro.png), [escuro](entrega-2/portal-escuro.png) e [móvel](entrega-2/portal-movel.png).

O portal fica em `http://localhost:8083`; Airflow, em `http://localhost:8084`. O portal lê os Parquets Gold publicados e permite filtros por fábrica, máquina, SKU e horizonte; centraliza Swagger, Kafka UI, Mongo Express, Filer, Master e Airflow. O fundo de cânions e os temas claro/escuro preservam a identidade visual local.

Spark roda em um processo local com duas threads, sem comprovar tolerância a falhas ou escalabilidade multinó. Airflow usa LocalExecutor e um PostgreSQL local; volumes não substituem backup. Arquivos de tentativas interrompidas sem manifesto não são dados publicados. Não há solver, nova regra de aceite, streaming industrial definitivo, Kubernetes, observabilidade final ou AWS nesta entrega.

A produção padrão fica abaixo da base normal de rateio. Se uma configuração exceder essa base, o custo é sinalizado como indisponível para revisão contábil, sem sobreapropriar CIF silenciosamente. A calibração das carteiras comerciais à nova capacidade e a avaliação do mecanismo de aceite intragrupo precisam preceder os experimentos de OS. A nomenclatura acadêmica `entrega-2` segue a tag `entrega-1` de ID; tags anteriores não são movidas.
