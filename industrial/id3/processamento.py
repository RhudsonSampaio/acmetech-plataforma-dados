import base64
import json
from datetime import datetime, timedelta, timezone

from confluent_kafka import Producer
from botocore.exceptions import ClientError

from industrial.armazenamento import Lakehouse, publicar_catalogo, ler_catalogo
from industrial.configuracao import identificador, carregar as industrial, catalogo
from industrial.id3.produtor import cadastro
from industrial.id3.qualidade import validar, avaliar_sensores
from industrial.id3.repositorio import Repositorio, agora


def serializar(dados):
    return json.dumps(dados, sort_keys=True, ensure_ascii=False, allow_nan=False)


class Processador:
    def __init__(self, config):
        self.config, self.repo, self.lake = config, Repositorio(), Lakehouse()
        try:
            self.lake.s3.head_bucket(Bucket=self.lake.bucket)
        except ClientError as erro:
            if erro.response["Error"]["Code"] not in {
                "404",
                "NoSuchBucket",
                "NotFound",
            }:
                raise
            self.lake.s3.create_bucket(Bucket=self.lake.bucket)
        config_industrial = industrial()
        publicar_catalogo(catalogo(config_industrial))
        snapshot = ler_catalogo(identificador(config_industrial))
        skus = {r["maquina_id"]: r["sku"] for r in snapshot["roteiros"]}
        self.cadastro = {
            m["maquina_id"]: {**m, "sku": skus[m["maquina_id"]]}
            for m in snapshot["maquinas"]
        }
        self.silver = config["estado"] / "silver"
        self.silver.mkdir(parents=True, exist_ok=True)
        self.produtor = Producer(
            {
                "bootstrap.servers": config["kafka"],
                "enable.idempotence": True,
                "delivery.timeout.ms": 30000,
                "client.id": "alertas-industriais-id3",
            }
        )

    def processar(self, df, lote):
        registros = [
            r.asDict() for r in df.orderBy("topic", "partition", "offset").collect()
        ]
        if not registros:
            return
        lote_id = identificador(
            [[r["topic"], r["partition"], r["offset"]] for r in registros]
        )
        brutos = []
        for r in registros:
            recebido = r["timestamp"].replace(tzinfo=timezone.utc)
            brutos.append(
                {
                    "topico": r["topic"],
                    "particao": r["partition"],
                    "offset": r["offset"],
                    "tipo_timestamp_kafka": r["timestampType"],
                    "chave_base64": base64.b64encode(bytes(r["key"] or b"")).decode(),
                    "conteudo_base64": base64.b64encode(
                        bytes(r["value"] or b"")
                    ).decode(),
                    "recebido_em": recebido.isoformat(),
                }
            )
        dia = datetime.fromisoformat(brutos[0]["recebido_em"])
        prefixo = (
            f"bronze/industrial/streaming/v1/ano={dia:%Y}/mes={dia:%m}/dia={dia:%d}/"
        )
        dias = {}
        for bruto in brutos:
            dias.setdefault(bruto["recebido_em"][:10], []).append(bruto)
        for data, linhas_brutas in dias.items():
            ano, mes, dia = data.split("-")
            self.lake.parquet(
                f"bronze/industrial/streaming/v1/ano={ano}/mes={mes}/dia={dia}/{lote_id}.parquet",
                linhas_brutas,
            )
        estado = self.repo.estado.find_one({"_id": "maximo_evento"}) or {}
        maximo = (
            datetime.fromisoformat(estado["valor"]) if estado.get("valor") else None
        )
        anterior = maximo
        for r, bruto in zip(registros, brutos):
            chave_entrega = f"{r['topic']}:{r['partition']}:{r['offset']}"
            if self.repo.entregas.find_one({"_id": chave_entrega}):
                continue
            recebido = datetime.fromisoformat(bruto["recebido_em"])
            chave = bytes(r["key"] or b"").decode(errors="replace")
            conteudo = bytes(r["value"] or b"")
            evento, motivos = validar(conteudo, chave, self.cadastro, recebido)
            entrega = {
                **bruto,
                "lote_id": lote_id,
                "evento_id": evento.evento_id if evento else None,
            }
            if motivos:
                entrega.update(situacao="rejeitado", motivos=motivos)
                self.repo.inserir(self.repo.entregas, chave_entrega, entrega)
                self.lake.json(
                    f'quarentena/industrial/streaming/v1/{lote_id}/{r["partition"]}-{r["offset"]}.json',
                    entrega,
                )
                continue
            dados = evento.model_dump(mode="json")
            hash_evento = identificador(dados)
            existente = self.repo.eventos.find_one({"_id": evento.evento_id})
            if existente and existente["lote_id"] != lote_id:
                situacao = (
                    "duplicado" if existente["sha256"] == hash_evento else "rejeitado"
                )
                entrega.update(
                    situacao=situacao,
                    motivos=[
                        (
                            "evento_repetido"
                            if situacao == "duplicado"
                            else "evento_id_conflitante"
                        )
                    ],
                )
                self.repo.inserir(self.repo.entregas, chave_entrega, entrega)
                continue
            if existente and existente["entrega_id"] != chave_entrega:
                entrega.update(situacao="duplicado", motivos=["evento_repetido"])
                self.repo.inserir(self.repo.entregas, chave_entrega, entrega)
                continue
            atrasado = (
                anterior is not None
                and evento.timestamp_evento
                < anterior - timedelta(seconds=self.config["watermark_segundos"])
            )
            self.repo.inserir(
                self.repo.eventos,
                evento.evento_id,
                {
                    **dados,
                    "lote_id": lote_id,
                    "entrega_id": chave_entrega,
                    "sha256": hash_evento,
                    "atrasado": atrasado,
                },
            )
            for linha in avaliar_sensores(
                evento, self.cadastro[evento.maquina_id], recebido
            ):
                chave_sensor = evento.evento_id + ":" + linha["sensor_id"]
                self.repo.inserir(
                    self.repo.leituras, chave_sensor, {**linha, "lote_id": lote_id}
                )
                if linha["fora_faixa"]:
                    emitido = agora()
                    alerta = {
                        **linha,
                        "alerta_id": chave_sensor,
                        "emitido_em": emitido.isoformat(),
                        "latencia_ms": (emitido - recebido).total_seconds() * 1000,
                        "publicado": False,
                    }
                    self.repo.inserir(self.repo.alertas, chave_sensor, alerta)
            maximo = (
                max(maximo, evento.timestamp_evento)
                if maximo
                else evento.timestamp_evento
            )
            entrega.update(situacao="aceito", motivos=[])
            self.repo.inserir(self.repo.entregas, chave_entrega, entrega)
        if maximo:
            self.repo.estado.update_one(
                {"_id": "maximo_evento"},
                {"$set": {"valor": maximo.isoformat()}},
                upsert=True,
            )
        linhas = list(
            self.repo.leituras.find({"lote_id": lote_id}, {"_id": 0, "lote_id": 0})
        )
        if linhas:
            self.lake.parquet(
                f"silver/industrial/streaming/v1/lote={lote_id}/leituras.parquet",
                linhas,
            )
            destino = self.silver / (lote_id + ".json")
            texto = "\n".join(serializar(l) for l in linhas) + "\n"
            if not destino.exists():
                temporario = destino.with_suffix(".tmp")
                temporario.write_text(texto)
                temporario.replace(destino)
            elif destino.read_text() != texto:
                raise ValueError("Lote Silver divergente na retomada.")
        for alerta in self.repo.alertas.find({"publicado": False}):
            chave_alerta = alerta.pop("_id")
            erros = []
            self.produtor.produce(
                self.config["topico_alertas"],
                key=alerta["maquina_id"],
                value=serializar(alerta).encode(),
                on_delivery=lambda erro, msg: erros.append(str(erro)) if erro else None,
            )
            if self.produtor.flush(30) or erros:
                raise RuntimeError(f"Publicação do alerta não confirmada: {erros}")
            self.repo.alertas.update_one(
                {"_id": chave_alerta}, {"$set": {"publicado": True}}
            )
        print(
            serializar(
                {
                    "consulta": "bronze-silver-alertas",
                    "lote": lote,
                    "eventos": len(brutos),
                    "lote_id": lote_id,
                }
            ),
            flush=True,
        )

    def janelas(self, df, lote):
        for r in df.collect():
            linha = r.asDict()
            janela = linha.pop("window")
            linha.update(
                janela_inicio=janela["start"].replace(tzinfo=timezone.utc).isoformat(),
                janela_fim=janela["end"].replace(tzinfo=timezone.utc).isoformat(),
                atualizado_em=agora().isoformat(),
                provisoria=True,
            )
            chave = identificador(
                [linha[k] for k in ["janela_inicio", "maquina_id", "sensor_id"]]
            )
            self.repo.janelas.replace_one({"_id": chave}, linha, upsert=True)
