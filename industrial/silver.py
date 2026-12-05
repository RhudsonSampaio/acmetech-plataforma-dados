import hashlib
import json
from uuid import uuid4

from pyspark.sql import Window, functions as F

from industrial.armazenamento import Lakehouse, ler_catalogo, publicar_spark
from industrial.configuracao import identificador
from industrial.gerar import CAMPOS
from industrial.spark import sessao


def validar_tabela(df, nome, cadastro, config):
    janela = Window.partitionBy(
        "evento_id" if nome == "telemetria" else "registro_id"
    ).orderBy("registro_id")
    df = df.withColumn("ordem_duplicata", F.row_number().over(janela)).join(
        F.broadcast(cadastro), "maquina_id", "left"
    )
    erros = []

    def exigir(condicao, motivo):
        erros.append(F.when(~F.coalesce(condicao, F.lit(False)), F.lit(motivo)))

    def numero(campo, minimo=None, maximo=None):
        df_tipo = F.col(campo).cast("double")
        condicao = (
            df_tipo.isNotNull()
            & ~F.isnan(df_tipo)
            & (F.abs(df_tipo) < F.lit(float("inf")))
        )
        if minimo is not None:
            condicao = condicao & (df_tipo >= minimo)
        if maximo is not None:
            condicao = condicao & (df_tipo <= maximo)
        exigir(condicao, f"valor_invalido:{campo}")

    for campo in ["registro_id", "maquina_id", "sku", "unidade_fabril_id", "origem"]:
        exigir(F.length(F.trim(F.col(campo))) > 0, f"chave_ausente:{campo}")
    exigir(F.col("ordem_duplicata") == 1, "duplicata")
    exigir(F.col("catalogo_sku").isNotNull(), "maquina_desconhecida")
    exigir(
        (F.col("sku") == F.col("catalogo_sku"))
        & (F.col("unidade_fabril_id") == F.col("catalogo_fabrica")),
        "integridade_referencial",
    )
    exigir(F.col("dataset_id") == identificador(config), "dataset_incompativel")
    exigir(F.col("versao_esquema") == "industrial-1.0.0", "versao_incompativel")
    exigir(
        F.to_timestamp("disponivel_em")
        <= F.to_timestamp(F.lit(config["instante_decisao"])),
        "informacao_futura_ou_data_invalida",
    )
    exigir(
        F.to_timestamp("cadastro_disponivel_em")
        <= F.to_timestamp(F.lit(config["instante_decisao"])),
        "cadastro_futuro",
    )
    if nome == "telemetria":
        exigir(F.length(F.trim("evento_id")) > 0, "evento_ausente")
        exigir(
            (
                F.to_timestamp("timestamp_evento")
                >= F.to_timestamp(F.lit(config["inicio_observacao"]))
            )
            & (F.to_timestamp("timestamp_evento") <= F.to_timestamp("disponivel_em")),
            "tempo_evento_invalido",
        )
        for campo in CAMPOS.values():
            numero(campo, F.col(f"{campo}_min"), F.col(f"{campo}_max"))
    elif nome == "producao":
        numero("horas_operacao", 0.000001, F.col("horas_programadas"))
        numero(
            "quantidade_produzida",
            1,
            F.col("horas_operacao")
            * F.col("produtividade_unid_h")
            * F.col("eficiencia")
            + 1e-6,
        )
        numero("eficiencia_realizada", 0.000001, 1)
        exigir(
            F.col("quantidade_produzida") == F.floor(F.col("quantidade_produzida")),
            "producao_nao_inteira",
        )
        exigir(
            F.abs(
                F.col("quantidade_produzida")
                - F.col("horas_operacao")
                * F.col("produtividade_unid_h")
                * F.col("eficiencia_realizada")
            )
            < 1e-6,
            "producao_incoerente",
        )
        exigir(
            (
                F.to_timestamp("periodo_inicio")
                >= F.to_timestamp(F.lit(config["inicio_observacao"]))
            )
            & (F.to_timestamp("periodo_fim") <= F.to_timestamp("disponivel_em")),
            "periodo_producao_invalido",
        )
        exigir(
            F.abs(
                (
                    F.to_timestamp("periodo_fim").cast("long")
                    - F.to_timestamp("periodo_inicio").cast("long")
                )
                / 3600
                - F.col("horas_operacao")
            )
            < 1e-6,
            "duracao_producao_invalida",
        )
    else:
        for campo in [
            "demanda_regular_un",
            "compromisso_acme_un",
            "demanda_concorrencial_un",
        ]:
            numero(campo, 0)
            exigir(
                F.col(campo) == F.floor(F.col(campo)), f"quantidade_nao_inteira:{campo}"
            )
        exigir(
            F.col("demanda_regular_un")
            == F.col("compromisso_acme_un") + F.col("demanda_concorrencial_un"),
            "reconciliacao_demanda",
        )
        exigir(
            (F.col("carteira_excluida") == True)
            & (F.col("origem_demanda") == "regular-fora-carteira-v1")
            & (F.col("cliente_cativo_id") == "CLI-00000"),
            "demanda_sem_exclusao_da_carteira",
        )
        exigir(
            (
                F.to_timestamp("horizonte_inicio")
                == F.to_timestamp(F.lit(config["horizonte_inicio"]))
            )
            & (
                F.to_timestamp("horizonte_fim")
                == F.to_timestamp(F.lit(config["horizonte_fim"]))
            ),
            "horizonte_incompativel",
        )
    return df.withColumn(
        "motivos_rejeicao", F.filter(F.array(*erros), lambda x: x.isNotNull())
    )


