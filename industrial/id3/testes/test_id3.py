import json
from datetime import timedelta

import httpx
import pytest

from industrial.configuracao import instante
from industrial.id3.cambio import ClientePTAX
from industrial.id3.produtor import cadastro, gerar
from industrial.id3.qualidade import validar, avaliar_sensores
from industrial.id3.repositorio import agora


def leitura():
    maquina = cadastro()["M-01"]
    return gerar(maquina, "teste", 0, 7, 0), maquina


def test_reproducibilidade_e_elegibilidade():
    t = agora()
    for m in cadastro().values():
        a, g = gerar(m, "ensaio", 1, 7, 0.5, t)
        b, h = gerar(m, "ensaio", 1, 7, 0.5, t)
        assert a == b and g == h and len(g) == 4
        assert "injected_anomaly" not in a
        evento, motivos = validar(json.dumps(a), m["maquina_id"], cadastro(), t)
        assert evento and not motivos


@pytest.mark.parametrize(
    "alteracao",
    [
        {"temp_c": "42"},
        {"consumo_kw": True},
        {"sku": "SKU-X"},
        {"unidade_fabril_id": "FILIAL-02"},
        {"maquina_id": "M-99"},
        {"temp_c": None},
        {"timestamp_evento": "2026-12-15T00:00:00"},
        {"injected_anomaly": True},
        {"dataset_id": "x"},
    ],
)
def test_schema_e_referencias(alteracao):
    (d, _), m = leitura()
    d.update(alteracao)
    assert validar(json.dumps(d), m["maquina_id"], cadastro(), agora())[1]


def test_json_malformado():
    assert validar(b"{", "M-01", cadastro(), agora())[1]


def test_anomalia_valida_antes_da_filtragem():
    m = cadastro()["M-01"]
    d, g = gerar(m, "teste", 0, 7, 0, forcar=True)
    evento, motivos = validar(json.dumps(d), m["maquina_id"], cadastro(), agora())
    assert not motivos
    linhas = avaliar_sensores(evento, m, agora())
    assert (
        sum(l["fora_faixa"] for l in linhas)
        == sum(l["injected_anomaly"] for l in g)
        == 1
    )
    assert linhas[0]["valor"] > 140


def test_limite_inferior_e_chave():
    (d, _), m = leitura()
    d["temp_c"] = -1
    evento, motivos = validar(json.dumps(d), "M-02", cadastro(), agora())
    assert "chave_kafka_divergente" in motivos
    assert avaliar_sensores(evento, m, agora())[0]["fora_faixa"]


def test_evento_futuro():
    (d, _), m = leitura()
    d["timestamp_evento"] = (agora() + timedelta(minutes=1)).isoformat()
    assert "evento_no_futuro" in validar(json.dumps(d), "M-01", cadastro(), agora())[1]


CORPO = {
    "value": [
        {
            "cotacaoCompra": 5.69,
            "cotacaoVenda": 5.70,
            "dataHoraCotacao": "2026-12-04 13:00:00",
        },
        {
            "cotacaoCompra": 9.0,
            "cotacaoVenda": 9.01,
            "dataHoraCotacao": "2026-12-07 13:00:00",
        },
    ]
}


def cliente(pasta, handler):
    return ClientePTAX(
        pasta,
        httpx.Client(transport=httpx.MockTransport(handler)),
        dormir=lambda s: None,
    )


def test_cache_corte_e_falha(tmp_path):
    c = cliente(tmp_path, lambda req: httpx.Response(200, json=CORPO))
    corte = instante("2026-12-05T00:00:00Z")
    real = c.consultar(corte)
    assert real["brl_usd"] == 5.70 and real["situacao"] == "atualizado_api"
    fallback = c.consultar(corte, falha=True)
    assert fallback["brl_usd"] == 5.70 and fallback["situacao"] == "cache_fallback"
    assert (
        c.consultar(instante("2026-12-01T00:00:00Z"), falha=True)["situacao"]
        == "indisponivel"
    )


@pytest.mark.parametrize(
    "corpo",
    [
        {},
        {"value": "invalido"},
        {"value": [{"cotacaoVenda": -1}]},
        {
            "value": [
                {
                    "cotacaoCompra": 1,
                    "cotacaoVenda": "5.7",
                    "dataHoraCotacao": "2026-12-04",
                }
            ]
        },
    ],
)
def test_cotacao_invalida_sem_cache(tmp_path, corpo):
    c = cliente(tmp_path, lambda req: httpx.Response(200, json=corpo))
    dado = c.consultar(instante("2026-12-05T00:00:00Z"))
    assert (
        dado["situacao"] == "indisponivel"
        and "brl_usd" not in dado
        and dado["tentativas"] == 1
    )


def test_retry_after_e_recuperacao(tmp_path):
    chamadas, esperas = [], []

    def handler(req):
        chamadas.append(req)
        return (
            httpx.Response(429, headers={"Retry-After": "3"})
            if len(chamadas) == 1
            else httpx.Response(200, json=CORPO)
        )

    c = cliente(tmp_path, handler)
    c.dormir = esperas.append
    dado = c.consultar(instante("2026-12-05T00:00:00Z"))
    assert dado["tentativas"] == 2 and 3 in esperas


def test_cache_corrompido(tmp_path):
    (tmp_path / "cotacao-invalida.json").write_text("{}")
    c = cliente(tmp_path, lambda req: None)
    assert (
        c.consultar(instante("2026-12-05T00:00:00Z"), falha=True)["situacao"]
        == "indisponivel"
    )
