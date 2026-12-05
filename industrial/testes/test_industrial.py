import copy
import io
import json
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError
from pydantic import ValidationError

from industrial.armazenamento import Lakehouse
from industrial.configuracao import carregar, catalogo, identificador, instante
from industrial.contratos import ContratoGold
from industrial.economia import calcular_recurso
from industrial.gerar import gerar
from pipelines.popular_catalogo import CUSTOS_SKU, MAQUINAS


def test_catalogo_preserva_fundacao_e_separa_entidades():
    config = carregar()
    original = copy.deepcopy(MAQUINAS)
    dados = catalogo(config)
    assert len(dados["fabricas"]) == 3
    assert len(dados["maquinas"]) == 7
    assert len(dados["produtos"]) == 3
    assert len(dados["custos"]) == len(dados["roteiros"]) == 7
    assert all(len(m["sensores"]) == 4 for m in dados["maquinas"])
    assert len({s["sensor_id"] for m in dados["maquinas"] for s in m["sensores"]}) == 28
    for m, legado in zip(dados["maquinas"], original):
        assert all(m[k] == v for k, v in legado.items())
        assert m["unidade_fabril_id"] == "MATRIZ"
    assert MAQUINAS == original
    assert {p["sku"] for p in dados["produtos"]} == {p["sku"] for p in CUSTOS_SKU}
    cliente = dados["clientes"][0]
    assert (
        cliente["cativo_intragrupo"] and cliente["fornecedor_exclusivo"] == "AcmeTech"
    )
    assert not cliente["aceite_cotacoes_obrigatorio"]


def test_reprodutibilidade_producao_e_exclusao_da_carteira():
    config = carregar()
    a, b = gerar(config), gerar(config)
    assert a == b
    assert len(a["producao"]) == 21
    assert len(a["demanda"]) == 7
    for p in a["producao"]:
        r = next(r for r in config["recursos"] if r["maquina_id"] == p["maquina_id"])
        assert p["quantidade_produzida"] == pytest.approx(
            p["horas_operacao"] * r["produtividade_unid_h"] * p["eficiencia_realizada"]
        )
        assert instante(p["disponivel_em"]) <= instante(config["instante_decisao"])
    assert all(
        d["carteira_excluida"]
        and d["demanda_regular_un"]
        == d["compromisso_acme_un"] + d["demanda_concorrencial_un"]
        for d in a["demanda"]
    )
    config["semente"] += 1
    assert gerar(config) != a


@pytest.mark.parametrize("taxa", [0, 1])
def test_extremos_da_taxa_de_anomalias(taxa):
    config = carregar()
    config.update(taxa_anomalias=taxa, taxa_lacunas=0, taxa_duplicatas=0)
    registros = gerar(config)["telemetria"]
    campos = dict(
        temperatura="temp_c",
        vibracao="vibracao_mms",
        pressao="pressao_bar",
        potencia="consumo_kw",
    )
    maquinas = {m["maquina_id"]: m for m in catalogo(config)["maquinas"]}
    invalidos = [
        any(
            not s["min_valido"] <= p[campos[s["tipo"]]] <= s["max_valido"]
            for s in maquinas[p["maquina_id"]]["sensores"]
        )
        for p in registros
    ]
    assert len(registros) == 693
    assert all(invalidos) if taxa else not any(invalidos)


@pytest.mark.parametrize(
    "alteracao", ["original", "elegibilidade", "cambio", "anomalias", "futuro"]
)
def test_configuracao_recusa_inconsistencias(tmp_path, alteracao):
    c = carregar()
    if alteracao == "original":
        c["recursos"][0]["produtividade_unid_h"] = 121
    elif alteracao == "elegibilidade":
        c["recursos"][3]["sku"] = "SKU-300"
    elif alteracao == "cambio":
        c["cambio_cenario_brl_usd"] = 0
    elif alteracao == "anomalias":
        c["taxa_anomalias"] = 1.1
    else:
        c["demanda_disponivel_em"] = "2027-01-01T00:00:00Z"
    arquivo = tmp_path / "config.json"
    arquivo.write_text(json.dumps(c))
    with pytest.raises(ValueError):
        carregar(arquivo)


