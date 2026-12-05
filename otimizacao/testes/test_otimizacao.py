import copy
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from scipy.optimize import approx_fprime

from otimizacao.algoritmos import (
    busca_grade,
    gradiente_penalidades,
    otimizar_individual,
    referencia_markup,
    referencia_slsqp,
    reparar_para_teto,
    simulated_annealing,
)
from otimizacao.carteiras import gerar_carteira
from otimizacao.experimentos import simular_sobrecarga
from otimizacao.integracao import ler_snapshot
from otimizacao.modelagem import DadosIndisponiveis, Problema
from otimizacao.preditor import Preditor
from otimizacao.servico import criar_app


@pytest.fixture(scope="module")
def preditor():
    return Preditor()


@pytest.fixture(scope="module")
def snapshot():
    return ler_snapshot(Path(__file__).resolve().parents[2] / "docs/resultados/os-v1")


@pytest.fixture(scope="module")
def carteira(snapshot, preditor):
    return gerar_carteira(
        snapshot, preditor, snapshot["configuracao"], "gargalo", 20261206
    )


@pytest.fixture
def problema(carteira, snapshot, preditor):
    return Problema(
        copy.deepcopy(carteira), snapshot, preditor, snapshot["configuracao"]
    )


def test_objetivo_calculado_independentemente(problema):
    precos = referencia_markup(problema)
    probabilidades = problema.probabilidades(precos)
    esperado = sum(
        float(q) * (float(p) - float(c)) * float(prob)
        for q, p, c, prob in zip(
            problema.q, precos, problema.c, probabilidades, strict=True
        )
    )
    assert problema.avaliar(precos)["contribuicao_esperada_brl"] == pytest.approx(
        esperado
    )


@pytest.mark.parametrize("fracao", [0.0, 0.4, 1.0])
def test_equivalencia_pipeline_e_derivadas(problema, fracao):
    p = problema.precos(np.full(len(problema.q), fracao))
    assert problema.preditor.conferir(problema.carteira.cotacoes, p) < 1e-12
    h = 1e-5
    numerica = (problema.probabilidades(p + h) - problema.probabilidades(p - h)) / (
        2 * h
    )
    prob = problema.probabilidades(p)
    np.testing.assert_allclose(
        numerica, problema.b * prob * (1 - prob), atol=1e-10, rtol=1e-7
    )
    assert (numerica < 0).all()


@pytest.mark.parametrize("rho", [0.0, 1.0, 100.0])
def test_gradiente_penalizado_com_diferencas_finitas(problema, rho):
    u = np.full(len(problema.q), 0.1)
    _, analitico = problema.penalizada(u, rho)
    numerico = approx_fprime(u, lambda x: problema.penalizada(x, rho)[0], epsilon=1e-7)
    np.testing.assert_allclose(analitico, numerico, atol=3e-4, rtol=2e-5)


def test_margem_e_limites_comerciais(problema):
    assert np.all(problema.inferior >= problema.cpv / (1 - problema.margens))
    r = gradiente_penalidades(problema)
    assert r["viavel"]
    precos = np.asarray(r["precos"])
    assert np.all(precos >= problema.inferior - 1e-8)
    assert np.all(precos <= problema.superior + 1e-8)
    assert np.all((precos - problema.cpv) / precos >= problema.margens - 1e-8)


def test_markup_inviavel_e_referencia_reparada(problema):
    p = referencia_markup(problema)
    assert not problema.avaliar(p)["viavel"]
    assert problema.avaliar(reparar_para_teto(problema, p))["viavel"]


def test_individual_nao_garante_capacidade(problema):
    r = otimizar_individual(problema)
    assert (
        r["contribuicao_esperada_brl"]
        >= problema.avaliar(referencia_markup(problema))["contribuicao_esperada_brl"]
    )
    assert r["violacao_maxima_h"] > 0


def test_metodos_contra_slsqp(problema):
    referencia = referencia_slsqp(problema)
    assert referencia["viavel"] and referencia["sucesso_numerico"]
    for r in [gradiente_penalidades(problema), simulated_annealing(problema, 42)]:
        assert r["viavel"]
        assert (
            abs(
                referencia["contribuicao_esperada_brl"] - r["contribuicao_esperada_brl"]
            )
            / referencia["contribuicao_esperada_brl"]
            < 0.01
        )


def test_busca_grade_independente(carteira, snapshot, preditor):
    pequena = copy.deepcopy(carteira)
    pequena["cotacoes"] = pequena["cotacoes"][:2]
    for c in pequena["cotacoes"]:
        c["quantidade"] = round(c["quantidade"] * 1.5)
    p = Problema(pequena, snapshot, preditor, snapshot["configuracao"])
    grade = busca_grade(p, 81)
    referencia = referencia_slsqp(p)
    gradiente = gradiente_penalidades(p)
    assert grade["viavel"] and referencia["viavel"] and gradiente["viavel"]
    assert (
        abs(
            grade["contribuicao_esperada_brl"] - referencia["contribuicao_esperada_brl"]
        )
        / referencia["contribuicao_esperada_brl"]
        < 0.01
    )
    assert (
        abs(
            gradiente["contribuicao_esperada_brl"]
            - referencia["contribuicao_esperada_brl"]
        )
        / referencia["contribuicao_esperada_brl"]
        < 0.01
    )


