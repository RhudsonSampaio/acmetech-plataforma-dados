import copy
import hashlib
import io
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from otimizacao.algoritmos import gradiente_penalidades, simulated_annealing
from otimizacao.auditoria import Auditorias, etapas, estado, instancias
from otimizacao.comercial_portal import (
    ContextoComercial,
    PedidoComercial,
    carregar_clientes,
    resumo_simulacao,
)
from otimizacao.integracao import ler_snapshot
from otimizacao.modelagem import Problema
from otimizacao.preditor import Preditor
from otimizacao.servico import criar_app

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def snapshot():
    return ler_snapshot(RAIZ / "docs/resultados/os-v1")


@pytest.fixture(scope="module")
def preditor():
    return Preditor()


@pytest.fixture
def clientes(snapshot):
    return [
        {**c, "nome": "ACME Corporation" if c["key_account"] else c["cliente_id"]}
        for c in snapshot["contextos"]
    ]


@pytest.fixture
def contexto(snapshot, preditor, clientes):
    return ContextoComercial(snapshot, preditor, clientes)


@pytest.fixture
def pedido():
    return PedidoComercial(
        itens=[
            dict(
                cotacao_id="COT-1",
                cliente_id="CLI-00000",
                sku="SKU-100",
                unidade_fabril_id="MATRIZ",
                maquina_id="M-01",
                quantidade=100,
                preco_proposto=23,
            )
        ]
    )


def test_busca_por_codigo_nome_e_sem_resultados(contexto):
    assert contexto.catalogo("acme")["clientes"][0]["cliente_id"] == "CLI-00000"
    assert contexto.catalogo("CLI-00000")["encontrados"] == 1
    assert contexto.catalogo("não cadastrado")["clientes"] == []


def test_contexto_comercial_nao_recebe_atributos_do_navegador(contexto, pedido):
    c = contexto.carteira(pedido)["cotacoes"][0]
    assert c["segmento"] == "Fabricantes de engenhocas"
    assert c["historico_aceite"] == pytest.approx(0.619047619047619)
    adulterado = pedido.model_dump()
    adulterado["itens"][0]["historico_aceite"] = 1
    with pytest.raises(ValueError):
        PedidoComercial.model_validate(adulterado)


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("cliente_id", "inexistente"),
        ("unidade_fabril_id", "FILIAL-02"),
        ("maquina_id", "M-02"),
        ("sku", "SKU-300"),
    ],
)
def test_contexto_rejeita_cliente_ou_recurso_incompativel(
    contexto, pedido, campo, valor
):
    setattr(pedido.itens[0], campo, valor)
    with pytest.raises(ValueError):
        contexto.problema(pedido)


def test_projecao_independente_dos_valores_exibidos(contexto, pedido):
    p = contexto.problema(pedido)
    r = resumo_simulacao(p, [23])
    item = r["itens"][0]
    prob = p.probabilidades(np.array([23]))[0]
    assert item["contribuicao_esperada"] == pytest.approx(100 * (23 - p.c[0]) * prob)
    assert item["faturamento_esperado"] == pytest.approx(100 * 23 * prob)
    assert item["margem"] == pytest.approx((23 - p.cpv[0]) / 23)
    assert item["carga_esperada_h"] == pytest.approx(
        100 * p.capacidades[0].horas_por_unidade * prob
    )
    assert len(item["curva"]) == 81
    assert item["curva"][0]["probabilidade"] > item["curva"][-1]["probabilidade"]
    assert not resumo_simulacao(p, [1])["avaliacao"]["viavel"]


