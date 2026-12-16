import argparse
import json
import time
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import httpx

from industrial.configuracao import carregar as industrial, instante
from industrial.id3.cambio import ClientePTAX
from industrial.id3.produtor import Produtor, cadastro, gerar
from industrial.id3.repositorio import Repositorio, agora


def aguardar(teste, descricao, segundos=120):
    fim = time.monotonic() + segundos
    while time.monotonic() < fim:
        valor = teste()
        if valor:
            return valor
        time.sleep(1)
    raise AssertionError("Tempo esgotado: " + descricao)


def salvar(nome, dados, pasta=Path("/evidencias")):
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / nome).write_text(
        json.dumps(dados, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apenas-invalido", action="store_true")
    args = parser.parse_args()
    repo, produtor = Repositorio(), Produtor()
    execucao = "ensaio-" + uuid4().hex[:12]
    inicio = time.monotonic()
    maquinas = cadastro()
    eventos = []
    if args.apenas_invalido:
        d, _ = gerar(maquinas["M-01"], execucao, 0, 7, 0)
        d["temp_c"] = "invalido"
        produtor.enviar(d)
        produtor.confirmar()
        rejeitado = aguardar(
            lambda: repo.entregas.find_one(
                {
                    "evento_id": None,
                    "situacao": "rejeitado",
                    "conteudo_base64": __import__("base64")
                    .b64encode(json.dumps(d).encode())
                    .decode(),
                }
            ),
            "quarentena",
        )
        print(json.dumps(rejeitado, default=str, ensure_ascii=False))
        return
    # Ensaio finito com horário atual; a janela update aparece antes do fechamento.
    antigo = agora()
    for i in range(12):
        for m in maquinas.values():
            d, g = gerar(m, execucao, i, 20261217, 0.25, antigo)
            eventos.append(d)
            produtor.enviar(d, g)
    produtor.confirmar()
    ids = [d["evento_id"] for d in eventos]
    aguardar(
        lambda: repo.eventos.count_documents({"execucao_id": execucao}) == 84,
        "84 eventos finitos",
    )
    esperado_janela = antigo.replace(second=0, microsecond=0).isoformat()
    aguardar(
        lambda: repo.janelas.find_one(
            {"maquina_id": "M-01", "janela_inicio": esperado_janela}
        ),
        "janela antiga visível",
    )
    avaliacao = repo.avaliar(execucao)
    assert (
        avaliacao["sensores_avaliados"] == 336
        and avaliacao["falsos_positivos"] == 0
        and avaliacao["falsos_negativos"] == 0
    )
    salvar("avaliacao-alertas.json", avaliacao)
    # Avanço real do watermark; grupo atual abre janela provisória sem esperar fechamento.
    controle = "controle-" + uuid4().hex[:12]
    for i in range(2):
        d, g = gerar(maquinas["M-01"], controle, i, 7, 0)
        produtor.enviar(d, g)
    produtor.confirmar()
    aguardar(
        lambda: repo.eventos.count_documents({"execucao_id": controle}) == 2,
        "eventos atuais",
    )

    def watermark_avancou():
        estado = repo.estado.find_one({"_id": "streaming"}) or {}
        for q in estado.get("consultas", []):
            marca = (q.get("progresso") or {}).get("eventTime", {}).get("watermark")
            if (
                q["nome"] == "janelas_industriais"
                and marca
                and instante(marca) > atraso + timedelta(minutes=1)
            ):
                return marca
        return None

    atraso = agora() - timedelta(minutes=5)
    marca = aguardar(watermark_avancou, "watermark avançado", 120)
    janela_atrasada = atraso.replace(second=0, microsecond=0).isoformat()
    janela_antes = list(
        repo.janelas.find(
            {"maquina_id": "M-01", "janela_inicio": janela_atrasada},
            {"_id": 0, "atualizado_em": 0},
        )
    )
    # Novo ID atrasado é preservado na Bronze/Silver, mas não altera janela fechada.
    tardio, g = gerar(maquinas["M-01"], controle, 2, 7, 0, atraso)
    produtor.enviar(tardio, g)
    produtor.enviar(eventos[0])
    invalido, _ = gerar(maquinas["M-01"], controle, 3, 7, 0)
    invalido["temp_c"] = "nao_numerico"
    produtor.enviar(invalido)
    referencia, _ = gerar(maquinas["M-01"], controle, 4, 7, 0)
    referencia["sku"] = "SKU-300"
    produtor.enviar(referencia)
    produtor.confirmar()
    aguardar(
        lambda: repo.entregas.find_one(
            {"evento_id": eventos[0]["evento_id"], "situacao": "duplicado"}
        ),
        "duplicata lógica",
    )
    aguardar(
        lambda: repo.eventos.find_one({"_id": tardio["evento_id"], "atrasado": True}),
        "evento atrasado",
    )

    def descartes():
        estado = repo.estado.find_one({"_id": "streaming"}) or {}
        for q in estado.get("consultas", []):
            for operador in (q.get("progresso") or {}).get("stateOperators", []):
                if operador.get("numRowsDroppedByWatermark", 0) > 0:
                    return {"consulta": q["nome"], "progresso": q["progresso"]}
        return None

    descarte = aguardar(descartes, "descarte nativo por watermark", 120)
    assert (
        list(
            repo.janelas.find(
                {"maquina_id": "M-01", "janela_inicio": janela_atrasada},
                {"_id": 0, "atualizado_em": 0},
            )
        )
        == janela_antes
    )
    salvar(
        "watermark.json",
        {
            "marca_antes_do_atraso": marca,
            "janela_preservada": janela_antes,
            "descarte_nativo": descarte,
            "evento_atrasado": tardio,
            "unidade_descarte": "leituras por sensor, não eventos Kafka",
        },
    )
    http = httpx.Client(timeout=60)
    injecao = http.post("http://localhost:8000/anomalia").raise_for_status().json()
    alerta = aguardar(
        lambda: repo.alertas.find_one({"evento_id": injecao["evento_id"]}, {"_id": 0}),
        "alerta injetado",
    )
    salvar(
        "evento-alerta.json",
        {
            "injecao": injecao,
            "alerta": alerta,
            "evento": repo.eventos.find_one({"_id": injecao["evento_id"]}, {"_id": 0}),
            "evento_ensaio": eventos[0],
        },
    )
    fx = http.post("http://localhost:8000/cambio").raise_for_status().json()
    assert fx["situacao"] == "atualizado_api", fx
    assert fx["enriquecimento"].get("arquivo", {}).get("linhas") == 7, fx
    salvar("ptax-real.json", fx)
    antes = repo.eventos.count_documents({})
    falha = (
        http.post("http://localhost:8000/cambio?falha=true").raise_for_status().json()
    )
    assert falha["situacao"] == "cache_fallback" and falha["brl_usd"] == fx["brl_usd"]
    # Uma leitura válida demonstra continuidade mesmo durante a indisponibilidade controlada.
    continua, g = gerar(maquinas["M-02"], controle, 5, 7, 0)
    produtor.enviar(continua, g)
    produtor.confirmar()
    aguardar(
        lambda: repo.eventos.find_one({"_id": continua["evento_id"]}),
        "continuidade após falha da API",
    )
    salvar(
        "ptax-falha.json",
        {
            "resposta": falha,
            "eventos_antes": antes,
            "eventos_depois": repo.eventos.count_documents({}),
            "evento_continuidade": continua["evento_id"],
        },
    )
    with TemporaryDirectory() as pasta:
        vazio = ClientePTAX(pasta).consultar(
            instante(industrial()["instante_decisao"]), falha=True
        )
        assert vazio["situacao"] == "indisponivel" and "brl_usd" not in vazio
        salvar("ptax-sem-cache.json", vazio)
    qualidade = repo.qualidade()
    assert (
        qualidade["reconciliado"]
        and qualidade["duplicados"] > 0
        and qualidade["rejeitados"] >= 2
    )
    salvar("qualidade.json", qualidade)
    salvar(
        "quarentena.json",
        list(repo.entregas.find({"situacao": "rejeitado"}, {"_id": 0}).limit(6)),
    )
    salvar(
        "janela.json",
        list(repo.janelas.find({}, {"_id": 0}).sort("janela_inicio", -1).limit(28)),
    )
    salvar("streaming.json", repo.estado.find_one({"_id": "streaming"}, {"_id": 0}))
    resposta = http.get("http://portal:8000/api/monitoramento")
    resposta.raise_for_status()
    assert resposta.json()["qualidade"]["reconciliado"]
    salvar(
        "integracao-id3.json",
        {
            "executado_em": agora().isoformat(),
            "execucao_id": execucao,
            "aprovado": True,
            "eventos_ensaio": 84,
            "sensores_ensaio": 336,
            "tempo_total_s": time.monotonic() - inicio,
            "avaliacao": avaliacao,
            "qualidade": qualidade,
            "portal_http": 200,
            "casos": [
                "streaming",
                "janela update",
                "watermark nativo",
                "duplicata",
                "schema",
                "referencia cadastral",
                "anomalia controlada",
                "PTAX real",
                "fallback",
                "sem cache",
                "continuidade",
                "portal",
            ],
            "reentrega_apos_reinicio": "executar scripts/retomar_id3.py separadamente",
        },
    )
    print(
        json.dumps(
            {"aprovado": True, "avaliacao": avaliacao, "qualidade": qualidade},
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
