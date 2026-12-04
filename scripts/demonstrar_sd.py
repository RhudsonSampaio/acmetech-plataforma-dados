import json
import os
import time
from pathlib import Path
from uuid import uuid4

import httpx
import numpy as np

COTACAO = {
    "cotacao_id": "DEMO-001",
    "cliente_id": "CLI-00000",
    "instancia_id": 0,
    "sku": "SKU-100",
    "unidade_fabril_id": "MATRIZ",
    "quantidade": 80,
    "preco_candidato": 22.0,
    "preco_referencia": 22.0,
    "segmento": "Fabricantes de engenhocas",
    "historico_aceite": 0.5,
    "key_account": True,
}


def esperar_lote(client, lote_id, limite=90):
    inicio = time.monotonic()
    while time.monotonic() - inicio < limite:
        r = client.get("/v1/lotes/" + lote_id)
        r.raise_for_status()
        lote = r.json()
        if lote["status"] == "falhou":
            raise RuntimeError(f"Lote falhou: {lote['erro']}")
        if lote["status"] == "concluido":
            return lote
        time.sleep(0.2)
    raise TimeoutError("Lote não concluiu no prazo do roteiro.")


def demonstrar(client, n=20):
    tempos = []
    resposta = None
    for _ in range(n):
        inicio = time.perf_counter()
        r = client.post("/v1/inferencias", json=COTACAO)
        r.raise_for_status()
        tempos.append((time.perf_counter() - inicio) * 1000)
        resposta = r.json()
    invalida = client.post(
        "/v1/inferencias", json={**COTACAO, "unidade_fabril_id": "FILIAL-02"}
    )
    assert invalida.status_code == 422
    lote_id = str(uuid4())
    from sd.contratos import ELEGIBILIDADE

    cotacoes = []
    esperadas = []
    for i in range(20):
        sku = ["SKU-100", "SKU-200", "SKU-300"][i % 3]
        unidades = [f for f, skus in ELEGIBILIDADE.items() if sku in skus]
        cotacao = {
            **COTACAO,
            "cotacao_id": f"DEMO-{i:03d}",
            "cliente_id": f"CLI-{i:05d}",
            "instancia_id": i % 2,
            "sku": sku,
            "unidade_fabril_id": unidades[i % len(unidades)],
            "quantidade": 80 + i * 5,
            "preco_candidato": 20 + i * 0.4,
            "historico_aceite": None if i % 4 == 0 else (i % 10) / 10,
        }
        r = client.post("/v1/inferencias", json=cotacao)
        r.raise_for_status()
        cotacoes.append(cotacao)
        esperadas.append(r.json()["probabilidade_aceite"])
    inicio = time.perf_counter()
    r = client.post("/v1/lotes", json={"lote_id": lote_id, "cotacoes": cotacoes})
    assert r.status_code == 202, r.text
    lote = esperar_lote(client, lote_id)
    duracao = (time.perf_counter() - inicio) * 1000
    assert len(lote["resultados"]) == 20
    erro = max(
        abs(p["probabilidade_aceite"] - esperada)
        for p, esperada in zip(lote["resultados"], esperadas, strict=True)
    )
    assert erro < 1e-12
    assert lote["processamentos_concluidos"] == 1
    return {
        "modelo_id": resposta["modelo_id"],
        "modelo_sha256": resposta["modelo_sha256"],
        "lote_id": lote_id,
        "cotacoes_lote": 20,
        "requisicoes_sincronas": n,
        "latencia_sincrona_ms": {
            "mediana": float(np.median(tempos)),
            "p95": float(np.percentile(tempos, 95)),
            "p99": float(np.percentile(tempos, 99)),
        },
        "lote_ponta_a_ponta_ms": duracao,
        "tempo_trabalhador_antes_persistencia_ms": lote["processamento_ms"],
        "comparacoes_consistencia": 20,
        "diferenca_maxima_probabilidades": erro,
        "entrada_invalida_http": invalida.status_code,
    }


def main():
    with httpx.Client(
        base_url=os.getenv("URL_GATEWAY", "http://localhost:8080"), timeout=15
    ) as client:
        relatorio = demonstrar(client)
    destino = (
        Path("/evidencias/demo-sd.json")
        if Path("/evidencias").is_dir()
        else Path("artefatos/demo-sd.json")
    )
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(relatorio, indent=2) + "\n")
    print(json.dumps(relatorio, indent=2))


if __name__ == "__main__":
    main()
