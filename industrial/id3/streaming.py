import json
import threading
import time
from pathlib import Path

from pyspark.sql import SparkSession, functions as F, types as T

from industrial.id3.processamento import Processador
from industrial.id3.repositorio import agora


class Streaming:
    def __init__(self, config):
        self.config = config
        self.processador = Processador(config)
        self.parar = threading.Event()
        self.consultas = []

    def iniciar(self):
        config = self.config
        self.spark = (
            SparkSession.builder.appName("AcmeTech-ID3")
            .master("local[2]")
            .config(
                "spark.jars",
                ",".join(str(p) for p in Path("/opt/spark-jars").glob("*.jar")),
            )
            .config("spark.sql.session.timeZone", "UTC")
            .config("spark.sql.shuffle.partitions", "2")
            .config("spark.driver.memory", "768m")
            .config("spark.ui.enabled", "false")
            .getOrCreate()
        )
        self.spark.sparkContext.setLogLevel("WARN")
        checkpoints = config["estado"] / "checkpoints" / config["consulta_id"]
        self.consultas.append(
            (
                self.spark.readStream.format("kafka")
                .option("kafka.bootstrap.servers", config["kafka"])
                .option("subscribe", config["topico_telemetria"])
                .option("startingOffsets", "earliest")
                .option("maxOffsetsPerTrigger", config["maximo_eventos_microlote"])
                .load()
                .writeStream.queryName("bronze_silver_alertas")
                .option("checkpointLocation", str(checkpoints / "eventos"))
                .trigger(
                    processingTime=f"{config['intervalo_microlote_segundos']} seconds"
                )
                .foreachBatch(self.processador.processar)
                .start()
            )
        )
        campos = [
            ("maquina_id", T.StringType()),
            ("unidade_fabril_id", T.StringType()),
            ("sensor_id", T.StringType()),
            ("valor", T.DoubleType()),
            ("fora_faixa", T.BooleanType()),
            ("timestamp_evento", T.StringType()),
        ]
        esquema = T.StructType([T.StructField(k, t) for k, t in campos])
        leituras = (
            self.spark.readStream.schema(esquema)
            .option("pathGlobFilter", "*.json")
            .json(str(self.processador.silver))
        )
        agregacao = (
            leituras.filter(~F.col("fora_faixa"))
            .withColumn("instante", F.to_timestamp("timestamp_evento"))
            .withWatermark("instante", f"{config['watermark_segundos']} seconds")
            .groupBy(
                F.window("instante", f"{config['janela_segundos']} seconds"),
                "unidade_fabril_id",
                "maquina_id",
                "sensor_id",
            )
            .agg(
                F.count("*").alias("quantidade"),
                F.avg("valor").alias("media"),
                F.max("valor").alias("maximo"),
            )
        )
        self.consultas.append(
            agregacao.writeStream.queryName("janelas_industriais")
            .outputMode("update")
            .option("checkpointLocation", str(checkpoints / "janelas"))
            .trigger(processingTime=f"{config['intervalo_microlote_segundos']} seconds")
            .foreachBatch(self.processador.janelas)
            .start()
        )
        self.thread = threading.Thread(target=self.monitorar, daemon=True)
        self.thread.start()

    def monitorar(self):
        while not self.parar.wait(2):
            consultas = [
                {
                    "nome": q.name,
                    "id": str(q.id),
                    "ativa": q.isActive,
                    "status": q.status,
                    "progresso": q.lastProgress,
                    "erro": str(q.exception()) if q.exception() else None,
                }
                for q in self.consultas
            ]
            self.processador.repo.estado.replace_one(
                {"_id": "streaming"},
                {
                    "situacao": (
                        "ativo" if all(q.isActive for q in self.consultas) else "falha"
                    ),
                    "atualizado_em": agora().isoformat(),
                    "consultas": consultas,
                },
                upsert=True,
            )

    def encerrar(self):
        self.parar.set()
        for q in self.consultas:
            q.stop()
        self.spark.stop()
