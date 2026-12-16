import argparse
import json
import random
import time
from uuid import uuid4

from confluent_kafka import Producer
from pymongo import ReturnDocument

from industrial.configuracao import carregar as industrial, catalogo, identificador
from industrial.gerar import CAMPOS
from industrial.id3.configuracao import carregar
from industrial.id3.repositorio import Repositorio, agora


def cadastro():
    config = industrial()
    skus = {r["maquina_id"]: r["sku"] for r in config["recursos"]}
    return {
        m["maquina_id"]: {**m, "sku": skus[m["maquina_id"]]}
        for m in catalogo(config)["maquinas"]
    }


def gerar(maquina, execucao_id, indice, semente, taxa, instante=None, forcar=False):
    rng = random.Random(f'{semente}:{execucao_id}:{maquina["maquina_id"]}:{indice}')
    evento = {
        k: maquina[k] for k in ("maquina_id", "unidade_fabril_id", "sku", "dataset_id")
    }
    evento.update(
        evento_id=identificador([execucao_id, maquina["maquina_id"], indice, semente]),
        execucao_id=execucao_id,
        origem="simulador-streaming:" + maquina["unidade_fabril_id"],
        versao_esquema="industrial-1.0.0",
        timestamp_evento=(instante or agora()).isoformat(),
    )
    anomalo = (
        maquina["sensores"][0]
        if forcar
        else rng.choice(maquina["sensores"]) if rng.random() < taxa else None
    )
    gabarito = []
    for s in maquina["sensores"]:
        desvio = s == anomalo
        evento[CAMPOS[s["tipo"]]] = round(
            (
                s["max_valido"] * 1.5 + 1
                if desvio
                else s["min_valido"]
                + (s["max_valido"] - s["min_valido"]) * rng.uniform(0.45, 0.65)
            ),
            4,
        )
        gabarito.append(
            {
                "evento_id": evento["evento_id"],
                "sensor_id": s["sensor_id"],
                "execucao_id": execucao_id,
                "injected_anomaly": desvio,
            }
        )
    return evento, gabarito


class Produtor:
    def __init__(self):
        self.config = carregar()
        self.kafka = Producer(
            {
                "bootstrap.servers": self.config["kafka"],
                "enable.idempotence": True,
                "delivery.timeout.ms": 30000,
                "client.id": "simulador-industrial-id3",
            }
        )
        self.repo = Repositorio()
        self.erros = []

    def enviar(self, evento, gabarito=(), chave=None):
        for linha in gabarito:
            self.repo.inserir(
                self.repo.gabarito, linha["evento_id"] + ":" + linha["sensor_id"], linha
            )

        def entregue(erro, mensagem):
            if erro:
                self.erros.append(str(erro))

        self.kafka.produce(
            self.config["topico_telemetria"],
            key=chave or evento.get("maquina_id", "?"),
            value=json.dumps(evento, allow_nan=False).encode(),
            on_delivery=entregue,
        )
        self.kafka.poll(0)

    def confirmar(self):
        pendentes = self.kafka.flush(30)
        if pendentes or self.erros:
            raise RuntimeError(f"Falha Kafka: {pendentes} pendentes; {self.erros}")


def injetar():
    produtor = Produtor()
    evento, verdade = gerar(
        cadastro()["M-01"], "injecao-" + uuid4().hex[:12], 0, 20261217, 0, forcar=True
    )
    produtor.enviar(evento, verdade)
    produtor.confirmar()
    return {
        "evento_id": evento["evento_id"],
        "execucao_id": evento["execucao_id"],
        "sensor_id": "S-01-TEMP",
        "valor": evento["temp_c"],
        "limite_maximo": 140,
    }


def main():
    config = carregar()
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--rodadas", type=int, default=0, help="Zero mantém geração contínua."
    )
    parser.add_argument(
        "--intervalo", type=float, default=config["intervalo_leituras_segundos"]
    )
    parser.add_argument("--semente", type=int, default=config["semente"])
    parser.add_argument(
        "--taxa-anomalias", type=float, default=config["taxa_anomalias"]
    )
    parser.add_argument("--execucao", default="continuo-v1")
    args = parser.parse_args()
    if args.rodadas < 0 or args.intervalo < 0 or not 0 <= args.taxa_anomalias <= 1:
        parser.error("Volume/intervalo não negativos; taxa entre zero e um.")
    produtor = Produtor()
    maquinas = cadastro()
    rodada = 0
    while args.rodadas == 0 or rodada < args.rodadas:
        seq = produtor.repo.estado.find_one_and_update(
            {"_id": "sequencia:" + args.execucao},
            {"$inc": {"valor": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )["valor"]
        for maquina in maquinas.values():
            evento, verdade = gerar(
                maquina, args.execucao, seq, args.semente, args.taxa_anomalias
            )
            produtor.enviar(evento, verdade)
        produtor.confirmar()
        print(
            json.dumps({"execucao_id": args.execucao, "rodada": seq, "eventos": 7}),
            flush=True,
        )
        rodada += 1
        if args.rodadas == 0 or rodada < args.rodadas:
            time.sleep(args.intervalo)


if __name__ == "__main__":
    main()
