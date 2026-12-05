import base64
import hashlib
import io
import json
import math
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd

from industrial.armazenamento import Lakehouse, ler_catalogo, mongo
from industrial.configuracao import carregar, identificador, instante
from industrial.contratos import ContratoGold


def inventario(lake, prefixos):
    objetos = {}
    for prefixo in prefixos:
        for pagina in lake.s3.get_paginator("list_objects_v2").paginate(
            Bucket=lake.bucket, Prefix=prefixo
        ):
            for o in pagina.get("Contents", []):
                objetos[o["Key"]] = {"etag": o["ETag"], "bytes": o["Size"]}
    return objetos


def requisicao(caminho, metodo="GET", dados=None):
    credenciais = f"{os.getenv('USUARIO_AIRFLOW', 'acmetech')}:{os.getenv('SENHA_AIRFLOW', 'acmetech-local')}"
    req = urllib.request.Request(
        os.getenv("URL_AIRFLOW", "http://airflow:8080") + caminho,
        method=metodo,
        data=json.dumps(dados).encode() if dados is not None else None,
        headers={
            "Content-Type": "application/json",
            "Authorization": "Basic " + base64.b64encode(credenciais.encode()).decode(),
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resposta:
        return json.load(resposta)


def executar_dag():
    dag = "/api/v1/dags/acmetech_industrial_v1"
    for _ in range(90):
        try:
            requisicao(dag, "PATCH", {"is_paused": False})
            break
        except urllib.error.HTTPError as erro:
            if erro.code != 404:
                raise
            time.sleep(2)
    else:
        raise RuntimeError("DAG não foi registrada pelo scheduler.")
    run_id = "validacao-" + uuid4().hex
    inicio = time.monotonic()
    requisicao(dag + "/dagRuns", "POST", {"dag_run_id": run_id})
    for _ in range(450):
        estado = requisicao(dag + "/dagRuns/" + run_id)
        if estado["state"] in {"success", "failed"}:
            break
        time.sleep(2)
    else:
        raise RuntimeError("DAG excedeu 15 minutos de espera.")
    tarefas = requisicao(dag + "/dagRuns/" + run_id + "/taskInstances")[
        "task_instances"
    ]
    if (
        estado["state"] != "success"
        or len(tarefas) != 4
        or any(t["state"] != "success" for t in tarefas)
    ):
        raise AssertionError(f"DAG não validada: {run_id}, {estado['state']}")
    return {
        "dag_run_id": run_id,
        "estado": estado["state"],
        "duracao_s": time.monotonic() - inicio,
        "tarefas": [
            {
                k: t[k]
                for k in ["task_id", "state", "try_number", "start_date", "end_date"]
            }
            for t in tarefas
        ],
    }


def amostra_manual(config, lake, manifesto):
    dataset = identificador(config)
    bronze = manifesto["silver"]["bronze"]
    brutas = {
        a["chave"].split("/")[-2]: pd.read_parquet(io.BytesIO(lake.ler(a["chave"])))
        for a in bronze["arquivos"]
    }
    catalogo = ler_catalogo(dataset)
    maquina = next(m for m in catalogo["maquinas"] if m["maquina_id"] == "M-01")
    r = next(r for r in config["recursos"] if r["maquina_id"] == "M-01")
    campos = {
        "temperatura": "temp_c",
        "vibracao": "vibracao_mms",
        "pressao": "pressao_bar",
        "potencia": "consumo_kw",
    }
    leituras = (
        brutas["telemetria"]
        .query("maquina_id == 'M-01'")
        .sort_values("registro_id")
        .drop_duplicates("evento_id")
    )
    for s in maquina["sensores"]:
        leituras = leituras[
            leituras[campos[s["tipo"]]].between(s["min_valido"], s["max_valido"])
        ]
    producao = brutas["producao"].query("maquina_id == 'M-01'")
    e, h = 0.0, 0.0
    for p in producao.to_dict("records"):
        rows = [
            l
            for l in leituras.to_dict("records")
            if instante(p["periodo_inicio"])
            <= instante(l["timestamp_evento"])
            <= instante(p["periodo_fim"])
        ]
        rows.sort(key=lambda l: instante(l["timestamp_evento"]))
        for a, b in zip(rows, rows[1:]):
            dt = (
                instante(b["timestamp_evento"]) - instante(a["timestamp_evento"])
            ).total_seconds() / 3600
            if 0 < dt <= config["intervalo_minutos"] / 60 * 1.01:
                e += a["consumo_kw"] * dt
                h += dt
    cobertura = h / producao.horas_operacao.sum()
    energia = e / cobertura * r["tarifa_brl_kwh"] / producao.quantidade_produzida.sum()
    mp = r["material_base_brl_un"] * (
        1
        - r["fracao_importada"]
        + r["fracao_importada"]
        * config["cambio_cenario_brl_usd"]
        / config["cambio_base_brl_usd"]
    )
    cif = r["cif_fixo_brl"] / (
        r["produtividade_unid_h"] * r["horas_normais_equivalentes"]
    )
    d = brutas["demanda"].query("maquina_id == 'M-01'").iloc[0]
    esperado = {
        "cpv_brl_un": mp + r["mod_brl_un"] + energia + cif,
        "incremental_brl_un": mp + energia + r["mod_brl_un"] * r["fracao_mod_evitavel"],
        "energia_kwh_integrada": e,
        "cobertura_energia": cobertura,
        "carga_regular_h": d.demanda_regular_un / r["produtividade_unid_h"],
        "capacidade_residual_h": r["horas_programadas"] * r["eficiencia"]
        - d.demanda_regular_un / r["produtividade_unid_h"],
    }
    observado = {}
    for tabela in manifesto["arquivos"]:
        observado.update(
            lake.tabela(tabela["prefixo"])
            .query("maquina_id == 'M-01'")
            .iloc[0]
            .to_dict()
        )
    for k, v in esperado.items():
        if not math.isclose(v, float(observado[k]), rel_tol=1e-10, abs_tol=1e-9):
            raise AssertionError(f"Amostra manual não reconciliada: {k}.")
    return {
        "maquina_id": "M-01",
        "esperado": esperado,
        "observado": {k: float(observado[k]) for k in esperado},
        "tolerancia_absoluta": 1e-9,
        "tolerancia_relativa": 1e-10,
    }


def main():
    config = carregar()
    dataset = identificador(config)
    lake = Lakehouse()
    protegidos = inventario(lake, ["bronze/sensores/", "bronze/comercial/"])
    with mongo() as cliente:
        banco = cliente[os.getenv("BANCO_MONGO", "acmetech")]
        legado = {
            n: list(
                banco[n]
                .find({}, {"_id": 0})
                .sort("maquina_id" if n == "maquinas" else "sku", 1)
            )
            for n in ["maquinas", "custos_sku"]
        }
    primeira = executar_dag()
    prefixos = [
        f"{camada}/industrial/v1/dataset={dataset}/"
        for camada in ["bronze", "silver", "gold"]
    ]
    antes = inventario(lake, prefixos)
    segunda = executar_dag()
    depois = inventario(lake, prefixos)
    assert antes == depois, "A reexecução alterou objetos do mesmo dataset."
    assert protegidos == inventario(
        lake, ["bronze/sensores/", "bronze/comercial/"]
    ), "Bases anteriores alteradas."
    with mongo() as cliente:
        banco = cliente[os.getenv("BANCO_MONGO", "acmetech")]
        for n, linhas in legado.items():
            assert linhas == list(
                banco[n]
                .find({}, {"_id": 0})
                .sort("maquina_id" if n == "maquinas" else "sku", 1)
            ), "Catálogo legado alterado."
    manifesto = json.loads(lake.ler(prefixos[-1] + "manifesto.json"))
    metricas = json.loads(lake.ler(prefixos[-1] + "validacao.json"))
    contratos = {
        a["tabela"]: json.loads(
            lake.tabela(a["prefixo"]).to_json(orient="records", double_precision=15)
        )
        for a in manifesto["arquivos"]
    }
    ContratoGold.model_validate(contratos)
    for tabela in manifesto["silver"]["tabelas"].values():
        assert tabela["recebidos"] == tabela["aprovados"] + tabela["rejeitados"]
        assert len(lake.tabela(tabela["prefixo_validos"])) == tabela["aprovados"]
        assert len(lake.tabela(tabela["prefixo_rejeitados"])) == tabela["rejeitados"]
        for o in tabela["objetos"]:
            assert hashlib.sha256(lake.ler(o["chave"])).hexdigest() == o["sha256"]
    for arquivo in manifesto["arquivos"]:
        for o in arquivo["objetos"]:
            assert hashlib.sha256(lake.ler(o["chave"])).hexdigest() == o["sha256"]
    interfaces = {}
    for nome, url in [
        ("portal", "http://portal:8000/"),
        ("swagger", "http://gateway:8000/docs"),
        ("kafka_ui", "http://kafka-ui:8080/"),
        ("mongo_express", "http://mongo-express:8081/"),
        ("filer", "http://seaweedfs:8888/"),
        ("master", "http://seaweedfs:9333/"),
        ("airflow", "http://airflow:8080/login/"),
    ]:
        with urllib.request.urlopen(url, timeout=20) as resposta:
            interfaces[nome] = resposta.status
            assert resposta.status == 200
    with urllib.request.urlopen(
        "http://portal:8000/api/indicadores", timeout=30
    ) as resposta:
        painel = json.load(resposta)
        assert painel["dataset_id"] == dataset and len(painel["custos"]) == 7
    evidencia = {
        "executado_em": datetime.now(timezone.utc).isoformat(),
        "dataset_id": dataset,
        "dag_primeira_execucao": primeira,
        "dag_reexecucao": segunda,
        "objetos_antes": len(antes),
        "objetos_depois": len(depois),
        "objetos_anteriores_preservados": len(protegidos),
        "catalogo_legado_preservado": True,
        "metricas": metricas,
        "amostra_manual": amostra_manual(config, lake, manifesto),
        "interfaces_http": interfaces,
    }
    Path("/evidencias/integracao-id.json").write_text(
        json.dumps(evidencia, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    Path("/evidencias/contratos-gold.json").write_text(
        json.dumps(contratos, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    print(json.dumps(evidencia, ensure_ascii=False))


if __name__ == "__main__":
    main()
