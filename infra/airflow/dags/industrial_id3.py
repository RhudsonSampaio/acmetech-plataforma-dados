import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone

from airflow import DAG
from airflow.operators.python import PythonOperator


def executar(etapa):
    base = os.getenv("URL_SPARK", "http://spark:8000")
    url = base + "/etapas/" + etapa
    if etapa == "ptax":
        url = os.getenv("URL_MONITORAMENTO", "http://streaming-id3:8000") + "/cambio"
    req = urllib.request.Request(
        url, data=b"{}", headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=600) as resposta:
        resultado = json.load(resposta)
    print(json.dumps(resultado, ensure_ascii=False))
    return resultado


with DAG(
    dag_id="acmetech_industrial_id3",
    description="Batch preservado e enriquecimento PTAX complementar",
    start_date=datetime(2026, 12, 15, tzinfo=timezone.utc),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(seconds=15),
        "execution_timeout": timedelta(minutes=12),
    },
    tags=["ID", "entrega-3"],
) as dag:
    tarefas = [
        PythonOperator(task_id=e, python_callable=executar, op_kwargs={"etapa": e})
        for e in ["bronze", "silver", "gold", "validar", "ptax"]
    ]
    for a, b in zip(tarefas, tarefas[1:]):
        a >> b