def silver(config):
    lake = Lakehouse()
    dataset = identificador(config)
    prefixo = f"silver/industrial/v1/dataset={dataset}/"
    if lake.existe(prefixo + "manifesto.json"):
        return json.loads(lake.ler(prefixo + "manifesto.json"))
    bronze = json.loads(
        lake.ler(f"bronze/industrial/v1/dataset={dataset}/manifesto.json")
    )
    cadastro = ler_catalogo(dataset)
    if len(cadastro["maquinas"]) != len(config["recursos"]):
        raise ValueError("Catálogo incompleto.")
    recursos = []
    for custo in cadastro["custos"]:
        maquina = next(
            m for m in cadastro["maquinas"] if m["maquina_id"] == custo["maquina_id"]
        )
        linha = {
            "maquina_id": custo["maquina_id"],
            "catalogo_sku": custo["sku"],
            "catalogo_fabrica": custo["unidade_fabril_id"],
            "cadastro_disponivel_em": custo["disponivel_em"],
            "horas_programadas": float(custo["horas_programadas"]),
            "produtividade_unid_h": float(custo["produtividade_unid_h"]),
            "eficiencia": float(custo["eficiencia"]),
        }
        for sensor in maquina["sensores"]:
            campo = CAMPOS[sensor["tipo"]]
            linha[f"{campo}_min"] = float(sensor["min_valido"])
            linha[f"{campo}_max"] = float(sensor["max_valido"])
        recursos.append(linha)
    spark = sessao()
    spark.sparkContext.setLogLevel("WARN")
    manifesto = {
        "dataset_id": dataset,
        "catalogo_sha256": identificador(cadastro),
        "bronze": bronze,
        "tabelas": {},
    }
    try:
        df_cadastro = spark.createDataFrame(recursos)
        tentativa = uuid4().hex
        for arquivo in bronze["arquivos"]:
            if (
                hashlib.sha256(lake.ler(arquivo["chave"])).hexdigest()
                != arquivo["sha256"]
            ):
                raise ValueError("Hash Bronze divergente.")
            nome = arquivo["chave"].split("/")[-2]
            df = spark.read.parquet(f"s3a://{lake.bucket}/{arquivo['chave']}")
            validado = validar_tabela(df, nome, df_cadastro, config).cache()
            aceitos = validado.filter(F.size("motivos_rejeicao") == 0)
            rejeitados = validado.filter(F.size("motivos_rejeicao") > 0)
            recebidos, aprovados, recusados = (
                validado.count(),
                aceitos.count(),
                rejeitados.count(),
            )
            if recebidos != aprovados + recusados or recebidos != arquivo["linhas"]:
                raise ValueError("Falha de reconciliação Silver.")
            destinos = {}
            objetos = []
            for estado, tabela in [("validos", aceitos), ("rejeitados", rejeitados)]:
                destino = f"{prefixo}execucao={tentativa}/{nome}/{estado}/"
                objetos.extend(publicar_spark(tabela, destino, lake))
                destinos[f"prefixo_{estado}"] = destino
            motivos = {
                r["motivo"]: r["count"]
                for r in rejeitados.select(
                    F.explode("motivos_rejeicao").alias("motivo")
                )
                .groupBy("motivo")
                .count()
                .collect()
            }
            manifesto["tabelas"][nome] = {
                "recebidos": recebidos,
                "aprovados": aprovados,
                "rejeitados": recusados,
                "motivos": motivos,
                "objetos": objetos,
                **destinos,
            }
            validado.unpersist()
        lake.json(prefixo + "manifesto.json", manifesto)
        return manifesto
    finally:
        spark.stop()
