from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from industrial.configuracao import carregar as industrial, instante
from industrial.id3.cambio import ClientePTAX, enriquecer
from industrial.id3.configuracao import carregar
from industrial.id3.produtor import injetar
from industrial.id3.repositorio import Repositorio
from industrial.id3.streaming import Streaming


@asynccontextmanager
async def ciclo(app):
    app.state.stream = Streaming(carregar())
    app.state.stream.iniciar()
    yield
    app.state.stream.encerrar()


app = FastAPI(title="Monitoramento industrial ID3", lifespan=ciclo)


@app.get("/health/live")
def saude():
    consultas = app.state.stream.consultas
    if not consultas or not all(q.isActive for q in consultas):
        raise HTTPException(503, "Consulta Structured Streaming inativa.")
    return {"status": "ativo", "consultas": len(consultas)}


@app.get("/painel")
def painel(maquina: str = "", fabrica: str = "", sensor: str = ""):
    return app.state.stream.processador.repo.painel(maquina, fabrica, sensor)


@app.post("/anomalia")
def anomalia():
    return injetar()


@app.post("/cambio")
def cambio(falha: bool = False):
    repo = app.state.stream.processador.repo
    cotacao = ClientePTAX().consultar(
        instante(industrial()["instante_decisao"]), falha=falha
    )
    try:
        resultado = enriquecer(cotacao)
    except Exception as erro:
        resultado = {
            "situacao": "enriquecimento_indisponivel",
            "erro": str(erro),
            "cotacao": cotacao,
        }
    repo.estado.replace_one(
        {"_id": "cambio"}, {**cotacao, "enriquecimento": resultado}, upsert=True
    )
    return {**cotacao, "enriquecimento": resultado}
