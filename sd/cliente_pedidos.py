"""Porta HTTP de persistência: gateway e consumidor não conhecem o banco."""

from datetime import datetime

import httpx
from fastapi.encoders import jsonable_encoder

from sd.observabilidade import cabecalhos_servico
from sd.repositorio import ConflitoLote, Repositorio


class ClientePedidos:
    def __init__(self, config):
        self.http = httpx.Client(base_url=config.pedidos, timeout=config.timeout)

    def _enviar(self, metodo, caminho, dados=None):
        resposta = self.http.request(metodo, caminho, headers=cabecalhos_servico(),
                                    **({"json": jsonable_encoder(dados)} if dados is not None else {}))
        if resposta.status_code == 409:
            raise ConflitoLote(resposta.json()["detail"])
        resposta.raise_for_status()
        registro = resposta.json()
        if isinstance(registro, dict):
            for campo in ("criado_em", "atualizado_em", "lease_ate"):
                if isinstance(registro.get(campo), str):
                    registro[campo] = datetime.fromisoformat(registro[campo])
        return registro

    def preparar(self):
        pass

    def pronto(self):
        return self.http.get("/health/ready").status_code == 200

    def criar(self, lote):
        return self._enviar("POST", "/interno/lotes", lote.model_dump(mode="json"))

    def obter(self, lote_id):
        return self._enviar("GET", f"/interno/lotes/{lote_id}")

    def reprocessar(self, lote_id):
        return self._enviar("POST", f"/interno/lotes/{lote_id}/reprocessar")

    def assumir(self, evento, segundos):
        return self._enviar("POST", "/interno/posses", {"evento": evento.model_dump(mode="json"), "segundos": segundos})

    def concluir(self, registro, resultados, duracao):
        return self._enviar("POST", f"/interno/lotes/{registro['_id']}/concluir",
                            {"token": registro["token"], "resultados": resultados, "duracao": duracao})

    def falhar(self, registro, erro, definitivo):
        return self._enviar("POST", f"/interno/lotes/{registro['_id']}/falhar",
                            {"token": registro["token"], "erro": erro, "definitivo": definitivo})

    def registrar_rejeitada(self, chave, erro, conteudo):
        return self._enviar("POST", "/interno/rejeitadas", {"chave": chave, "erro": erro, "conteudo": conteudo})

    def registrar_inferencia(self, cotacao, predicao):
        return self._enviar("POST", "/interno/historico", {"cotacao": cotacao.model_dump(mode="json"), "predicao": predicao.model_dump(mode="json")})

    def historico(self, requisicao_id):
        return self._enviar("GET", f"/interno/historico/{requisicao_id}")

    apresentar = staticmethod(Repositorio.apresentar)

    def close(self):
        self.http.close()
