from pyspark.sql import Window, functions as F


def integrar_energia(telemetria, producao, intervalo_minutos):
    periodos = producao.select(
        "maquina_id",
        F.col("registro_id").alias("producao_id"),
        "periodo_inicio",
        "periodo_fim",
    )
    tele = (
        telemetria.withColumn("tempo", F.to_timestamp("timestamp_evento"))
        .join(periodos, "maquina_id")
        .filter(
            (F.col("tempo") >= F.to_timestamp("periodo_inicio"))
            & (F.col("tempo") <= F.to_timestamp("periodo_fim"))
        )
    )
    janela = Window.partitionBy("maquina_id", "producao_id").orderBy("tempo")
    intervalos = (
        tele.withColumn("proximo", F.lead("tempo").over(janela))
        .withColumn(
            "dt_h", (F.col("proximo").cast("long") - F.col("tempo").cast("long")) / 3600
        )
        .filter((F.col("dt_h") > 0) & (F.col("dt_h") <= intervalo_minutos / 60 * 1.01))
    )
    return intervalos.groupBy("maquina_id").agg(
        F.sum("dt_h").alias("horas_cobertas"),
        F.sum(F.col("consumo_kw") * F.col("dt_h")).alias("energia_kwh_integrada"),
    )
