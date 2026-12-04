# Guia técnico progressivo — AcmeTech

O guia acompanha o que está implementado e fornece uma sequência para estudar, reproduzir e apresentar a plataforma. Leia o código durante os exercícios: executar um comando sem explicar suas entradas, efeitos e limitações não encerra o estudo.

| Ordem | Material | Objetivo |
| --- | --- | --- |
| 1 | [Docker, Compose e Makefile](01-execucao-local.md) | Explicar imagem, container, rede, volumes e operação |
| 2 | [MongoDB, SeaweedFS, Parquet e Medalhão](02-dados-e-persistencia.md) | Distinguir catálogo, documentos, objetos e camadas de qualidade |
| 3 | [Regressão logística, FastAPI e gateway](03-modelo-e-inferencia.md) | Reconstruir uma predição e seu caminho HTTP |
| 4 | [Kafka e processamento de lotes](04-kafka-e-lotes.md) | Explicar publicação durável, offsets, reentrega e recuperação |

Pré-requisitos: terminal, Python básico, JSON, HTTP e leitura de YAML. Comece com `make help`, prepare o `.env` conforme o [runbook](../runbook.md), execute `make subir` e consulte `make interfaces`. Os roteiros assumem os serviços saudáveis. Não use `make derrubar` durante a preparação: ele apaga volumes; `make parar` os preserva.

A [entrega do Checkpoint 2](../entregas/checkpoint-2.md) reúne o contrato, a demonstração e as evidências medidas. `make testar-sd`, `make integrar-sd` e `make demo-sd` executam código versionado. O teste de falhas é separado: interrompe serviços locais temporariamente e os restaura ao final; execute-o sem outra demonstração concorrente.

Para apresentar, percorra uma cotação síncrona e um lote até o MongoDB/Kafka UI. Identifique cada fronteira de processo, o momento em que a resposta fica durável e a diferença entre uma falha e uma recusa comercial. Probabilidade de aceite não é recomendação de preço: o solver, Spark, Airflow, Kubernetes e a interface final pertencem às próximas etapas.

O material será ampliado no mesmo commit de cada implementação validada, com referências oficiais, arquivos relevantes, exercício, resultado esperado e perguntas. Não substituir documentação histórica ou transformar tecnologia apenas planejada em implementada.
