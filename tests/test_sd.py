import json
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from pymongo.errors import ServerSelectionTimeoutError

from comercial.modelo import carregar_pipeline, prever_probabilidade
from sd.configuracao import Configuracao
from sd.consumidor import Retentativa, consumir_mensagem, processar_evento
from sd.contratos import Cotacao, EventoLote, Lote, SolicitacaoInferencia
from sd.gateway import criar_app as criar_gateway
from sd.http import ClienteInferencia
from sd.inferencia import criar_app as criar_inferencia
from sd.mensageria import despachar_pendentes
from sd.publicar_comercial import preparar_publicacao, publicar
from sd.repositorio import ConflitoLote


@pytest.fixture
def cotacao():
    return dict(
        cotacao_id="C-1",
        cliente_id="CLI-00000",
        instancia_id=0,
        sku="SKU-100",
        unidade_fabril_id="MATRIZ",
        quantidade=80,
        preco_candidato=22.0,
        preco_referencia=22.0,
        segmento="Fabricantes de engenhocas",
        historico_aceite=0.5,
        key_account=True,
    )


@pytest.fixture
def lote(cotacao):
    return Lote(lote_id=uuid4(), cotacoes=[cotacao])


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("quantidade", 0),
        ("quantidade", True),
        ("quantidade", 1.5),
        ("preco_referencia", 0),
        ("preco_candidato", float("inf")),
        ("historico_aceite", -0.1),
        ("historico_aceite", float("nan")),
        ("unidade_fabril_id", "FILIAL-02"),
        ("sku", "SKU-999"),
        ("cliente_id", " "),
    ],
)
def test_contrato_rejeita_entrada_invalida(cotacao, campo, valor):
    with pytest.raises(ValidationError):
        Cotacao.model_validate({**cotacao, campo: valor})


def test_correlacao_e_instancias(lote, cotacao):
    with pytest.raises(ValidationError):
        Lote(cotacoes=[cotacao, cotacao])
    assert len(Lote(cotacoes=[cotacao, {**cotacao, "instancia_id": 1}]).cotacoes) == 2
    assert (
        lote.hash_conteudo() == Lote.model_validate(lote.model_dump()).hash_conteudo()
    )
    with pytest.raises(ValidationError):
        Lote(cotacoes=[{**cotacao, "cotacao_id": str(i)} for i in range(101)])


def test_inferencia_reutiliza_modelo_sem_retreinar(cotacao):
    original = Path("modelos/aceite-v1/pipeline.joblib").read_bytes()
    with TestClient(criar_inferencia()) as client:
        payload = {**cotacao, "requisicao_id": str(uuid4())}
        r = client.post("/v1/inferencias", json=payload)
        assert r.status_code == 200
        p = r.json()
        esperado = prever_probabilidade(
            carregar_pipeline("modelos/aceite-v1"),
            pd.DataFrame([Cotacao(**cotacao).atributos()]),
        )[0]
        assert p["probabilidade_aceite"] == pytest.approx(esperado, abs=1e-15)
        assert p["requisicao_id"] == payload["requisicao_id"]
        assert (
            p["modelo_sha256"]
            == json.loads(Path("modelos/aceite-v1/metadados.json").read_text())[
                "modelo_sha256"
            ]
        )
        lote = client.post("/v1/inferencias/lote", json={"cotacoes": [cotacao]}).json()
        assert lote[0]["probabilidade_aceite"] == p["probabilidade_aceite"]
        assert client.get("/health/ready").status_code == 200
        assert (
            client.post(
                "/v1/inferencias", json={**payload, "quantidade": 0}
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/v1/inferencias", json={**payload, "historico_aceite": None}
            ).status_code
            == 200
        )
    assert Path("modelos/aceite-v1/pipeline.joblib").read_bytes() == original


