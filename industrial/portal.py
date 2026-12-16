import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi import Request as RequisicaoHTTP

from industrial.armazenamento import Lakehouse

app = FastAPI(title="Portal AcmeTech", docs_url=None, redoc_url=None)
app.mount(
    "/static", StaticFiles(directory=Path(__file__).with_name("static")), name="static"
)


@app.get("/", response_class=HTMLResponse)
def pagina():
    return Path(__file__).with_name("portal.html").read_text(encoding="utf-8")


@app.get("/health/live")
def saude():
    return {"status": "vivo"}


@app.post("/api/precificacao")
def precificar(entrada: dict):
    url = os.getenv("URL_OTIMIZACAO", "http://otimizacao:8000")
    requisicao = Request(
        url + "/v1/recomendacoes",
        data=json.dumps(entrada).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(requisicao, timeout=120) as resposta:
            return json.load(resposta)
    except HTTPError as erro:
        detalhe = json.loads(erro.read()).get("detail", "Recomendação indisponível.")
        raise HTTPException(erro.code, detalhe) from erro
    except (URLError, TimeoutError) as erro:
        raise HTTPException(
            503, "Serviço de otimização indisponível. Execute make subir-os."
        ) from erro


@app.get("/api/indicadores")
def indicadores():
    lake = Lakehouse()
    try:
        atual = json.loads(lake.ler("gold/industrial/v1/atual.json"))
        manifesto = json.loads(lake.ler(atual["manifesto"]))
        validacao = json.loads(
            lake.ler(atual["manifesto"].replace("manifesto.json", "validacao.json"))
        )
        tabelas = {
            a["tabela"]: json.loads(
                lake.tabela(a["prefixo"]).to_json(orient="records", double_precision=15)
            )
            for a in manifesto["arquivos"]
        }
    except Exception as erro:
        raise HTTPException(
            503,
            "Gold indisponível. Execute o pipeline industrial e consulte seus logs.",
        ) from erro
    return {
        "dataset_id": atual["dataset_id"],
        "publicado_em": manifesto["publicado_em"],
        "instante_decisao": manifesto["instante_decisao"],
        "horizonte_inicio": manifesto["horizonte_inicio"],
        "horizonte_fim": manifesto["horizonte_fim"],
        "hipotese_sintetica": True,
        "qualidade": validacao,
        **tabelas,
    }


@app.get("/api/interfaces")
def interfaces():
    return [
        {"nome": nome, "porta": int(os.getenv(variavel, padrao)), "caminho": caminho}
        for nome, variavel, padrao, caminho in [
            ("Swagger", "PORTA_GATEWAY", "8080", "/docs"),
            ("Kafka UI", "PORTA_KAFKA_UI", "8082", "/"),
            ("Mongo Express", "PORTA_MONGO_EXPRESS", "8081", "/"),
            ("SeaweedFS Filer", "PORTA_FILER", "8888", "/"),
            ("SeaweedFS Master", "PORTA_MASTER", "9333", "/"),
            ("Airflow", "PORTA_AIRFLOW", "8084", "/"),
        ]
    ]


@app.api_route("/api/os/{caminho:path}", methods=["GET", "POST"])
async def operacao_os(caminho: str, requisicao: RequisicaoHTTP):
    import asyncio

    corpo = await requisicao.body()
    url = os.getenv("URL_OTIMIZACAO", "http://otimizacao:8000")
    consulta = requisicao.url.query
    alvo = url + "/v1/" + caminho + ("?" + consulta if consulta else "")

    def encaminhar():
        pedido = Request(
            alvo,
            data=corpo if requisicao.method == "POST" else None,
            headers={"Content-Type": "application/json"},
            method=requisicao.method,
        )
        try:
            with urlopen(pedido, timeout=120) as resposta:
                cabecalhos = (
                    {"Content-Disposition": resposta.headers["Content-Disposition"]}
                    if resposta.headers.get("Content-Disposition")
                    else {}
                )
                return Response(
                    resposta.read(),
                    status_code=resposta.status,
                    media_type=resposta.headers.get_content_type(),
                    headers=cabecalhos,
                )
        except HTTPError as erro:
            return Response(
                erro.read(), status_code=erro.code, media_type="application/json"
            )
        except (URLError, TimeoutError) as erro:
            raise HTTPException(
                503, "Serviço de otimização indisponível. Execute make subir-os."
            ) from erro

    return await asyncio.to_thread(encaminhar)


@app.get("/api/monitoramento")
def monitoramento(maquina: str = "", fabrica: str = "", sensor: str = ""):
    from urllib.parse import urlencode

    consulta = urlencode({"maquina": maquina, "fabrica": fabrica, "sensor": sensor})
    url = os.getenv("URL_MONITORAMENTO", "http://streaming-id3:8000")
    try:
        with urlopen(url + "/painel?" + consulta, timeout=8) as resposta:
            return json.load(resposta)
    except (URLError, TimeoutError) as erro:
        raise HTTPException(503, "Monitoramento indisponível. Execute make subir-id3.") from erro
