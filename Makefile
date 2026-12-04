.DEFAULT_GOAL := help

.PHONY: help subir parar logs testar inspecionar derrubar interfaces
help:
	@printf '%s\n' \
	  'AcmeTech — comandos disponíveis' \
	  '  make subir              Constrói e inicia a Fundação no Docker Compose' \
	  '  make parar              Encerra o Compose preservando os volumes' \
	  '  make derrubar           Encerra o Compose e APAGA os volumes da Fundação' \
	  '  make logs               Acompanha logs (SERVICO_LOG=ingestao por padrão)' \
	  '  make interfaces         Lista as interfaces configuradas da Fundação' \
	  '  make inspecionar        Lista a Bronze e exibe uma amostra Parquet' \
	  '  make pipeline-bronze    Reexecuta a ingestão Bronze (LOTES=3)' \
	  '  make testar             Executa o teste da Fundação no container' \
	  '  make gerar-comercial    Gera clientes e cotações sintéticas em Parquet' \
	  '  make treinar-comercial  Treina e avalia a regressão logística offline' \
	  '  make testar-comercial   Executa a suíte local, incluindo a Fundação' \
	  '  make diagramas          Regenera os três SVGs usando D2 e TALA' \
	  '' \
	  'Comercial: PYTHON_COMERCIAL, PERFIL_COMERCIAL, DADOS_COMERCIAIS, MODELO_COMERCIAL.' \
	  'Pré-requisitos e resultados: docs/resultados/aceite-v1.md e docs/runbook.md.'

subir:
	docker compose up --build -d

parar:
	docker compose down

SERVICO_LOG ?= ingestao
logs:
	docker compose logs -f $(SERVICO_LOG)

testar:
	docker compose run --rm --no-deps ingestao python -m pytest -v tests/test_fundacao.py

LOTES ?= 3
.PHONY: pipeline-bronze
pipeline-bronze:
	docker compose run --rm --no-deps ingestao python ingestao_bronze.py --lotes $(LOTES)

interfaces:
	@printf '%s\n' \
	  'Interfaces da Fundação — requerem make subir:' \
	  '  Mongo Express:       http://localhost:8081' \
	  '  SeaweedFS Filer:     http://localhost:8888' \
	  '  SeaweedFS Master:    http://localhost:9333'

inspecionar:
	docker compose run --rm --no-deps ingestao python -c "import io, os, boto3, pandas as pd; from botocore.config import Config; s3=boto3.client('s3', endpoint_url=os.getenv('ENDPOINT_S3','http://seaweedfs:8333'), aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID','acmetech'), aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY','acmetech123'), config=Config(s3={'addressing_style':'path'})); bucket=os.getenv('BUCKET_S3','acmetech-lake'); objs=s3.list_objects_v2(Bucket=bucket, Prefix='bronze/').get('Contents', []); print('Objetos na Bronze:', len(objs)); [print(' -', o['Key'], o['Size'], 'bytes') for o in objs]; obj=s3.get_object(Bucket=bucket, Key=objs[-1]['Key']) if objs else None; print('\nAmostra do último lote:\n', pd.read_parquet(io.BytesIO(obj['Body'].read())).head(10).to_string(index=False)) if obj else None"

derrubar:
	docker compose down -v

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
	PYTHONPATH=.:pipelines $(PYTHON_COMERCIAL) -m pytest -q tests
