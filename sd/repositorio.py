from datetime import datetime, timedelta, timezone
from uuid import uuid4

from pymongo import MongoClient, ReturnDocument
from pymongo.errors import DuplicateKeyError

from sd.contratos import ResultadoLote
from sd.observabilidade import cabecalhos_rastro


def agora():
    return datetime.now(timezone.utc)


class ConflitoLote(ValueError):
    pass


class Repositorio:
    def __init__(self, config):
        self.client = MongoClient(
            config.uri_mongo,
            serverSelectionTimeoutMS=2000,
            connectTimeoutMS=2000,
            socketTimeoutMS=3000,
            tz_aware=True,
        )
        self.banco = self.client[config.banco]
        self.lotes = self.banco.lotes
        self.inferencias = self.banco.inferencias
        self.rejeitadas = self.banco.mensagens_rejeitadas

    def preparar(self):
        self.client.admin.command("ping")
        self.lotes.create_index([("publicado", 1), ("status", 1)])

    def criar(self, lote):
        instante = agora()
        registro = {
            "_id": str(lote.lote_id),
            "conteudo_sha256": lote.hash_conteudo(),
            "cotacoes": [c.model_dump(mode="json") for c in lote.cotacoes],
            "status": "pendente_publicacao",
            "publicado": False,
            "resultados": [],
            "tentativas": 0,
            "processamentos_concluidos": 0,
            "rastro": cabecalhos_rastro(),
            "criado_em": instante,
            "atualizado_em": instante,
        }
        try:
            self.lotes.insert_one(registro)
        except DuplicateKeyError:
            registro = self.obter(lote.lote_id)
            if registro["conteudo_sha256"] != lote.hash_conteudo():
                raise ConflitoLote(
                    "Identificador de lote já utilizado com outro conteúdo."
                )
        return registro

    def obter(self, lote_id):
        return self.lotes.find_one({"_id": str(lote_id)})

    def assumir(self, evento, segundos):
        instante = agora()
        token = str(uuid4())
        registro = self.lotes.find_one_and_update(
            {
                "_id": str(evento.lote_id),
                "conteudo_sha256": evento.conteudo_sha256,
                "status": {"$nin": ["concluido", "falhou"]},
                "$or": [
                    {"lease_ate": {"$exists": False}},
                    {"lease_ate": {"$lt": instante}},
                ],
            },
            {
                "$set": {
                    "status": "processando",
                    "token": token,
                    "lease_ate": instante + timedelta(seconds=segundos),
                    "atualizado_em": instante,
                },
                "$inc": {"tentativas": 1},
            },
            return_document=ReturnDocument.AFTER,
        )
        return registro

    def concluir(self, registro, resultados, duracao):
        atualizacao = self.lotes.update_one(
            {"_id": registro["_id"], "token": registro["token"], "lease_ate": {"$gt": agora()}},
            {
                "$set": {
                    "status": "concluido",
                    "resultados": resultados,
                    "processamento_ms": duracao,
                    "erro": None,
                    "atualizado_em": agora(),
                },
                "$inc": {"processamentos_concluidos": 1},
                "$unset": {"lease_ate": "", "token": ""},
            },
        )
        if atualizacao.modified_count != 1:
            raise RuntimeError("Posse do lote expirou; resultado não persistido.")

    def falhar(self, registro, erro, definitivo):
        atualizacao = self.lotes.update_one(
            {"_id": registro["_id"], "token": registro["token"], "lease_ate": {"$gt": agora()}},
            {
                "$set": {
                    "status": "falhou" if definitivo else "aguardando_retentativa",
                    "erro": erro,
                    "atualizado_em": agora(),
                },
                "$unset": {"lease_ate": "", "token": ""},
            },
        )
        if atualizacao.modified_count != 1:
            raise RuntimeError("Posse do lote perdida ao registrar falha.")

    def reprocessar(self, lote_id):
        self.lotes.update_one(
            {"_id": str(lote_id), "status": "falhou"},
            {
                "$set": {
                    "status": "pendente_publicacao",
                    "publicado": False,
                    "erro": None,
                    "tentativas": 0,
                    "atualizado_em": agora(),
                },
            },
        )
        return self.obter(lote_id)

    def registrar_rejeitada(self, chave, erro, conteudo):
        self.rejeitadas.update_one({"_id": chave}, {"$setOnInsert": {
            "erro": erro, "recebido_em": agora(), "conteudo": conteudo,
        }}, upsert=True)

    def registrar_inferencia(self, cotacao, predicao):
        import hashlib
        conteudo = hashlib.sha256(cotacao.model_dump_json().encode()).hexdigest()
        registro = {"_id": str(cotacao.requisicao_id), "conteudo_sha256": conteudo,
                    "cotacao": cotacao.model_dump(mode="json"),
                    "resultado": predicao.model_dump(mode="json"),
                    "rastro": cabecalhos_rastro(), "criado_em": agora()}
        try:
            self.inferencias.insert_one(registro)
        except DuplicateKeyError:
            if self.inferencias.find_one({"_id": registro["_id"]})["conteudo_sha256"] != conteudo:
                raise ConflitoLote("Requisição já utilizada com outro conteúdo.")

    def historico(self, requisicao_id):
        registro = self.inferencias.find_one({"_id": str(requisicao_id)})
        if registro:
            return {"requisicao_id": str(requisicao_id), "fluxo": "sincrono",
                    "resultados": [registro["resultado"]], "criado_em": registro["criado_em"]}
        registro = self.obter(requisicao_id)
        if registro and registro["status"] == "concluido":
            return {"requisicao_id": str(requisicao_id), "fluxo": "assincrono",
                    "resultados": registro["resultados"], "criado_em": registro["criado_em"]}
        return None

    @staticmethod
    def apresentar(registro):
        return ResultadoLote(
            lote_id=registro["_id"],
            status=registro["status"],
            resultados=registro["resultados"],
            tentativas=registro["tentativas"],
            processamentos_concluidos=registro["processamentos_concluidos"],
            criado_em=registro["criado_em"].isoformat(),
            atualizado_em=registro["atualizado_em"].isoformat(),
            erro=registro.get("erro"),
            processamento_ms=registro.get("processamento_ms"),
        )
