import copy
import json

import pytest

from industrial.configuracao import carregar, catalogo
from industrial.energia import integrar_energia
from industrial.gerar import CAMPOS, gerar
from industrial.silver import validar_tabela
from industrial.spark import sessao


@pytest.fixture(scope="module")
def spark():
    s = sessao()
    s.sparkContext.setLogLevel("ERROR")
    yield s
    s.stop()


def dados(config):
    c = copy.deepcopy(config)
    c.update(taxa_anomalias=0, taxa_lacunas=0, taxa_duplicatas=0)
    return c, gerar(c)


def df_json(spark, linhas):
    return spark.read.json(
        spark.sparkContext.parallelize([json.dumps(l) for l in linhas])
    )


def cadastro_spark(spark, config):
    linhas = []
    for r, m in zip(config["recursos"], catalogo(config)["maquinas"]):
        l = dict(
            maquina_id=r["maquina_id"],
            catalogo_sku=r["sku"],
            catalogo_fabrica=r["unidade_fabril_id"],
            cadastro_disponivel_em=config["catalogo_disponivel_em"],
            horas_programadas=float(r["horas_programadas"]),
            produtividade_unid_h=float(r["produtividade_unid_h"]),
            eficiencia=r["eficiencia"],
        )
        for s in m["sensores"]:
            l[CAMPOS[s["tipo"]] + "_min"] = float(s["min_valido"])
            l[CAMPOS[s["tipo"]] + "_max"] = float(s["max_valido"])
        linhas.append(l)
    return spark.createDataFrame(linhas)


def test_silver_rejeita_duplicatas_limites_tipos_referencias_e_futuro(spark):
    config, base = dados(carregar())
    original = base["telemetria"][0]
    alteracoes = [
        dict(registro_id="zz-duplicata"),
        dict(registro_id="limite", evento_id="limite", consumo_kw=1000.0),
        dict(registro_id="fabrica", evento_id="fabrica", unidade_fabril_id="FILIAL-02"),
        dict(
            registro_id="futuro",
            evento_id="futuro",
            disponivel_em="2030-01-01T00:00:00Z",
        ),
        dict(registro_id="tipo", evento_id="tipo", consumo_kw="invalido"),
        dict(registro_id="referencia", evento_id="referencia", maquina_id="M-99"),
        dict(registro_id="tempo", evento_id="tempo", timestamp_evento="invalido"),
    ]
    validado = validar_tabela(
        df_json(spark, [original] + [{**original, **a} for a in alteracoes]),
        "telemetria",
        cadastro_spark(spark, config),
        config,
    )
    linhas = {r.registro_id: r.motivos_rejeicao for r in validado.collect()}
    assert linhas[original["registro_id"]] == []
    assert len(linhas) == 8 and sum(bool(m) for m in linhas.values()) == 7
    assert "duplicata" in linhas["zz-duplicata"]
    assert "valor_invalido:consumo_kw" in linhas["limite"]
    assert "valor_invalido:consumo_kw" in linhas["tipo"]
    assert "integridade_referencial" in linhas["fabrica"]
    assert "maquina_desconhecida" in linhas["referencia"]
    assert "informacao_futura_ou_data_invalida" in linhas["futuro"]
    assert "tempo_evento_invalido" in linhas["tempo"]


@pytest.mark.parametrize(
    "nome,alteracao,motivo",
    [
        (
            "producao",
            {"quantidade_produzida": -1},
            "valor_invalido:quantidade_produzida",
        ),
        ("producao", {"eficiencia_realizada": 0.1}, "producao_incoerente"),
        ("demanda", {"carteira_excluida": False}, "demanda_sem_exclusao_da_carteira"),
        ("demanda", {"demanda_regular_un": 1}, "reconciliacao_demanda"),
    ],
)
def test_silver_producao_e_demanda(spark, nome, alteracao, motivo):
    config, base = dados(carregar())
    linha = {**base[nome][0], **alteracao}
    resultado = validar_tabela(
        df_json(spark, [linha]), nome, cadastro_spark(spark, config), config
    ).first()
    assert motivo in resultado.motivos_rejeicao


def test_integracao_de_potencia_nao_atravessa_lacunas(spark):
    telemetria = spark.createDataFrame(
        [
            ("M-01", f"2026-11-30T{hora}:00Z", 40.0)
            for hora in ["08:00", "08:15", "08:45", "09:00"]
        ],
        ["maquina_id", "timestamp_evento", "consumo_kw"],
    )
    producao = spark.createDataFrame(
        [("M-01", "P-1", "2026-11-30T08:00:00Z", "2026-11-30T09:00:00Z")],
        ["maquina_id", "registro_id", "periodo_inicio", "periodo_fim"],
    )
    linha = integrar_energia(telemetria, producao, 15).first()
    assert linha.horas_cobertas == pytest.approx(0.5)
    assert linha.energia_kwh_integrada == pytest.approx(20.0)
