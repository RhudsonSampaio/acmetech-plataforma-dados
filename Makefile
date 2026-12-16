.DEFAULT_GOAL := help

COMPOSE_SD = docker compose

.PHONY: help subir parar logs testar inspecionar derrubar interfaces
help:
	@printf '%s\n' \
	  'AcmeTech: comandos disponíveis' \
	  '  make subir              Constrói e inicia Fundação e serviços de SD' \
	  '  make parar              Encerra o Compose preservando os volumes' \
	  '  make derrubar           Encerra o Compose e APAGA os volumes locais, incluindo Airflow' \
	  '  make logs               Acompanha logs (SERVICO_LOG=ingestao por padrão)' \
	  '  make interfaces         Lista as interfaces da Fundação, SD e ID' \
	  '  make inspecionar        Lista a Bronze e exibe uma amostra Parquet' \
	  '  make pipeline-bronze    Reexecuta a ingestão Bronze (LOTES=3)' \
	  '  make testar             Executa o teste da Fundação no container' \
	  '  make gerar-comercial    Gera clientes e cotações sintéticas em Parquet' \
	  '  make treinar-comercial  Treina e avalia a regressão logística offline' \
	  '  make testar-comercial   Executa testes comerciais e da Fundação' \
	  '  make testar-sd          Executa todos os testes unitários no container SD' \
	  '  make integrar-sd        Executa testes reais de HTTP, MongoDB e Kafka' \
	  '  make validar-falhas-sd Testa parada e recuperação de serviços de SD' \
	  '  make demo-sd            Demonstra inferência e lote, com métricas' \
	  '  make publicar-comercial Publica Parquets e manifesto no SeaweedFS' \
	  '  make subir-id           Constrói e inicia Spark, Airflow e portal local' \
	  '  make pipeline-id        Executa Bronze, Silver, Gold e validações' \
	  '  make testar-id          Executa testes industriais e da Fundação' \
	  '  make integrar-id        Valida DAG real, reexecução e contratos Gold' \
	  '  make demo-id            Exibe os contratos e métricas da Gold publicada' \
	  '  make subir-os           Constrói e inicia otimização e atualiza o portal' \
	  '  make congelar-os        Congela Gold e contexto comercial publicados' \
	  '  make experimentar-os    Reproduz experimentos e figuras do snapshot de OS' \
	  '  make testar-os          Executa testes de modelagem, métodos e serviço' \
	  '  make integrar-os        Confere Gold, inferência e portal reais' \
	  '  make demo-os            Demonstra a recomendação no portal' \
	  '  make validar-portal     Valida cotação, carteira e auditorias reais' \
	  '  make inspecionar-portal Inspeciona o portal em Chrome (Node e ws)' \
	  '  make preparar-k8s       Confere ferramentas e gera credenciais locais ignoradas' \
	  '  make subir-k8s          Implanta SD isolado em kind (sem usar volumes do Compose)' \
	  '  make parar-k8s          Para os nós kind preservando dados e credenciais' \
	  '  make status-k8s         Consulta nós, pods, HPA e volumes do kind' \
	  '  make interfaces-k8s     Lista HTTPS/Swagger, Prometheus e Grafana locais' \
	  '  make logs-k8s           Consulta logs SD; RASTRO=trace_id filtra a correlação' \
	  '  make testar-sd-final    Executa regressões SD, ID e OS em arquivos próprios' \
	  '  make regredir-compose-sd-final Verifica HTTP, lotes e interfaces no Compose' \
	  '  make token-sd           Emite JWT de demonstração em arquivo ignorado' \
	  '  make coordenacao-sd-final Valida exclusividade e fencing entre réplicas' \
	  '  make validar-sd-final   Valida fluxos, segurança e observabilidade no kind' \
	  '  make carga-sd-final     Mede carga HTTP e aumento/redução do HPA' \
	  '  make falhas-sd-final    Interrompe e restaura somente componentes do kind' \
	  '  make subir-id3         Inicia streaming, simulador e monitoramento industrial' \
	  '  make testar-id3        Executa testes de ID e ID3, com evidências próprias' \
	  '  make integrar-id3      Valida streaming, alertas, qualidade e PTAX reais' \
	  '  make demo-id3          Consulta telemetria, janelas e alertas processados' \
	  '  make anomalia-id3      Injeta temperatura acima do limite da M-01' \
	  '  make falha-api-id3     Demonstra fallback PTAX sem parar serviços' \
	  '  make parar-id3         Para só o streaming e simulador, preservando estado' \
	  '  make atualizar-cambio-id3 Consulta PTAX e publica custos complementares' \
	  '  make qualidade-id3     Envia registro inválido e consulta a rejeição' \
	  '  make batch-id3         Valida DAG batch e reexecução sem duplicar' \
	  '  make retomar-id3       Reinicia só ID3 e valida reentrega' \
	  '  make reproduzir-id3    Ensaiar versão modificada em projeto isolado' \
	  '  make diagramas          Regenera os cinco SVGs usando D2 e TALA' \
	  '' \
	  'Comercial: PYTHON_COMERCIAL, PERFIL_COMERCIAL, DADOS_COMERCIAIS, MODELO_COMERCIAL.' \
	  'Pré-requisitos e resultados: docs/resultados/aceite-v1.md e docs/runbook.md.' \
	  'SD: PYTHON_SD para o roteiro de falhas; docs/entregas/checkpoint-2.md.'

