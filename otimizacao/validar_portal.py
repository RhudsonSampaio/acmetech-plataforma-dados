"""Verificações HTTP do portal, sem modificar evidências acadêmicas anteriores."""

import argparse
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import numpy as np

from otimizacao.integracao import ler_snapshot, serializar
from otimizacao.modelagem import Problema
from otimizacao.preditor import Preditor


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--saida", default="/dados/otimizacao/validacao-portal.json")
    args = parser.parse_args()
    url = os.getenv("URL_PORTAL", "http://localhost:8083")
    s = ler_snapshot(os.getenv("PASTA_ENTRADAS_OS", "docs/resultados/os-v1"))
    preditor = Preditor()
    evidencias = {
        "executado_em": datetime.now(timezone.utc).isoformat(),
        "recursos": [],
        "auditorias": {},
        "modelo_sha256": s["modelo_sha256"],
    }
    with httpx.Client(base_url=url, timeout=120) as cliente:
        catalogo = cliente.get("/api/os/comercial/catalogo?q=ACME").json()
        assert catalogo["total_clientes"] == 5000
        assert (
            len(catalogo["clientes"]) == 1
            and catalogo["clientes"][0]["nome"] == "ACME Corporation"
        )
        for recurso in catalogo["recursos"]:
            item = dict(
                cotacao_id="HTTP-" + recurso["maquina_id"],
                cliente_id="CLI-00000",
                sku=recurso["sku"],
                unidade_fabril_id=recurso["unidade_fabril_id"],
                maquina_id=recurso["maquina_id"],
                quantidade=100,
                preco_proposto=catalogo["referencias"][recurso["sku"]],
            )
            resposta = cliente.post("/api/os/comercial/simular", json={"itens": [item]})
            resposta.raise_for_status()
            d = resposta.json()
            r = d["itens"][0]
            assert r["composicao"]["maquina_id"] == recurso["maquina_id"]
            assert d["verificacao_inferencia"]["erro_maximo_probabilidade"] < 1e-12
            evidencias["recursos"].append(
                {
                    "maquina_id": recurso["maquina_id"],
                    "http": resposta.status_code,
                    "latencia_s": resposta.elapsed.total_seconds(),
                    "contribuicao": r["contribuicao_esperada"],
                }
            )
        invalido = {**item, "unidade_fabril_id": "INVALIDA"}
        assert (
            cliente.post(
                "/api/os/comercial/simular", json={"itens": [invalido]}
            ).status_code
            == 422
        )
        assert (
            cliente.get("/api/os/comercial/catalogo?q=CLI-04725").json()["clientes"][0][
                "cliente_id"
            ]
            == "CLI-04725"
        )
        itens = [
            {**item, "cotacao_id": "CARTEIRA-1"},
            {**item, "cotacao_id": "CARTEIRA-2", "quantidade": 150},
        ]
        d = cliente.post("/api/os/comercial/recomendar", json={"itens": itens}).json()
        assert d["status"] == "recomendacao_viavel" and len(d["cotacoes"]) == 2
        evidencias["carteira"] = {
            "cotacoes": 2,
            "viavel": True,
            "inferencia": d["verificacao_inferencia"],
        }
        assert (
            cliente.get("/api/os/laboratorio").json()["protocolo"]["comparacoes"] == 540
        )
        for metodo in ["gradiente", "annealing"]:
            inicio = cliente.post(
                "/api/os/auditorias",
                json={"instancia": "ativa", "metodo": metodo, "semente": 20261206},
            )
            assert inicio.status_code == 202, inicio.text
            identificacao = inicio.json()["execucao_id"]
            base = "/api/os/auditorias/" + identificacao
            for _ in range(600):
                d = cliente.get(base).json()
                if d["status"] != "executando":
                    break
                time.sleep(0.1)
            assert d["status"] == "concluida", d
            assert d["restricoes_ativas"] == ["M-01"]
            exportacao = cliente.get(base + "/exportar")
            exportacao.raise_for_status()
            completo = exportacao.json()
            eventos = completo["historico_matematico"]
            assert len(eventos) == d["eventos"]
            p = Problema(d["carteira"], s, preditor, s["configuracao"])
            erros = []
            for evento in eventos:
                if evento["tipo"] not in {"gradiente", "vizinho"}:
                    continue
                estado = evento["dados"]["estado"]
                m = p.avaliar(estado["precos"])
                erros.append(
                    abs(
                        m["contribuicao_esperada_brl"]
                        - estado["contribuicao_esperada_brl"]
                    )
                )
                np.testing.assert_array_equal(
                    m["probabilidades"], estado["probabilidades"]
                )
            assert max(erros) == 0
            amostra = next(e for e in eventos if e["tipo"] in {"gradiente", "vizinho"})
            assert cliente.get(base + "/etapas/" + str(amostra["sequencia"])).json()[
                "quadros"
            ]
            assert cliente.get(base + "/exportar?formato=csv").status_code == 200
            evidencias["auditorias"][metodo] = {
                "execucao_id": identificacao,
                "eventos": len(eventos),
                "erro_maximo_exibicao_brl": max(erros),
                "resultado": d["resultado"],
                "restricoes_ativas": d["restricoes_ativas"],
                "referencias": d["referencias"],
                "eventos_sha256": d["eventos_sha256"],
            }
        manifesto = cliente.get("/static/vendor/manifesto.json").json()
        for dep in manifesto["dependencias"]:
            conteudo = cliente.get("/static/vendor/" + dep["arquivo"]).content
            assert hashlib.sha256(conteudo).hexdigest() == dep["sha256"]
        evidencias["dependencias_locais"] = manifesto
    caminho = Path(args.saida)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_bytes(serializar(evidencias))
    print(
        json.dumps(
            {
                "recursos": len(evidencias["recursos"]),
                "carteira": evidencias["carteira"],
                "auditorias": {
                    k: {
                        "eventos": v["eventos"],
                        "erro_maximo_exibicao_brl": v["erro_maximo_exibicao_brl"],
                    }
                    for k, v in evidencias["auditorias"].items()
                },
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
