FROM python:3.13.5-slim-bookworm
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app:/app/pipelines \
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
COPY sd/requirements-lock.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY comercial /app/comercial
COPY configs /app/configs
COPY modelos/aceite-v1 /app/modelos/aceite-v1
COPY pipelines /app/pipelines
COPY sd /app/sd
RUN python -m sd.swagger
COPY scripts /app/scripts
COPY tests /app/tests
CMD ["uvicorn", "sd.inferencia:app", "--host", "0.0.0.0", "--port", "8000"]