subir:
	$(COMPOSE_SD) up --build -d

parar:
	$(COMPOSE_SD) --profile id --profile os down

SERVICO_LOG ?= ingestao
logs:
	$(COMPOSE_SD) logs -f $(SERVICO_LOG)

testar:
	$(COMPOSE_SD) run --rm --no-deps ingestao python -m pytest -v tests/test_fundacao.py

LOTES ?= 3
.PHONY: pipeline-bronze
pipeline-bronze:
	$(COMPOSE_SD) run --rm --no-deps ingestao python ingestao_bronze.py --lotes $(LOTES)

interfaces:
	@$(COMPOSE_SD) --profile id config --format json | python3 scripts/interfaces.py
	@$(PYTHON_K8S) -m scripts.kubernetes interfaces

inspecionar:
	$(COMPOSE_SD) run --rm --no-deps ingestao python -c "import io, os, boto3, pandas as pd; from botocore.config import Config; s3=boto3.client('s3', endpoint_url=os.getenv('ENDPOINT_S3','http://seaweedfs:8333'), aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID','acmetech'), aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY','acmetech123'), config=Config(s3={'addressing_style':'path'})); bucket=os.getenv('BUCKET_S3','acmetech-lake'); objs=s3.list_objects_v2(Bucket=bucket, Prefix='bronze/sensores/').get('Contents', []); print('Objetos na Bronze de sensores:', len(objs)); [print(' -', o['Key'], o['Size'], 'bytes') for o in objs]; obj=s3.get_object(Bucket=bucket, Key=objs[-1]['Key']) if objs else None; print('\nAmostra do último lote:\n', pd.read_parquet(io.BytesIO(obj['Body'].read())).head(10).to_string(index=False)) if obj else None"

derrubar:
	$(COMPOSE_SD) --profile id --profile os down -v

D2 ?= d2

.PHONY: diagramas
diagramas:
	$(D2) --layout=tala docs/diagramas/arquitetura.d2 docs/diagramas/arquitetura.svg
	$(D2) --layout=tala docs/diagramas/fundacao.d2 docs/diagramas/fundacao.svg
	$(D2) --layout=tala docs/diagramas/implantacao.d2 docs/diagramas/implantacao.svg
	$(D2) --layout=tala docs/diagramas/sd-final.d2 docs/diagramas/sd-final.svg
	$(D2) --layout=tala docs/diagramas/entrega-3.d2 docs/diagramas/entrega-3.svg

PYTHON_COMERCIAL ?= python3
PERFIL_COMERCIAL ?= desenvolvimento
DADOS_COMERCIAIS ?= artefatos/comercial/$(PERFIL_COMERCIAL)
MODELO_COMERCIAL ?= artefatos/modelos/$(PERFIL_COMERCIAL)

.PHONY: gerar-comercial treinar-comercial testar-comercial
gerar-comercial:
	$(PYTHON_COMERCIAL) -m comercial.gerar --perfil $(PERFIL_COMERCIAL) --saida $(DADOS_COMERCIAIS)

treinar-comercial:
	$(PYTHON_COMERCIAL) -m comercial.treinar --dados $(DADOS_COMERCIAIS) --saida $(MODELO_COMERCIAL)

testar-comercial:
	PYTHONPATH=.:pipelines $(PYTHON_COMERCIAL) -m pytest -q tests/test_comercial.py tests/test_fundacao.py

.PHONY: testar-sd integrar-sd demo-sd publicar-comercial
testar-sd:
	$(COMPOSE_SD) run --build --rm --no-deps ferramentas-sd python -m pytest -q tests --junitxml=/evidencias/junit-sd.xml