def test_historico_somente_anterior_ao_corte(snapshot):
    s = copy.deepcopy(snapshot)
    corte = pd.Timestamp(s["manifesto"]["instante_decisao"])
    quadros = {
        "clientes.parquet": pd.DataFrame(
            [
                dict(
                    cliente_id="X",
                    nome="Cliente",
                    segmento="Segmento",
                    key_account=False,
                ),
                dict(
                    cliente_id="Y",
                    nome="Sem histórico",
                    segmento="Segmento",
                    key_account=False,
                ),
            ]
        ),
        "cotacoes.parquet": pd.DataFrame(
            dict(
                cliente_id=["X"] * 4,
                instancia_id=[0] * 4,
                aceite=[1, 0, 0, None],
                data_desfecho=[
                    corte - pd.Timedelta(days=1),
                    corte,
                    corte + pd.Timedelta(days=1),
                    corte - pd.Timedelta(days=2),
                ],
            )
        ),
    }
    dados = {}
    s["origens_comerciais"] = []
    for nome, quadro in quadros.items():
        b = io.BytesIO()
        quadro.to_parquet(b, index=False)
        dados[nome] = b.getvalue()
        s["origens_comerciais"].append(
            {"chave": nome, "sha256": hashlib.sha256(dados[nome]).hexdigest()}
        )

    class Lake:
        def ler(self, chave):
            return dados[chave]

    clientes = carregar_clientes(s, Lake())
    assert clientes[0]["historico_aceite"] == 1
    assert clientes[1]["historico_aceite"] is None
    dados["clientes.parquet"] += b"adulterado"
    with pytest.raises(ValueError, match="diverge"):
        carregar_clientes(s, Lake())


@pytest.mark.parametrize("metodo", ["gradiente", "annealing"])
@pytest.mark.parametrize("instancia", ["grade", "ativa"])
def test_auditoria_nao_altera_resultado_semente_ou_historico(
    snapshot, preditor, metodo, instancia
):
    carteira = instancias(snapshot, preditor, RAIZ / "docs/resultados/os-v1")[instancia]
    p = Problema(carteira, snapshot, preditor, snapshot["configuracao"])
    eventos = []

    def executar(observar=None):
        return (
            gradiente_penalidades(p, observar=observar)
            if metodo == "gradiente"
            else simulated_annealing(p, 42, observar=observar)
        )

    original = executar()
    auditado = executar(lambda tipo, **dados: eventos.append((tipo, dados)))
    original.pop("tempo_s")
    auditado.pop("tempo_s")
    assert original == auditado
    assert len(eventos) > 10
    if metodo == "annealing":
        vizinhos = [d for t, d in eventos if t == "vizinho"]
        assert any(d["aceito"] and d["delta"] > 0 for d in vizinhos)
        assert all((d["sorteio"] is None) == (d["delta"] <= 0) for d in vizinhos)
    if instancia == "ativa":
        assert max(auditado["utilizacao_residual"]) > 0.999


def test_valores_da_auditoria_iguais_ao_backend(contexto, pedido):
    p = contexto.problema(pedido)
    u = np.array([0.1])
    rho = 100
    e = estado(p, p.precos(u), rho)
    valor, grad = p.penalizada(u, rho)
    assert e["J"] == valor
    np.testing.assert_array_equal(e["gradiente_J_u"], grad)
    h = 1e-6
    precos = p.precos(u)
    fd = (
        p.avaliar(precos + h)["contribuicao_esperada_brl"]
        - p.avaliar(precos - h)["contribuicao_esperada_brl"]
    ) / (2 * h)
    assert e["gradiente_F"][0] == pytest.approx(fd, rel=1e-7)
    quadros = etapas(
        dict(tipo="gradiente", dados=dict(estado=e, u=u.tolist(), rho=rho, norma=0.2))
    )
    assert len(quadros) == 9 and "\\nabla" in quadros[-1]["formula"]


