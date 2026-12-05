FROM python:3.13.5-slim-bookworm
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app:/app/pipelines OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLCONFIGDIR=/tmp/matplotlib
COPY otimizacao/requirements-lock.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY comercial /app/comercial
COPY modelos/aceite-v1 /app/modelos/aceite-v1
COPY sd /app/sd
COPY pipelines /app/pipelines
COPY industrial /app/industrial
COPY configs /app/configs
COPY otimizacao /app/otimizacao
COPY docs/resultados/os-v1 /app/docs/resultados/os-v1
CMD ["uvicorn", "otimizacao.servico:app", "--host", "0.0.0.0", "--port", "8000"]