integrar-sd:
	$(COMPOSE_SD) run --build --rm --no-deps -v "$(EVIDENCIAS_SD_FINAL):/evidencias" ferramentas-sd python -m scripts.integrar_sd

demo-sd:
	$(COMPOSE_SD) run --build --rm --no-deps -v "$(EVIDENCIAS_SD_FINAL):/evidencias" ferramentas-sd python -m scripts.demonstrar_sd

publicar-comercial:
	$(COMPOSE_SD) run --build --rm --no-deps ferramentas-sd python -m sd.publicar_comercial --dados /dados/comercial/$(PERFIL_COMERCIAL) --evidencia /evidencias/publicacao-$(PERFIL_COMERCIAL).json

PYTHON_SD ?= $(PYTHON_COMERCIAL)
.PHONY: validar-falhas-sd
validar-falhas-sd:
	$(PYTHON_SD) -m scripts.validar_falhas_sd

.PHONY: subir-id pipeline-id testar-id integrar-id demo-id
subir-id:
	$(COMPOSE_SD) --profile id build spark
	$(COMPOSE_SD) --profile id up -d spark portal postgres-airflow airflow-init airflow airflow-scheduler

pipeline-id:
	$(COMPOSE_SD) --profile id exec -T spark python -m industrial pipeline

testar-id:
	$(COMPOSE_SD) --profile id run --build --rm --no-deps spark env PYTHONPATH=.:pipelines python -m pytest -q industrial/testes tests/test_fundacao.py --junitxml=/evidencias/junit-id.xml

integrar-id:
	$(COMPOSE_SD) --profile id exec -T spark python -m industrial.validar_integracao

demo-id:
	$(COMPOSE_SD) --profile id exec -T portal python -c "import json,urllib.request; d=json.load(urllib.request.urlopen('http://localhost:8000/api/indicadores')); print(json.dumps(d,ensure_ascii=False,indent=2))"

REPETICOES_OS ?= 30
.PHONY: subir-os congelar-os experimentar-os testar-os integrar-os demo-os
subir-os:
	$(COMPOSE_SD) --profile os build otimizacao
	$(COMPOSE_SD) --profile id build spark
	$(COMPOSE_SD) --profile id --profile os up -d otimizacao portal

congelar-os:
	$(COMPOSE_SD) --profile os run --rm --no-deps otimizacao python -m otimizacao congelar --saida /dados/otimizacao/v1

experimentar-os:
	$(COMPOSE_SD) --profile os run --rm --no-deps otimizacao python -m otimizacao experimentos --entradas /evidencias/os-v1 --saida /dados/otimizacao/experimentos --repeticoes $(REPETICOES_OS)

testar-os:
	$(COMPOSE_SD) --profile os run --build --rm --no-deps otimizacao python -m pytest -q otimizacao/testes --junitxml=/evidencias/os-v1/junit-os.xml

integrar-os:
	$(COMPOSE_SD) --profile os exec -T otimizacao python -m otimizacao.validar_integracao

demo-os:
	$(COMPOSE_SD) --profile os exec -T otimizacao python -m otimizacao.validar_integracao --demonstrar

.PHONY: validar-portal
validar-portal:
	$(COMPOSE_SD) --profile os run --rm --no-deps otimizacao python -m otimizacao.validar_portal

.PHONY: inspecionar-portal
inspecionar-portal:
	node scripts/inspecionar_portal.cjs


PYTHON_K8S ?= python3
EVIDENCIAS_SD_FINAL ?= $(CURDIR)/docs/entregas/sd-final/validacao-2026-12-15
.PHONY: preparar-k8s subir-k8s parar-k8s status-k8s interfaces-k8s logs-k8s testar-sd-final validar-sd-final carga-sd-final falhas-sd-final
preparar-k8s:
	$(PYTHON_K8S) -m scripts.kubernetes preparar

subir-k8s:
	$(PYTHON_K8S) -m scripts.kubernetes subir

parar-k8s:
	$(PYTHON_K8S) -m scripts.kubernetes parar

status-k8s:
	$(PYTHON_K8S) -m scripts.kubernetes status

interfaces-k8s:
	$(PYTHON_K8S) -m scripts.kubernetes interfaces

logs-k8s:
	$(PYTHON_K8S) -m scripts.kubernetes logs $(if $(RASTRO),--rastro $(RASTRO),)