def test_hash_e_dependencias_na_inicializacao(tmp_path, cotacao):
    origem = Path("modelos/aceite-v1")
    for nome in ["pipeline.joblib", "metadados.json"]:
        (tmp_path / nome).write_bytes((origem / nome).read_bytes())
    (tmp_path / "pipeline.joblib").write_bytes(b"alterado")
    with pytest.raises(ValueError, match="Hash"):
        with TestClient(criar_inferencia(Configuracao(modelo=tmp_path))):
            pass
    meta = json.loads((tmp_path / "metadados.json").read_text())
    meta["dependencias"]["scikit-learn"] = "0.0.0"
    (tmp_path / "metadados.json").write_text(json.dumps(meta))
    with pytest.raises(RuntimeError, match="incompatível"):
        with TestClient(criar_inferencia(Configuracao(modelo=tmp_path))):
            pass


def gateway(repo=None, cliente=None):
    repo = repo or Mock()
    repo.lotes.find.return_value.limit.return_value = []
    return criar_gateway(repositorio=repo, publicador=Mock(), cliente=cliente or Mock())


@pytest.mark.parametrize(
    "erro,status",
    [
        (httpx.ReadTimeout("timeout"), 504),
        (httpx.ConnectError("indisponível"), 503),
        (ValueError("resposta inválida"), 502),
    ],
)
def test_gateway_indisponibilidade(cotacao, erro, status):
    cliente = Mock()
    cliente.inferir.side_effect = erro
    with TestClient(gateway(cliente=cliente)) as client:
        assert client.post("/v1/inferencias", json=cotacao).status_code == status
        assert (
            client.post(
                "/v1/inferencias", json={**cotacao, "quantidade": 0}
            ).status_code
            == 422
        )
        assert client.get("/docs").status_code == 200
        assert "/estaticos/swagger/" in client.get("/docs").text
        assert "cdn.jsdelivr.net" not in client.get("/docs").text


def test_gateway_mongo_indisponivel_e_conflito(lote):
    repo = Mock()
    with TestClient(gateway(repo=repo)) as client:
        repo.criar.side_effect = ServerSelectionTimeoutError("offline")
        assert (
            client.post("/v1/lotes", json=lote.model_dump(mode="json")).status_code
            == 503
        )
        repo.criar.side_effect = ConflitoLote("conflito")
        assert (
            client.post("/v1/lotes", json=lote.model_dump(mode="json")).status_code
            == 409
        )
        repo.obter.return_value = None
        assert client.get(f"/v1/lotes/{lote.lote_id}").status_code == 404
        repo.client.admin.command.side_effect = ServerSelectionTimeoutError("offline")
        assert client.get("/health/ready").status_code == 503


def test_cliente_verifica_correlacao(cotacao):
    config = Configuracao(inferencia="http://test")
    cliente = ClienteInferencia(config)
    cotacao = SolicitacaoInferencia(**cotacao)
    body = dict(
        requisicao_id=str(cotacao.requisicao_id),
        cotacao_id="OUTRA",
        cliente_id=cotacao.cliente_id,
        instancia_id=0,
        unidade_fabril_id="MATRIZ",
        probabilidade_aceite=0.5,
        modelo_id="v1",
        modelo_sha256="0" * 64,
    )
    cliente.http.close()
    cliente.http = httpx.Client(
        base_url="http://test",
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=body)),
    )
    with pytest.raises(ValueError, match="Correlação"):
        cliente.inferir(cotacao)
    cliente.close()


def registro(lote):
    return dict(
        _id=str(lote.lote_id),
        conteudo_sha256=lote.hash_conteudo(),
        cotacoes=[c.model_dump(mode="json") for c in lote.cotacoes],
        status="processando",
        token="posse",
        tentativas=1,
    )


def test_confirmacao_somente_apos_persistencia_e_reentrega(lote):
    eventos = []
    repo, cliente, consumer, msg = Mock(), Mock(), Mock(), Mock()
    reg = registro(lote)
    repo.obter.return_value = reg
    repo.assumir.return_value = reg
    repo.concluir.side_effect = lambda *a: eventos.append("persistir")
    consumer.commit.side_effect = lambda **kw: eventos.append("commit")
    cliente.inferir_lote.return_value = []
    evento = EventoLote(lote_id=lote.lote_id, conteudo_sha256=lote.hash_conteudo())
    msg.value.return_value = evento.model_dump_json().encode()
    consumir_mensagem(consumer, msg, repo, cliente, Configuracao())
    assert eventos == ["persistir", "commit"]
    repo.obter.return_value = {**reg, "status": "concluido"}
    consumir_mensagem(consumer, msg, repo, cliente, Configuracao())
    assert cliente.inferir_lote.call_count == 1
    assert repo.concluir.call_count == 1
    assert consumer.commit.call_count == 2


