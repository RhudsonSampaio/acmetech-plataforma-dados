# 2. MongoDB, SeaweedFS, Parquet e arquitetura Medalhão

## MongoDB

### Fundamentação

MongoDB armazena documentos BSON em coleções. Índices únicos controlam identidade; uma atualização de um único documento é atômica. Isso não significa uma transação entre MongoDB e Kafka. Referências oficiais: [documentos](https://www.mongodb.com/docs/manual/core/document/) e [atomicidade](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/).

### Aplicação e arquivos

[popular_catalogo.py](../../pipelines/popular_catalogo.py) mantém máquinas com sensores incorporados e custos por SKU, sem novas máquinas nesta etapa. O banco `acmetech` preserva esse catálogo. O banco `acmetech_sd` contém `lotes` e `mensagens_rejeitadas`.

Em [repositorio.py](../../sd/repositorio.py), `criar` insere lote e intenção de publicação no mesmo documento. `_id` é o UUID do lote; repetir o conteúdo devolve o registro existente, enquanto conteúdo diferente causa conflito. `assumir` usa atualização condicional para adquirir uma posse temporária com token; `concluir` só grava se o token ainda corresponde. Resultados, estado e contador são atualizados no mesmo documento. O limite de 100 cotações mantém o documento bem abaixo do limite BSON; não é uma estratégia para lotes arbitrariamente grandes.

### Roteiro

1. Abra Mongo Express em `http://localhost:8081`; identifique `acmetech.maquinas` e `acmetech.custos_sku`.
2. Execute `make demo-sd`; copie `lote_id` da saída.
3. Procure `_id` em `acmetech_sd.lotes`. Relacione `cotacoes`, hash, status, `publicado`, tentativas e resultados.
4. Execute `make integrar-sd`; observe um único processamento concluído mesmo após republicação Kafka. Não edite documentos para simular resultados.

### Perguntas

- Por que o documento é criado antes de publicar a mensagem?
- Qual conflito uma chave única evita? O que o hash acrescenta?
- Por que gravar o resultado e depois confirmar o offset permite reentrega segura?
- O que o token protege se outro consumidor adquirir uma posse expirada?

## SeaweedFS

### Fundamentação

SeaweedFS oferece armazenamento de objetos com API compatível com S3. Master coordena volumes, Filer expõe nomes/metadados e o endpoint S3 recebe operações de bucket/objeto. A API S3 não exige uma conta AWS. Referências oficiais: [arquitetura](https://github.com/seaweedfs/seaweedfs/wiki/Architecture) e [API S3](https://github.com/seaweedfs/seaweedfs/wiki/Amazon-S3-API).

### Aplicação e arquivos

A Fundação executa `server -s3`, com persistência em `dados_seaweedfs`. [s3.json](../../infra/seaweedfs/s3.json) configura credenciais locais. [publicar_comercial.py](../../sd/publicar_comercial.py) valida manifesto/configuração/Parquets, publica uma versão identificada por hash e lê os objetos de volta para reconciliar SHA-256. O manifesto do lakehouse é gravado por último: objetos sem esse índice não constituem publicação concluída.

### Roteiro

1. Execute `make publicar-comercial PERFIL_COMERCIAL=desenvolvimento` com a base já existente em `artefatos/comercial/desenvolvimento`.
2. Abra Filer em `http://localhost:8888` e percorra `buckets/acmetech-lake/bronze/comercial/` até versão, perfil e dataset.
3. Abra o manifesto, identifique o Parquet de `instancia=0000` e compare seu hash com a evidência em `docs/entregas/publicacao-desenvolvimento.json`.
4. Consulte Master em `http://localhost:9333` e diferencie a visão de volumes da navegação de objetos.

### Perguntas

- Qual diferença entre bucket, prefixo e diretório no disco do container?
- Por que gravar manifesto somente depois dos objetos e sua reconciliação?
- Repetir um upload com os mesmos bytes equivale a validar idempotência da telemetria Bronze?
- O que é preservado pelo volume e o que ainda exigiria backup?

## Parquet

### Fundamentação

Parquet é um formato colunar com metadados de schema e compressão, adequado a leituras analíticas por subconjunto de colunas. Não é um banco de dados nem uma fila de eventos. Referências oficiais: [visão geral](https://parquet.apache.org/docs/overview/) e [leitura PyArrow](https://arrow.apache.org/docs/python/parquet.html).

### Aplicação e arquivos

[gerar.py](../../comercial/gerar.py) escreve clientes e uma partição por instância sintética, com ZSTD nas cotações. Datas têm fuso e rótulos ainda desconhecidos permanecem ausentes. A publicação comercial mantém os mesmos bytes, sem mesclar 50 cenários experimentais em uma demanda econômica única. A Bronze de sensores usa partições anuais/mensais/diárias e permanece separada.

### Roteiro

1. Leia `manifesto.json` da base local e relacione número de arquivos, instâncias e linhas.
2. Com o ambiente Python de SD, execute `python -c "import pandas as pd; print(pd.read_parquet('artefatos/comercial/desenvolvimento/cotacoes-0000.parquet', columns=['instancia_id','sku','aceite']).head())"`.
3. Compare tipos e ausentes com o código de geração. Explique por que selecionar três colunas é diferente de carregar toda a tabela.
4. Encontre o mesmo arquivo publicado pelo manifesto do lakehouse; a reorganização do prefixo não altera seu conteúdo.

### Perguntas

- Como armazenamento colunar ajuda uma consulta de poucas colunas?
- Por que desfecho ausente não deve virar recusa?
- Por que somar as 50 instâncias distorce a interpretação industrial?
- O manifesto garante plausibilidade industrial ou apenas rastreabilidade dos arquivos?

## Arquitetura Medalhão

### Fundamentação

Bronze preserva dados recebidos; Silver aplica qualidade e padronização; Gold organiza produtos de dados para consumo. São responsabilidades de qualidade, não apenas nomes de pastas. A descrição de referência está na [documentação oficial do padrão Medalhão](https://docs.databricks.com/aws/en/lakehouse/medallion); usá-la não introduz Databricks ou AWS na AcmeTech.

### Aplicação e arquivos

[ADR-001](../adr/001-lakehouse-medalhao.md) define o lakehouse. [ingestao_bronze.py](../../pipelines/ingestao_bronze.py) preserva leituras brutas, inclusive anomalias, e a publicação comercial adiciona uma origem independente. Silver, Gold, Spark, Airflow e CPV continuam pendentes. Servir a regressão logística não implementa essas camadas.

### Roteiro

1. Execute `make inspecionar` e compare um lote de sensores com o diagrama da Fundação.
2. Localize no roadmap os critérios ainda desmarcados de deduplicação, qualidade, Silver/Gold e custo.
3. Explique quais transformações precisariam ocorrer antes de uma leitura anômala influenciar o custo usado pela otimização.

### Perguntas

- Por que a Bronze deve preservar anomalias em vez de ocultá-las na ingestão?
- Criar uma pasta `gold` comprova qualidade ou custo validado?
- Como distinguir idempotência do catálogo, da publicação comercial e da Bronze de sensores?
- Quais evidências faltam para afirmar que ID estima CPV e capacidade residual?
