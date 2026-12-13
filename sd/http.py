import httpx
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import TypeAdapter

from sd.contratos import Predicao
from sd.observabilidade import cabecalhos_servico


async def entrada_invalida(request: Request, erro: RequestValidationError):
    detalhes = [{k: item[k] for k in ("loc", "msg", "type")} for item in erro.errors()]
    return JSONResponse(status_code=422, content={"detail": detalhes})


class ClienteInferencia:
    def __init__(self, config):
        self.http = httpx.Client(base_url=config.inferencia, timeout=config.timeout)

    def inferir(self, cotacao):
        resposta = self.http.post(
            "/v1/inferencias",
            json=cotacao.model_dump(mode="json"),
            headers=cabecalhos_servico(),
        )
        resposta.raise_for_status()
        predicao = Predicao.model_validate(resposta.json())
        if (
            predicao.cotacao_id,
            predicao.instancia_id,
            predicao.requisicao_id,
            predicao.cliente_id,
            predicao.unidade_fabril_id,
        ) != (
            cotacao.cotacao_id,
            cotacao.instancia_id,
            cotacao.requisicao_id,
            cotacao.cliente_id,
            cotacao.unidade_fabril_id,
        ):
            raise ValueError("Correlação inválida na resposta da inferência.")
        return predicao

    def inferir_lote(self, lote):
        resposta = self.http.post(
            "/v1/inferencias/lote",
            json=lote.model_dump(mode="json"),
            headers=cabecalhos_servico(),
        )
        resposta.raise_for_status()
        predicoes = TypeAdapter(list[Predicao]).validate_python(resposta.json())
        esperado = [
            (c.instancia_id, c.cotacao_id, c.cliente_id, c.unidade_fabril_id)
            for c in lote.cotacoes
        ]
        recebido = [
            (p.instancia_id, p.cotacao_id, p.cliente_id, p.unidade_fabril_id)
            for p in predicoes
        ]
        if esperado != recebido or any(
            p.requisicao_id != lote.lote_id for p in predicoes
        ):
            raise ValueError("Correlação inválida no resultado do lote.")
        if len({p.modelo_sha256 for p in predicoes}) != 1:
            raise ValueError("Versões divergentes dentro do lote.")
        return [p.model_dump(mode="json") for p in predicoes]

    def pronto(self):
        return self.http.get("/health/ready").status_code == 200

    def close(self):
        self.http.close()