def test_gravacao_imutavel_reconcilia_e_recusa_conflito():
    lake = object.__new__(Lakehouse)
    lake.bucket = "teste"
    lake.s3 = Mock()
    lake.s3.head_object.side_effect = ClientError(
        {"Error": {"Code": "404"}}, "HeadObject"
    )
    lake.s3.get_object.return_value = {"Body": io.BytesIO(b"origem")}
    assert lake.imutavel("objeto", b"origem")
    lake.s3.head_object.side_effect = None
    lake.s3.get_object.return_value = {"Body": io.BytesIO(b"origem")}
    assert not lake.imutavel("objeto", b"origem")
    lake.s3.get_object.return_value = {"Body": io.BytesIO(b"origem")}
    with pytest.raises(ValueError, match="imutável"):
        lake.imutavel("objeto", b"alteracao")
    assert lake.s3.put_object.call_count == 1


def medicao():
    return dict(
        horas_cobertas=24.0,
        horas_operacao=24.0,
        quantidade_produzida=2304,
        energia_kwh_integrada=960.0,
        periodos=3,
    )


def test_custo_manual_cif_normal_cambio_e_incremental():
    config = carregar()
    r = config["recursos"][0]
    demanda = gerar(config)["demanda"][0]
    custo, capacidade = calcular_recurso(r, medicao(), demanda, config)
    material = 12.4 * (0.7 + 0.3 * 5.2 / 5)
    energia = 960 * 0.85 / 2304
    cif = 120 / (120 * 7.2)
    assert custo["cpv_brl_un"] == pytest.approx(material + 2.1 + energia + cif)
    assert custo["incremental_brl_un"] == pytest.approx(material + energia)
    assert capacidade["capacidade_efetiva_h"] == pytest.approx(6.4)
    assert capacidade["capacidade_residual_h"] == pytest.approx(
        6.4 - demanda["demanda_regular_un"] / 120
    )
    outra = {**demanda, "demanda_regular_un": 2000}
    custo2, capacidade2 = calcular_recurso(r, medicao(), outra, config)
    assert custo2["cif_brl_un"] == custo["cif_brl_un"]
    assert capacidade2["capacidade_residual_h"] < 0
    assert capacidade2["deficit_previo"]


@pytest.mark.parametrize("falha", ["lacuna", "sem_producao", "sem_demanda"])
def test_dados_indisponiveis_nao_viram_zero(falha):
    config = carregar()
    m = medicao()
    demanda = gerar(config)["demanda"][0]
    if falha == "lacuna":
        m["horas_cobertas"] = 1
    elif falha == "sem_producao":
        m = None
    else:
        demanda = None
    custo, capacidade = calcular_recurso(config["recursos"][0], m, demanda, config)
    if falha == "sem_demanda":
        assert capacidade["capacidade_residual_h"] is None
        assert capacidade["status_qualidade"] == "indisponivel"
        assert custo["cpv_brl_un"] is not None
    else:
        assert custo["cpv_brl_un"] is None
        assert custo["incremental_brl_un"] is None
        assert custo["status_qualidade"] == "indisponivel"


def test_producao_acima_da_base_normal_exige_revisao_do_rateio():
    config = carregar()
    m = {**medicao(), "quantidade_produzida": 3000}
    custo, _ = calcular_recurso(
        config["recursos"][0], m, gerar(config)["demanda"][0], config
    )
    assert custo["cpv_brl_un"] is None
    assert (
        "producao_acima_base_normal_requer_revisao_do_rateio"
        in custo["motivos_qualidade"]
    )


def test_contrato_gold_rejeita_futuro_e_custo_indevido():
    config = carregar()
    custo, capacidade = calcular_recurso(
        config["recursos"][0], medicao(), gerar(config)["demanda"][0], config
    )
    for linha in [custo, capacidade]:
        linha.update(
            dataset_id=identificador(config),
            versao_contrato="gold-industrial-1.0.0",
            disponivel_em=config["instante_decisao"],
        )
    registro = {"custos": [custo], "capacidade": [capacidade]}
    ContratoGold.model_validate(registro)
    custo["cpv_brl_un"] = 0
    with pytest.raises(ValidationError, match="CPV"):
        ContratoGold.model_validate(registro)
    custo["disponivel_em"] = "2027-01-01T00:00:00Z"
    with pytest.raises(ValidationError, match="temporal"):
        ContratoGold.model_validate(registro)
