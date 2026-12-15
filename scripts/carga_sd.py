"""Carga HTTP real de inferência, executada dentro do kind."""

import asyncio
import json
import os
import statistics
import time
from collections import Counter
from pathlib import Path
from uuid import uuid4

import httpx


async def main():
    duracao = int(os.getenv("DURACAO_CARGA", "150"))
    concorrencia = int(os.getenv("CONCORRENCIA_CARGA", "12"))
    token = Path(os.getenv("ARQUIVO_TOKEN_CARGA", "/segredos/token-demo")).read_text().strip()
    inicio = time.monotonic()
    limite = inicio + duracao
    latencias = []
    codigos = Counter()
    entrada = dict(
        cotacao_id="CARGA-SD",
        cliente_id="CLI-00000",
        sku="SKU-100",
        unidade_fabril_id="MATRIZ",
        quantidade=80,
        preco_candidato=22,
        preco_referencia=22,
        segmento="Fabricantes de engenhocas",
        historico_aceite=0.5,
        key_account=True,
    )
    async with httpx.AsyncClient(
        base_url=os.getenv("URL_CARGA", "http://gateway:8000"),
        timeout=20,
        headers={"Authorization": "Bearer " + token},
    ) as cliente:

        async def trabalhador():
            while time.monotonic() < limite:
                comeco = time.perf_counter()
                try:
                    r = await cliente.post(
                        "/v1/inferencias",
                        json={**entrada, "requisicao_id": str(uuid4()),
                              "quantidade": 80 + len(latencias),
                              "preco_candidato": 22 + (time.perf_counter_ns() % 1000000) / 1000000},
                    )
                    codigos[str(r.status_code)] += 1
                    if r.status_code == 200:
                        assert (
                            r.json()["modelo_sha256"]
                            == "3e833113215405c50cdf7aa19e8b3f3e4115f0b9ca80d953253d7d47cb0240ec"
                        )
                except httpx.HTTPError as erro:
                    codigos[type(erro).__name__] += 1
                latencias.append((time.perf_counter() - comeco) * 1000)

        await asyncio.gather(*(trabalhador() for _ in range(concorrencia)))
    tempo = time.monotonic() - inicio
    print(
        json.dumps(
            {
                "duracao_s": tempo,
                "concorrencia": concorrencia,
                "requisicoes": len(latencias),
                "codigos": dict(codigos),
                "requisicoes_s": len(latencias) / tempo,
                "latencia_ms": {
                    "mediana": statistics.median(latencias),
                    "p95": sorted(latencias)[int(len(latencias) * 0.95) - 1],
                    "maximo": max(latencias),
                },
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    asyncio.run(main())