def test_nao_confirma_quando_persistencia_falha(lote):
    repo, cliente, consumer, msg = Mock(), Mock(), Mock(), Mock()
    repo.obter.return_value = repo.assumir.return_value = registro(lote)
    repo.concluir.side_effect = ServerSelectionTimeoutError("offline")
    evento = EventoLote(lote_id=lote.lote_id, conteudo_sha256=lote.hash_conteudo())
    msg.value.return_value = evento.model_dump_json().encode()
    with pytest.raises(ServerSelectionTimeoutError):
        consumir_mensagem(consumer, msg, repo, cliente, Configuracao())
    consumer.commit.assert_not_called()


def test_falha_transitoria_e_limite(lote):
    repo, cliente = Mock(), Mock()
    reg = registro(lote)
    repo.obter.return_value = repo.assumir.return_value = reg
    cliente.inferir_lote.side_effect = httpx.ConnectError("offline")
    evento = EventoLote(lote_id=lote.lote_id, conteudo_sha256=lote.hash_conteudo())
    with pytest.raises(Retentativa):
        processar_evento(repo, cliente, evento, Configuracao())
    assert repo.falhar.call_args.args[-1] is False
    processar_evento(repo, cliente, evento, Configuracao(max_tentativas=1))
    assert repo.falhar.call_args.args[-1] is True


def test_outbox_nao_perde_publicacao_em_falha(lote):
    repo, publisher = Mock(), Mock()
    repo.lotes.find.return_value.limit.return_value = [registro(lote)]
    publisher.publicar.side_effect = RuntimeError("sem confirmação")
    with pytest.raises(RuntimeError):
        despachar_pendentes(repo, publisher)
    repo.lotes.update_one.assert_not_called()


@pytest.mark.parametrize("conteudo", [b"{invalido", None])
def test_quarentena_antes_do_commit(conteudo):
    repo, consumer, msg = Mock(), Mock(), Mock()
    msg.value.return_value = conteudo
    consumir_mensagem(consumer, msg, repo, Mock(), Configuracao())
    repo.rejeitadas.update_one.assert_called_once()
    consumer.commit.assert_called_once_with(message=msg, asynchronous=False)
    repo.rejeitadas.update_one.side_effect = ServerSelectionTimeoutError("offline")
    consumer.reset_mock()
    with pytest.raises(ServerSelectionTimeoutError):
        consumir_mensagem(consumer, msg, repo, Mock(), Configuracao())
    consumer.commit.assert_not_called()


def test_publicacao_preserva_manifesto_e_instancia(tmp_path):
    from comercial.configuracao import carregar_configuracao
    from comercial.gerar import gerar_base

    config = carregar_configuracao()
    config["perfis"]["desenvolvimento"] = 200
    base = tmp_path / "dados"
    gerar_base(config, "desenvolvimento", base)
    indice = preparar_publicacao(base)
    assert indice["linhas"] == 200 and indice["instancias_independentes"] == 1
    assert indice["arquivos"][0]["destino"] == "instancia=0000/cotacoes.parquet"
    s3 = Mock()
    objetos = {}

    def enviar(arquivo, bucket, chave, **kw):
        objetos[chave] = Path(arquivo).read_bytes()

    s3.upload_file.side_effect = enviar
    from io import BytesIO

    s3.get_object.side_effect = lambda **kw: {"Body": BytesIO(objetos[kw["Key"]])}
    assert publicar(base, s3, "lake")["dataset_id"] == indice["dataset_id"]
    assert s3.put_object.call_args.kwargs["Key"].endswith("manifesto-lakehouse.json")
    (base / "cotacoes-0000.parquet").write_bytes(b"corrompido")
    with pytest.raises(ValueError, match="diverge"):
        preparar_publicacao(base)


def test_preco_relativo_subnormal_rejeitado(cotacao):
    with pytest.raises(ValidationError):
        Cotacao.model_validate(
            {**cotacao, "preco_candidato": 1e-300, "preco_referencia": 1e300}
        )