def test_rotas_comerciais_auditoria_exportacao_e_reproducao(
    snapshot, preditor, clientes, pedido, tmp_path
):
    auditorias = Auditorias(tmp_path)
    app = criar_app(
        preditor,
        snapshot,
        lambda p, precos: {
            "erro_maximo_probabilidade": p.preditor.conferir(
                p.carteira.cotacoes, np.array(precos)
            )
        },
        clientes=clientes,
        auditorias=auditorias,
    )
    with TestClient(app) as c:
        assert c.get("/v1/comercial/catalogo?q=ACME").json()["encontrados"] == 1
        assert (
            c.post("/v1/comercial/simular", json=pedido.model_dump()).status_code == 200
        )
        assert (
            c.post("/v1/comercial/recomendar", json=pedido.model_dump()).json()[
                "status"
            ]
            == "recomendacao_viavel"
        )
        assert (
            c.get("/v1/laboratorio").json()["natureza"]
            == "evidencia_cientifica_versionada"
        )
        inicio = c.post(
            "/v1/auditorias", json={"instancia": "ativa", "metodo": "gradiente"}
        )
        assert inicio.status_code == 202
        id = inicio.json()["execucao_id"]
        for _ in range(200):
            d = c.get("/v1/auditorias/" + id).json()
            if d["status"] != "executando":
                break
            time.sleep(0.05)
        assert d["status"] == "concluida", d
        assert d["restricoes_ativas"] == ["M-01"]
        eventos = c.get(f"/v1/auditorias/{id}/eventos?limite=500").json()["eventos"]
        assert eventos[0]["tipo"] == "formulacao"
        assert c.get(f"/v1/auditorias/{id}/etapas/0").json()["quadros"]
        exportado = c.get(f"/v1/auditorias/{id}/exportar").json()
        assert len(exportado["historico_matematico"]) == d["eventos"]
        assert c.get(f"/v1/auditorias/{id}/exportar?formato=csv").text.startswith(
            "sequencia,tipo,iteracao,dados_json"
        )
        assert c.get("/v1/auditorias").json()[0]["execucao_id"] == id
        assert c.get("/v1/auditorias/invalido").status_code == 404
        assert c.get(f"/v1/auditorias/{id}/eventos?inicio=-1").status_code == 422
        assert (
            c.post("/v1/auditorias", json={"instancia": "selecionada"}).status_code
            == 422
        )
        assert c.get(f"/v1/auditorias/{id}/etapas/999999").status_code == 404


def test_auditoria_limita_dimensao_e_preserva_evidencias(snapshot, preditor, tmp_path):
    a = Auditorias(tmp_path)
    d = instancias(snapshot, preditor, RAIZ / "docs/resultados/os-v1")["grade"]
    d["cotacoes"].append({**d["cotacoes"][0], "cotacao_id": "extra"})
    p = Problema(d, snapshot, preditor, snapshot["configuracao"])
    with pytest.raises(ValueError, match="uma ou duas"):
        a.iniciar(p, "gradiente", 1, lambda p, x: {})
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("metodo", ["gradiente", "annealing"])
def test_equivalencia_instrumentada_na_carteira_de_21_cotacoes(
    snapshot, preditor, metodo
):
    from otimizacao.carteiras import gerar_carteira

    carteira = gerar_carteira(
        snapshot, preditor, snapshot["configuracao"], "gargalo", 20261206
    )
    p = Problema(carteira, snapshot, preditor, snapshot["configuracao"])

    def executar(observar=None):
        return (
            gradiente_penalidades(p, observar=observar)
            if metodo == "gradiente"
            else simulated_annealing(p, 20261206, observar=observar)
        )

    original = executar()
    instrumentado = executar(lambda tipo, **dados: None)
    original.pop("tempo_s")
    instrumentado.pop("tempo_s")
    assert original == instrumentado


def test_execucao_interrompida_e_recusa_de_concorrencia(contexto, pedido, tmp_path):
    a = Auditorias(tmp_path)
    p = contexto.problema(pedido)
    a.vaga.acquire()
    with pytest.raises(RuntimeError, match="em execução"):
        a.iniciar(p, "gradiente", 1, lambda p, x: {})
    a.vaga.release()
    pasta = tmp_path / ("a" * 32)
    pasta.mkdir()
    a.gravar(pasta, {"status": "executando", "processo": "outra-inicializacao"})
    assert a.consultar("a" * 32)["status"] == "interrompida"


def test_proxy_preserva_aceitacao_assincrona_e_exportacao(monkeypatch):
    from email.message import Message
    from industrial import portal

    class Resposta:
        status = 202
        headers = Message()
        headers["Content-Type"] = "application/json"

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def read(self):
            return b'{"status":"executando"}'

    monkeypatch.setattr(portal, "urlopen", lambda *args, **kwargs: Resposta())
    with TestClient(portal.app) as cliente:
        resposta = cliente.post("/api/os/auditorias", json={"instancia": "ativa"})
        assert resposta.status_code == 202
        assert resposta.json()["status"] == "executando"


def test_notacao_cientifica_em_latex_preserva_expoente():
    from otimizacao.auditoria import numero

    assert numero(3.041393e-260) == r"3.041393\times10^{-260}"
    assert numero(12.5) == "12.5"
