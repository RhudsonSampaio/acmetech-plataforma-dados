import json
from datetime import datetime, timezone
from uuid import uuid4

from pyspark.sql import functions as F

from industrial.armazenamento import (
    Lakehouse,
    ler_catalogo,
    publicar_spark,
    conferir_hashes,
)
from industrial.configuracao import identificador, instante
from industrial.economia import calcular_recurso
from industrial.energia import integrar_energia
from industrial.contratos import ContratoGold
from industrial.spark import sessao


def gold(config):
    lake = Lakehouse()
    dataset = identificador(config)
    prefixo = f"gold/industrial/v1/dataset={dataset}/"
    if lake.existe(prefixo + "manifesto.json"):
        return json.loads(lake.ler(prefixo + "manifesto.json"))
    silver = json.loads(
        lake.ler(f"silver/industrial/v1/dataset={dataset}/manifesto.json")
    )
    cadastro = ler_catalogo(dataset)
    if identificador(cadastro) != silver["catalogo_sha256"]:
        raise ValueError("Catálogo mudou após a Silver.")
    spark = sessao()
    spark.sparkContext.setLogLevel("WARN")
    try:
        tabelas = {
            n: spark.read.parquet(f"s3a://{lake.bucket}/{v['prefixo_validos']}")
            for n, v in silver["tabelas"].items()
        }
        energia = {
            r["maquina_id"]: r.asDict()
            for r in integrar_energia(
                tabelas["telemetria"], tabelas["producao"], config["intervalo_minutos"]
            ).collect()
        }
        producao = {
            r["maquina_id"]: r.asDict()
            for r in tabelas["producao"]
            .groupBy("maquina_id")
            .agg(
                F.sum("quantidade_produzida").alias("quantidade_produzida"),
                F.sum("horas_operacao").alias("horas_operacao"),
                F.count("registro_id").alias("periodos"),
            )
            .collect()
        }
        demandas = {r["maquina_id"]: r.asDict() for r in tabelas["demanda"].collect()}
        custos, capacidades = [], []
        for recurso in cadastro["custos"]:
            m = recurso["maquina_id"]
            medicao = (
                {**producao[m], **energia[m]}
                if m in producao and m in energia
                else None
            )
            custo, capacidade = calcular_recurso(
                recurso, medicao, demandas.get(m), config
            )
            for linha in [custo, capacidade]:
                linha.update(
                    dataset_id=dataset,
                    versao_contrato="gold-industrial-1.0.0",
                    disponivel_em=config["instante_decisao"],
                    observacao_inicio=config["inicio_observacao"],
                )
            custos.append(custo)
            capacidades.append(capacidade)
        tentativa = uuid4().hex
        arquivos = []
        for nome, linhas in [("custos", custos), ("capacidade", capacidades)]:
            destino = f"{prefixo}execucao={tentativa}/{nome}/"
            # JSON explicita os tipos nulos sem inventar valores econômicos.
            df = spark.read.json(
                spark.sparkContext.parallelize(
                    [json.dumps(l, ensure_ascii=False, allow_nan=False) for l in linhas]
                )
            )
            objetos = publicar_spark(df, destino, lake)
            arquivos.append(
                {
                    "tabela": nome,
                    "prefixo": destino,
                    "linhas": len(linhas),
                    "objetos": objetos,
                }
            )
        manifesto = {
            "dataset_id": dataset,
            "versao_contrato": "gold-industrial-1.0.0",
            "hipotese_sintetica": True,
            "publicado_em": datetime.now(timezone.utc).isoformat(),
            "instante_decisao": config["instante_decisao"],
            "horizonte_inicio": config["horizonte_inicio"],
            "horizonte_fim": config["horizonte_fim"],
            "arquivos": arquivos,
            "silver": silver,
            "configuracao": config,
        }
        lake.json(prefixo + "manifesto.json", manifesto)
        return manifesto
    finally:
        spark.stop()


def validar(config):
    lake = Lakehouse()
    dataset = identificador(config)
    prefixo = f"gold/industrial/v1/dataset={dataset}/"
    manifesto = json.loads(lake.ler(prefixo + "manifesto.json"))
    conferir_hashes(lake, [o for a in manifesto["arquivos"] for o in a["objetos"]])
    conferir_hashes(
        lake, [o for a in manifesto["silver"]["tabelas"].values() for o in a["objetos"]]
    )
    tabelas = {a["tabela"]: lake.tabela(a["prefixo"]) for a in manifesto["arquivos"]}
    for nome, df in tabelas.items():
        if (
            len(df) != len(config["recursos"])
            or df.duplicated(
                ["maquina_id", "unidade_fabril_id", "sku", "horizonte_inicio"]
            ).any()
            or not df.status_qualidade.eq("apto").all()
        ):
            raise ValueError(f"Contrato Gold indisponível ou inconsistente: {nome}.")
        if any(
            instante(d) > instante(config["instante_decisao"]) for d in df.disponivel_em
        ):
            raise ValueError("Vazamento temporal na Gold.")
    custos, capacidade = tabelas["custos"], tabelas["capacidade"]
    ContratoGold.model_validate(
        {
            nome: json.loads(df.to_json(orient="records", double_precision=15))
            for nome, df in tabelas.items()
        }
    )
    if not (
        abs(
            custos.cpv_brl_un
            - custos.material_brl_un
            - custos.mod_brl_un
            - custos.energia_brl_un
            - custos.cif_brl_un
        )
        < 1e-9
    ).all():
        raise ValueError("CPV não reconciliado.")
    if not (
        abs(
            capacidade.capacidade_residual_h
            - capacidade.capacidade_efetiva_h
            + capacidade.carga_regular_h
        )
        < 1e-9
    ).all():
        raise ValueError("Capacidade não reconciliada.")
    metricas = {
        "dataset_id": dataset,
        "custos_publicados": len(custos),
        "recursos_publicados": len(capacidade),
        "cobertura_minima_observada": float(custos.cobertura_energia.min()),
        "tabelas_silver": manifesto["silver"]["tabelas"],
        "contratos_validos": True,
    }
    lake.json(prefixo + "validacao.json", metricas)
    lake.json(
        "gold/industrial/v1/atual.json",
        {"manifesto": prefixo + "manifesto.json", "dataset_id": dataset},
        imutavel=False,
    )
    return metricas
