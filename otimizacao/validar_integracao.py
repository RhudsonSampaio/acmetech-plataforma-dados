import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import httpx
import numpy as np

from industrial.armazenamento import Lakehouse
from otimizacao.integracao import conferir_inferencia, ler_snapshot, serializar
from otimizacao.modelagem import Problema
from otimizacao.preditor import Preditor


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demonstrar", action="store_true")
    args = parser.parse_args()
    snapshot = ler_snapshot(os.getenv("PASTA_ENTRADAS_OS", "docs/resultados/os-v1"))
    preditor = Preditor()
    lake = Lakehouse()
    corpo = lake.ler(snapshot["manifesto_chave"])
    assert hashlib.sha256(corpo).hexdigest() == snapshot["manifesto_sha256"]
    inventario = {
        o["Key"]: (o["ETag"], o["Size"])
        for pagina in lake.s3.get_paginator("list_objects_v2").paginate(
            Bucket=lake.bucket
        )
        for o in pagina.get("Contents", [])
    }
    evidencias = {
        "executado_em": datetime.now(timezone.utc).isoformat(),
        "dataset_gold": snapshot["manifesto"]["dataset_id"],
        "modelo_sha256": snapshot["modelo_sha256"],
        "cenarios": {},
        "vendas_executadas": False,
    }
    url = os.getenv("URL_PORTAL", "http://localhost:8083")
    for cenario in snapshot["configuracao"]["cenarios"]:
        r = httpx.post(
            url + "/api/precificacao", json={"cenario": cenario}, timeout=120
        )
        r.raise_for_status()
        d = r.json()
        assert d["status"] == "recomendacao_viavel" and not d["venda_executada"]
        assert len(d["cotacoes"]) == 21 and len(d["capacidade"]) == 7
        p = Problema(d["carteira"], snapshot, preditor, snapshot["configuracao"])
        for estrategia in d["estrategias"]:
            metricas = p.avaliar(estrategia["precos"])
            assert metricas["viavel"] == estrategia["viavel"]
            assert np.isclose(
                metricas["contribuicao_esperada_brl"],
                estrategia["contribuicao_esperada_brl"],
                atol=1e-8,
            )
        precos = np.array([q["preco_recomendado"] for q in d["cotacoes"]])
        assert p.avaliar(precos)["viavel"]
        inferencia = conferir_inferencia(p, precos)
        evidencias["cenarios"][cenario] = {
            "http": r.status_code,
            "latencia_portal_s": r.elapsed.total_seconds(),
            "cotacoes": len(d["cotacoes"]),
            "recursos": len(d["capacidade"]),
            "inferencia": inferencia,
            "estrategias": [
                {
                    k: v
                    for k, v in e.items()
                    if k
                    in [
                        "metodo",
                        "viavel",
                        "contribuicao_esperada_brl",
                        "violacao_maxima_h",
                        "tempo_s",
                    ]
                }
                for e in d["estrategias"]
            ],
        }
        if args.demonstrar:
            print(
                json.dumps(
                    {
                        "cenario": cenario,
                        "metodo": d["metodo"],
                        "estrategias": evidencias["cenarios"][cenario]["estrategias"],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
    r = httpx.post(url + "/api/precificacao", json={"cenario": "invalido"}, timeout=30)
    assert r.status_code == 422
    evidencias["entrada_invalida_http"] = r.status_code
    inviavel = d["carteira"]
    for c in inviavel["cotacoes"]:
        c["quantidade"] = 5000
    r = httpx.post(url + "/api/precificacao", json={"carteira": inviavel}, timeout=30)
    r.raise_for_status()
    assert r.json()["status"] == "inviavel" and r.json()["cotacoes"] == []
    evidencias["inviavel_sem_recomendacao"] = True
    depois = {
        o["Key"]: (o["ETag"], o["Size"])
        for pagina in lake.s3.get_paginator("list_objects_v2").paginate(
            Bucket=lake.bucket
        )
        for o in pagina.get("Contents", [])
    }
    assert depois == inventario
    evidencias["objetos_lakehouse_preservados"] = len(inventario)
    destino = Path("/evidencias/os-v1/integracao.json")
    if not args.demonstrar:
        destino.write_bytes(serializar(evidencias))
    print(serializar(evidencias).decode())


if __name__ == "__main__":
    main()
