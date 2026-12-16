import math
import os
from datetime import datetime, timezone

from industrial.armazenamento import mongo


def agora():
    return datetime.now(timezone.utc)


class Repositorio:
    def __init__(self):
        self.cliente = mongo()
        self.db = self.cliente[os.getenv("BANCO_ID3", "acmetech_id3")]
        self.entregas = self.db.entregas
        self.eventos = self.db.eventos
        self.leituras = self.db.leituras
        self.alertas = self.db.alertas
        self.janelas = self.db.janelas
        self.gabarito = self.db.gabarito
        self.estado = self.db.estado
        self.avaliacoes = self.db.avaliacoes
        for colecao in (self.eventos, self.leituras, self.alertas, self.gabarito):
            colecao.create_index("execucao_id")
        self.leituras.create_index([("maquina_id", 1), ("timestamp_evento", -1)])
        self.alertas.create_index([("maquina_id", 1), ("emitido_em", -1)])

    def inserir(self, colecao, chave, dados):
        return (
            colecao.update_one(
                {"_id": chave}, {"$setOnInsert": dados}, upsert=True
            ).upserted_id
            is not None
        )

    def qualidade(self):
        contagens = {
            d["_id"]: d["n"]
            for d in self.entregas.aggregate(
                [{"$group": {"_id": "$situacao", "n": {"$sum": 1}}}]
            )
        }
        recebido = sum(contagens.values())
        validos = contagens.get("aceito", 0)
        rejeitados = contagens.get("rejeitado", 0)
        duplicados = contagens.get("duplicado", 0)
        return {
            "escopo": "global, eventos Kafka",
            "recebidos": recebido,
            "aceitos": validos,
            "rejeitados": rejeitados,
            "duplicados": duplicados,
            "atrasados": self.eventos.count_documents({"atrasado": True}),
            "leituras_anomalas": self.leituras.count_documents({"fora_faixa": True}),
            "reconciliado": recebido == validos + rejeitados + duplicados,
            "motivos_rejeicao": list(
                self.entregas.aggregate(
                    [
                        {"$match": {"situacao": "rejeitado"}},
                        {"$unwind": "$motivos"},
                        {"$group": {"_id": "$motivos", "quantidade": {"$sum": 1}}},
                    ]
                )
            ),
        }

    def avaliar(self, execucao_id):
        import statistics

        verdade = {
            d["_id"]: d for d in self.gabarito.find({"execucao_id": execucao_id})
        }
        alertas = {d["_id"]: d for d in self.alertas.find({"execucao_id": execucao_id})}
        positivos = {k for k, v in verdade.items() if v["injected_anomaly"]}
        previstos = set(alertas)
        vp, fp, fn = (
            len(positivos & previstos),
            len(previstos - positivos),
            len(positivos - previstos),
        )
        tempos = sorted(v["latencia_ms"] for k, v in alertas.items() if k in verdade)
        resultado = {
            "execucao_id": execucao_id,
            "sensores_avaliados": len(verdade),
            "positivos_gabarito": len(positivos),
            "alertas_observados": len(alertas),
            "verdadeiros_positivos": vp,
            "falsos_positivos": fp,
            "falsos_negativos": fn,
            "verdadeiros_negativos": len(verdade) - vp - fp - fn,
            "precisao": vp / (vp + fp) if vp + fp else None,
            "recall": vp / (vp + fn) if vp + fn else None,
            "latencia_ms": {
                "denominador": len(tempos),
                "mediana": statistics.median(tempos) if tempos else None,
                "p95": (
                    tempos[max(0, math.ceil(0.95 * len(tempos)) - 1)]
                    if tempos
                    else None
                ),
            },
            "avaliado_em": agora().isoformat(),
        }
        self.avaliacoes.replace_one({"_id": execucao_id}, resultado, upsert=True)
        return resultado

    def painel(self, maquina="", fabrica="", sensor=""):
        filtro = {
            k: v
            for k, v in [
                ("maquina_id", maquina),
                ("unidade_fabril_id", fabrica),
                ("sensor_id", sensor),
            ]
            if v
        }

        def buscar(colecao, ordem, limite):
            return list(colecao.find(filtro, {"_id": 0}).sort(ordem, -1).limit(limite))

        estado = self.estado.find_one({"_id": "streaming"}, {"_id": 0}) or {
            "situacao": "nao_iniciado"
        }
        if (
            estado.get("atualizado_em")
            and (
                agora() - datetime.fromisoformat(estado["atualizado_em"])
            ).total_seconds()
            > 30
        ):
            estado["situacao"] = "sem_heartbeat"
        janelas = buscar(self.janelas, "janela_inicio", 56)
        marca = next(
            (
                (q.get("progresso") or {}).get("eventTime", {}).get("watermark")
                for q in estado.get("consultas", [])
                if q["nome"] == "janelas_industriais"
            ),
            None,
        )
        for janela in janelas:
            janela["provisoria"] = not marca or datetime.fromisoformat(
                janela["janela_fim"]
            ) > datetime.fromisoformat(marca.replace("Z", "+00:00"))
        return {
            "estado": estado,
            "qualidade": self.qualidade(),
            "leituras": buscar(self.leituras, "recebido_em", 56),
            "janelas": janelas,
            "alertas": buscar(self.alertas, "emitido_em", 30),
            "cambio": self.estado.find_one({"_id": "cambio"}, {"_id": 0})
            or {"situacao": "nao_consultado"},
        }
