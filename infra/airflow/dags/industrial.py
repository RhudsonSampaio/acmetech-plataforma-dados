import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone

from airflow import DAG
from airflow.operators.python import PythonOperator


def executar_etapa(etapa):
    url = os.getenv("URL_SPARK", "http://spark:8000") + f"/etapas/{etapa}"
    req = urllib.request.Request(
        url, data=b"{}", headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=600) as resposta:
        resultado = json.load(resposta)
    print(json.dumps(resultado, ensure_ascii=False))
    return {"etapa": etapa, "dataset_id": resultado["resultado"]["dataset_id"]}


with DAG(
    dag_id="acmetech_industrial_v1",
    description="Bronze, Silver, Gold e qualidade industrial",
    start_date=datetime(2026, 12, 4, tzinfo=timezone.utc),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(seconds=15),
        "execution_timeout": timedelta(minutes=12),
    },
    tags=["ID", "entrega-2"],
) as dag:
    bronze, silver, gold, validar = [
        PythonOperator(
            task_id=etapa, python_callable=executar_etapa, op_kwargs={"etapa": etapa}
        )
        for etapa in ["bronze", "silver", "gold", "validar"]
    ]
    bronze >> silver >> gold >> validar
