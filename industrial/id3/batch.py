import json
import time
from uuid import uuid4
from urllib.error import HTTPError, URLError

from industrial.armazenamento import Lakehouse
from industrial.configuracao import carregar, identificador
from industrial.validar_integracao import inventario, requisicao
from industrial.id3.validar import salvar
from industrial.id3.repositorio import agora


def executar():
    dag = "/api/v1/dags/acmetech_industrial_id3"
    for _ in range(90):
        try:
            requisicao(dag, "PATCH", {"is_paused": False})
            break
        except HTTPError as erro:
            if erro.code not in {404, 502, 503}:
                raise
        except (URLError, TimeoutError):
            pass
        time.sleep(2)
    else:
        raise RuntimeError("Airflow/DAG ID3 não ficou disponível em três minutos.")
    run = "id3-" + uuid4().hex
    inicio = time.monotonic()
    requisicao(dag + "/dagRuns", "POST", {"dag_run_id": run})
    for _ in range(450):
        estado = requisicao(dag + "/dagRuns/" + run)
        if estado["state"] in {"success", "failed"}:
            break
        time.sleep(2)
    tarefas = requisicao(dag + "/dagRuns/" + run + "/taskInstances")["task_instances"]
    assert (
        estado["state"] == "success"
        and len(tarefas) == 5
        and all(t["state"] == "success" for t in tarefas)
    ), estado
    return {
        "run_id": run,
        "estado": estado["state"],
        "tempo_s": time.monotonic() - inicio,
        "tarefas": [
            {
                k: t[k]
                for k in ["task_id", "state", "start_date", "end_date", "try_number"]
            }
            for t in tarefas
        ],
    }


def main():
    lake = Lakehouse()
    dataset = identificador(carregar())
    protegidos = inventario(lake, ["bronze/sensores/", "bronze/comercial/"])
    primeira = executar()
    prefixos = [
        f"{c}/industrial/v1/dataset={dataset}/" for c in ["bronze", "silver", "gold"]
    ]
    antes = inventario(lake, prefixos)
    segunda = executar()
    depois = inventario(lake, prefixos)
    assert antes == depois and protegidos == inventario(
        lake, ["bronze/sensores/", "bronze/comercial/"]
    )
    salvar(
        "batch-idempotencia.json",
        {
            "executado_em": agora().isoformat(),
            "dag": "acmetech_industrial_id3",
            "primeira": primeira,
            "reexecucao": segunda,
            "objetos_antes": len(antes),
            "objetos_depois": len(depois),
            "inventario_identico": True,
            "dataset_id": dataset,
            "objetos_historicos_preservados": len(protegidos),
        },
    )
    print(
        json.dumps(
            {
                "aprovado": True,
                "objetos": len(antes),
                "tempos_s": [primeira["tempo_s"], segunda["tempo_s"]],
            }
        )
    )


if __name__ == "__main__":
    main()
