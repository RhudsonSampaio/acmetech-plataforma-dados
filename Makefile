.DEFAULT_GOAL := help

COMPOSE_SD = docker compose -f docker-compose.yml -f docker-compose.sd.yml

.PHONY: help subir parar logs testar inspecionar derrubar interfaces
help:
	@printf '%s\n' \
	  'AcmeTech — comandos disponíveis' \
	  '  make subir              Constrói e inicia Fundação e serviços de SD' \
	  '  make parar              Encerra o Compose preservando os volumes' \
	  '  make derrubar           Encerra o Compose e APAGA os volumes locais (MongoDB, SeaweedFS e Kafka)' \
	  '  make logs               Acompanha logs (SERVICO_LOG=ingestao por padrão)' \
	  '  make interfaces         Lista as interfaces da Fundação e de SD' \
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
	  '  make diagramas          Regenera os três SVGs usando D2 e TALA' \
	  '' \
	  'Comercial: PYTHON_COMERCIAL, PERFIL_COMERCIAL, DADOS_COMERCIAIS, MODELO_COMERCIAL.' \
	  'Pré-requisitos e resultados: docs/resultados/aceite-v1.md e docs/runbook.md.' \
	  'SD: PYTHON_SD para o roteiro de falhas; docs/entregas/checkpoint-2.md.'

subir:
	$(COMPOSE_SD) up --build -d

parar:
	$(COMPOSE_SD) down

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
	@printf '%s\n' \
	  'Interfaces locais — requerem make subir:' \
	  '  Gateway / Swagger:    http://localhost:8080/docs' \
	  '  Gateway / saúde:      http://localhost:8080/health/ready' \
	  '  Kafka UI:             http://localhost:8082' \
	  '  Mongo Express:       http://localhost:8081' \
	  '  SeaweedFS Filer:     http://localhost:8888' \
	  '  SeaweedFS Master:    http://localhost:9333'

inspecionar:
	$(COMPOSE_SD) run --rm --no-deps ingestao python -c "import io, os, boto3, pandas as pd; from botocore.config import Config; s3=boto3.client('s3', endpoint_url=os.getenv('ENDPOINT_S3','http://seaweedfs:8333'), aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID','acmetech'), aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY','acmetech123'), config=Config(s3={'addressing_style':'path'})); bucket=os.getenv('BUCKET_S3','acmetech-lake'); objs=s3.list_objects_v2(Bucket=bucket, Prefix='bronze/sensores/').get('Contents', []); print('Objetos na Bronze de sensores:', len(objs)); [print(' -', o['Key'], o['Size'], 'bytes') for o in objs]; obj=s3.get_object(Bucket=bucket, Key=objs[-1]['Key']) if objs else None; print('\nAmostra do último lote:\n', pd.read_parquet(io.BytesIO(obj['Body'].read())).head(10).to_string(index=False)) if obj else None"

derrubar:
	$(COMPOSE_SD) down -v

D2 ?= d2

.PHONY: diagramas
diagramas:
	$(D2) --layout=tala docs/diagramas/arquitetura.d2 docs/diagramas/arquitetura.svg
	$(D2) --layout=tala docs/diagramas/fundacao.d2 docs/diagramas/fundacao.svg
	$(D2) --layout=tala docs/diagramas/implantacao.d2 docs/diagramas/implantacao.svg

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
	$(COMPOSE_SD) run --rm --no-deps ferramentas-sd python -m pytest -q tests --junitxml=/evidencias/junit-sd.xml

integrar-sd:
	$(COMPOSE_SD) run --rm --no-deps ferramentas-sd python -m scripts.integrar_sd

demo-sd:
	$(COMPOSE_SD) run --rm --no-deps ferramentas-sd python -m scripts.demonstrar_sd

publicar-comercial:
	$(COMPOSE_SD) run --rm --no-deps ferramentas-sd python -m sd.publicar_comercial --dados /dados/comercial/$(PERFIL_COMERCIAL) --evidencia /evidencias/publicacao-$(PERFIL_COMERCIAL).json

PYTHON_SD ?= $(PYTHON_COMERCIAL)
.PHONY: validar-falhas-sd
validar-falhas-sd:
	$(PYTHON_SD) -m scripts.validar_falhas_sd