testar-sd-final:
	@mkdir -p "$(EVIDENCIAS_SD_FINAL)"
	$(COMPOSE_SD) run --build --rm --no-deps --user $$(id -u):$$(id -g) -v "$(EVIDENCIAS_SD_FINAL):/validacao" ferramentas-sd python -m pytest -q -p no:cacheprovider tests --junitxml=/validacao/junit-sd.xml
	$(COMPOSE_SD) --profile os run --rm --no-deps --user $$(id -u):$$(id -g) -v "$(EVIDENCIAS_SD_FINAL):/validacao" otimizacao python -m pytest -q -p no:cacheprovider otimizacao/testes --junitxml=/validacao/junit-os.xml
	$(COMPOSE_SD) --profile id run --rm --no-deps -v "$(EVIDENCIAS_SD_FINAL):/validacao" spark env PYTHONPATH=.:pipelines python -m pytest -q -p no:cacheprovider industrial/testes tests/test_fundacao.py --junitxml=/validacao/junit-id.xml

validar-sd-final:
	$(PYTHON_K8S) -m scripts.validar_entrega_sd coordenacao
	$(PYTHON_K8S) -m scripts.validar_entrega_sd integrar
	$(PYTHON_K8S) -m scripts.validar_entrega_sd observabilidade

carga-sd-final:
	$(PYTHON_K8S) -m scripts.validar_entrega_sd carga

falhas-sd-final:
	$(PYTHON_K8S) -m scripts.validar_entrega_sd falhas

.PHONY: regredir-compose-sd-final
regredir-compose-sd-final:
	$(COMPOSE_SD) -f docker-compose.yml -f infra/compose.sd-final-testes.yaml run --build --rm --no-deps --user $$(id -u):$$(id -g) ferramentas-sd python -m scripts.integrar_sd

.PHONY: token-sd coordenacao-sd-final
token-sd:
	$(PYTHON_K8S) -m scripts.token_sd

coordenacao-sd-final:
	$(PYTHON_K8S) -m scripts.validar_entrega_sd coordenacao

COMPOSE_ID3 = $(COMPOSE_SD) -f docker-compose.yml -f infra/compose.id3.yaml --profile id --profile id3
.PHONY: subir-id3 testar-id3 integrar-id3 demo-id3 anomalia-id3 falha-api-id3 parar-id3
subir-id3:
	$(COMPOSE_SD) --profile id build spark
	$(COMPOSE_ID3) build streaming-id3
	$(COMPOSE_ID3) up -d mongodb seaweedfs kafka kafka-ui mongo-express spark postgres-airflow airflow-init airflow airflow-scheduler kafka-id3-init streaming-id3 simulador-id3 portal

testar-id3:
	$(COMPOSE_ID3) exec -T streaming-id3 env PYTHONPATH=.:pipelines python -m pytest -q industrial/testes industrial/id3/testes tests/test_fundacao.py --junitxml=/evidencias/junit-id3.xml

integrar-id3:
	$(COMPOSE_ID3) exec -T streaming-id3 python -m industrial.id3.validar

demo-id3:
	$(COMPOSE_ID3) exec -T streaming-id3 python -c "import json,urllib.request; print(json.dumps(json.load(urllib.request.urlopen('http://localhost:8000/painel')),ensure_ascii=False,indent=2))"

anomalia-id3:
	$(COMPOSE_ID3) exec -T streaming-id3 python -c "import json,urllib.request; print(json.dumps(json.load(urllib.request.urlopen(urllib.request.Request('http://localhost:8000/anomalia',data=b'{}'))),ensure_ascii=False,indent=2))"

falha-api-id3:
	$(COMPOSE_ID3) exec -T streaming-id3 python -c "import json,urllib.request; print(json.dumps(json.load(urllib.request.urlopen(urllib.request.Request('http://localhost:8000/cambio?falha=true',data=b'{}'),timeout=45)),ensure_ascii=False,indent=2))"

parar-id3:
	$(COMPOSE_ID3) stop simulador-id3 streaming-id3

.PHONY: atualizar-cambio-id3 qualidade-id3 batch-id3 retomar-id3 reproduzir-id3
atualizar-cambio-id3:
	$(COMPOSE_ID3) exec -T streaming-id3 python -c "import json,urllib.request; print(json.dumps(json.load(urllib.request.urlopen(urllib.request.Request('http://localhost:8000/cambio',data=b'{}'),timeout=45)),ensure_ascii=False,indent=2))"

qualidade-id3:
	$(COMPOSE_ID3) exec -T streaming-id3 python -m industrial.id3.validar --apenas-invalido

batch-id3:
	$(COMPOSE_ID3) exec -T streaming-id3 python -m industrial.id3.batch

retomar-id3:
	python3 scripts/retomar_id3.py

reproduzir-id3:
	python3 scripts/reproduzir_id3.py