def test_inviabilidade_nao_recomenda(problema):
    problema.B[0] = 0
    assert problema.diagnosticar()[0]["tipo"] == "capacidade_insuficiente_no_teto"
    for r in [gradiente_penalidades(problema), simulated_annealing(problema, 42)]:
        assert r["status"] == "inviavel" and r["precos"] is None


def test_deficit_nao_compensado_em_outra_fabrica(problema):
    problema.B[0] = -1
    problema.B[3] = 1000
    assert any(
        d["tipo"] == "deficit_previo" and d["maquina_id"] == "M-01"
        for d in problema.diagnosticar()
    )


def test_piso_acima_teto(problema):
    problema.inferior[0] = problema.superior[0] + 1
    assert problema.diagnosticar()[0]["tipo"] == "piso_acima_teto"


@pytest.mark.parametrize(
    "mutacao",
    [
        "custo",
        "horizonte",
        "publicacao",
        "modelo",
        "contexto",
        "desfecho",
        "fabrica",
        "duplicata",
    ],
)
def test_rejeitar_dados_incompativeis(mutacao, carteira, snapshot, preditor):
    c, s = copy.deepcopy(carteira), copy.deepcopy(snapshot)
    if mutacao == "custo":
        s["contratos"]["custos"][0].update(
            cpv_brl_un=None,
            status_qualidade="indisponivel",
            motivos_qualidade=["teste"],
        )
    if mutacao == "horizonte":
        c["horizonte_inicio"] = "2026-12-08T09:00:00Z"
    if mutacao == "publicacao":
        s["manifesto"]["publicado_em"] = "2026-12-06T00:00:00Z"
    if mutacao == "modelo":
        s["modelo_sha256"] = "0" * 64
    if mutacao == "contexto":
        c["cotacoes"][0]["contexto_disponivel_em"] = c["instante_decisao"]
    if mutacao == "desfecho":
        c["cotacoes"][0]["ultimo_desfecho_historico"] = "2026-12-06T00:00:00Z"
    if mutacao == "fabrica":
        c["cotacoes"][0]["unidade_fabril_id"] = "FILIAL-02"
    if mutacao == "duplicata":
        c["cotacoes"][1]["cotacao_id"] = c["cotacoes"][0]["cotacao_id"]
    with pytest.raises((ValueError, ValidationError, DadosIndisponiveis)):
        Problema(c, s, preditor, s["configuracao"])


def test_reprodutibilidade_carteira_e_annealing(carteira, snapshot, preditor, problema):
    assert carteira == gerar_carteira(
        snapshot, preditor, snapshot["configuracao"], "gargalo", 20261206
    )
    a, b = simulated_annealing(problema, 42), simulated_annealing(problema, 42)
    assert a["precos"] == b["precos"] and a["historico"] == b["historico"]


def test_simulacao_com_mesmos_numeros_aleatorios(problema):
    u = np.random.default_rng(42).random((5000, len(problema.q)))
    baixo = simular_sobrecarga(problema, problema.inferior, u)
    alto = simular_sobrecarga(problema, problema.superior, u)
    assert alto["sobrecarga_frequencia"] <= baixo["sobrecarga_frequencia"]
    assert alto == simular_sobrecarga(problema, problema.superior, u)


def test_hash_snapshot_detecta_alteracao(snapshot, tmp_path):
    (tmp_path / "entradas.json").write_text("{}")
    (tmp_path / "entradas.sha256").write_text("0" * 64)
    with pytest.raises(DadosIndisponiveis):
        ler_snapshot(tmp_path)


@pytest.mark.parametrize("campo", ["unidade", "historico", "quantidade"])
def test_rejeitar_unidades_e_contexto_sem_suporte(campo, carteira, snapshot, preditor):
    c, s = copy.deepcopy(carteira), copy.deepcopy(snapshot)
    if campo == "unidade":
        s["contratos"]["custos"][0]["moeda"] = "USD"
    if campo == "historico":
        c["cotacoes"][0]["ultimo_desfecho_historico"] = None
    if campo == "quantidade":
        c["cotacoes"][0]["quantidade"] = 5001
    with pytest.raises(ValueError):
        Problema(c, s, preditor, s["configuracao"])


def test_servico_exige_inferencia_antes_de_liberar(snapshot, preditor):
    import httpx

    def indisponivel(*args):
        raise httpx.ConnectError("Teste")

    with TestClient(criar_app(preditor, snapshot, indisponivel)) as cliente:
        r = cliente.post("/v1/recomendacoes", json={"cenario": "ociosa"})
        assert r.status_code == 503


def test_contrato_recomendacao_sem_venda(snapshot, preditor):
    with TestClient(
        criar_app(preditor, snapshot, lambda *args: {"cotacoes": 21})
    ) as cliente:
        r = cliente.post("/v1/recomendacoes", json={"cenario": "gargalo"})
        assert r.status_code == 200
        d = r.json()
        assert d["status"] == "recomendacao_viavel" and not d["venda_executada"]
        assert len(d["cotacoes"]) == 21 and len(d["capacidade"]) == 7
        assert (
            cliente.post(
                "/v1/recomendacoes", json={"cenario": "inexistente"}
            ).status_code
            == 422
        )
