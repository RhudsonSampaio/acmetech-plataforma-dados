import threading

from fastapi import FastAPI, HTTPException

from industrial.configuracao import carregar

app = FastAPI(title="AcmeTech Processamento Industrial", docs_url=None, redoc_url=None)
trava = threading.Lock()


def executar(etapa):
    config = carregar()
    if etapa == "bronze":
        from industrial.gerar import bronze

        return bronze(config)
    if etapa == "silver":
        from industrial.silver import silver

        return silver(config)
    if etapa == "gold":
        from industrial.gold import gold

        return gold(config)
    if etapa == "validar":
        from industrial.gold import validar

        return validar(config)
    raise ValueError("Etapa industrial desconhecida.")


@app.get("/health/live")
def saude():
    return {"status": "vivo"}


@app.post("/etapas/{etapa}")
def processar(etapa: str):
    if etapa not in {"bronze", "silver", "gold", "validar"}:
        raise HTTPException(404, "Etapa desconhecida.")
    if not trava.acquire(blocking=False):
        raise HTTPException(409, "Outra etapa industrial está em execução.")
    try:
        resultado = executar(etapa)
        return {"etapa": etapa, "resultado": resultado}
    finally:
        trava.release()
