import fcntl
import json
import math
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.parse import urlencode, quote

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator

from industrial.armazenamento import Lakehouse
from industrial.configuracao import carregar as industrial, identificador, instante
from industrial.economia import calcular_recurso
from industrial.id3.configuracao import carregar
from industrial.id3.repositorio import agora

FONTE = "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"


class Cotacao(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    cotacaoCompra: float = Field(gt=0)
    cotacaoVenda: float = Field(gt=0)
    dataHoraCotacao: str

    @field_validator("cotacaoCompra", "cotacaoVenda", mode="before")
    @classmethod
    def numero(cls, valor):
        if isinstance(valor, bool) or not isinstance(valor, (float, int)):
            raise ValueError("Cotação exige número finito.")
        return valor

    def publicada(self):
        valor = datetime.fromisoformat(self.dataHoraCotacao)
        return (
            valor.replace(tzinfo=ZoneInfo("America/Sao_Paulo"))
            if valor.tzinfo is None
            else valor
        )


class ClientePTAX:
    def __init__(self, pasta=None, cliente=None, dormir=time.sleep):
        self.config = carregar()
        self.pasta = Path(pasta or self.config["estado"] / "ptax")
        self.pasta.mkdir(parents=True, exist_ok=True)
        self.cliente = cliente or httpx.Client(
            timeout=self.config["timeout_api_segundos"]
        )
        self.dormir = dormir

    def limitar(self):
        with (self.pasta / "limite.lock").open("a+") as arquivo:
            fcntl.flock(arquivo, fcntl.LOCK_EX)
            arquivo.seek(0)
            anterior = float(arquivo.read() or 0)
            self.dormir(
                max(0, self.config["intervalo_api_segundos"] - (time.time() - anterior))
            )
            arquivo.seek(0)
            arquivo.truncate()
            arquivo.write(str(time.time()))

    def cache(self, corte):
        valores = []
        for arquivo in self.pasta.glob("cotacao-*.json"):
            try:
                dado = json.loads(arquivo.read_text())
                cotacao = Cotacao.model_validate(dado["resposta_validada"])
                if (
                    cotacao.publicada() <= corte
                    and dado["fonte"] == FONTE
                    and dado["brl_usd"] == cotacao.cotacaoVenda
                ):
                    valores.append(dado)
            except (ValueError, KeyError, TypeError):
                continue
        return max(valores, key=lambda d: d["publicada_em"]) if valores else None

    def consultar(self, corte, falha=False):
        consulta = agora().isoformat()
        erros = []
        local = corte.astimezone(ZoneInfo("America/Sao_Paulo"))
        parametros = {
            "@dataInicial": (
                local - timedelta(days=self.config["busca_cambio_dias"])
            ).strftime("'%m-%d-%Y'"),
            "@dataFinalCotacao": local.strftime("'%m-%d-%Y'"),
            "$format": "json",
            "$orderby": "dataHoraCotacao desc",
        }
        endpoint = "CotacaoDolarPeriodo(dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)"
        tentativas = 0
        for tentativa in range(self.config["tentativas_api"]):
            tentativas += 1
            try:
                if falha:
                    raise httpx.ConnectError(
                        "Indisponibilidade controlada somente no cliente PTAX."
                    )
                self.limitar()
                consulta_odata = urlencode(parametros, quote_via=quote, safe="@'$,():")
                resposta = self.cliente.get(FONTE + endpoint + "?" + consulta_odata)
                resposta.raise_for_status()
                corpo = resposta.json()
                if not isinstance(corpo, dict) or not isinstance(
                    corpo.get("value"), list
                ):
                    raise ValueError("Schema PTAX: value deve ser lista.")
                cotacoes = [Cotacao.model_validate(l) for l in corpo["value"]]
                elegiveis = [c for c in cotacoes if c.publicada() <= corte]
                if not elegiveis:
                    raise ValueError(
                        "Nenhuma cotação publicada até o corte no intervalo consultado."
                    )
                cotacao = max(elegiveis, key=lambda c: c.publicada())
                dado = {
                    "fonte": FONTE,
                    "endpoint": endpoint,
                    "moeda": "USD/BRL",
                    "tipo": "venda_fechamento",
                    "brl_usd": cotacao.cotacaoVenda,
                    "data_referencia": cotacao.publicada().date().isoformat(),
                    "publicada_em": cotacao.publicada()
                    .astimezone(timezone.utc)
                    .isoformat(),
                    "consultada_em": consulta,
                    "resposta_validada": cotacao.model_dump(),
                    "instante_decisao": corte.isoformat(),
                    "situacao": "atualizado_api",
                    "tentativas": tentativas,
                    "consulta_real": True,
                    "falha_controlada": False,
                }
                arquivo = (
                    self.pasta
                    / f"cotacao-{cotacao.publicada():%Y-%m-%d}-{identificador(cotacao.model_dump())[:12]}.json"
                )
                if not arquivo.exists():
                    temporario = arquivo.with_suffix(".tmp")
                    temporario.write_text(json.dumps(dado, indent=2))
                    temporario.replace(arquivo)
                return dado
            except (httpx.HTTPError, ValueError) as erro:
                erros.append(type(erro).__name__ + ": " + str(erro))
                transitorio = isinstance(
                    erro, (httpx.TimeoutException, httpx.NetworkError)
                ) or (
                    isinstance(erro, httpx.HTTPStatusError)
                    and (
                        erro.response.status_code == 429
                        or erro.response.status_code >= 500
                    )
                )
                if not transitorio or tentativa + 1 == self.config["tentativas_api"]:
                    break
                espera = 2**tentativa
                if isinstance(
                    erro, httpx.HTTPStatusError
                ) and erro.response.headers.get("Retry-After"):
                    texto = erro.response.headers["Retry-After"]
                    try:
                        espera = max(espera, float(texto))
                    except ValueError:
                        espera = max(
                            espera,
                            (parsedate_to_datetime(texto) - agora()).total_seconds(),
                        )
                    if espera > 30:
                        break
                self.dormir(espera)
        cache = self.cache(corte)
        return {
            **(cache or {}),
            "situacao": "cache_fallback" if cache else "indisponivel",
            "consultada_em": consulta,
            "instante_decisao": corte.isoformat(),
            "tentativas": tentativas,
            "consulta_real": not falha,
            "falha_controlada": falha,
            "erros": erros,
            "origem_valor": "cache_persistente" if cache else "sem_valor",
        }


def enriquecer(cotacao, lake=None):
    if cotacao["situacao"] == "indisponivel":
        return {"situacao": "indisponivel", "cotacao": cotacao}
    lake = lake or Lakehouse()
    atual = json.loads(lake.ler("gold/industrial/v1/atual.json"))
    manifesto = json.loads(lake.ler(atual["manifesto"]))
    origem = next(a for a in manifesto["arquivos"] if a["tabela"] == "custos")
    custos = lake.tabela(origem["prefixo"]).to_dict(orient="records")
    config = manifesto["configuracao"]
    if instante(cotacao["publicada_em"]) > instante(config["instante_decisao"]):
        raise ValueError("Cotação posterior à decisão industrial.")
    nova_config = {**config, "cambio_cenario_brl_usd": cotacao["brl_usd"]}
    recursos = {r["maquina_id"]: r for r in config["recursos"]}
    linhas = []
    for custo in custos:
        novo, _ = calcular_recurso(
            recursos[custo["maquina_id"]], None, None, nova_config
        )
        delta = novo["material_brl_un"] - custo["material_brl_un"]
        linha = {
            k: custo[k]
            for k in ["maquina_id", "unidade_fabril_id", "sku", "dataset_id"]
        }
        linha.update(
            material_anterior_brl_un=custo["material_brl_un"],
            material_ptax_brl_un=novo["material_brl_un"],
            diferenca_material_brl_un=delta,
            cambio_anterior=config["cambio_cenario_brl_usd"],
            cambio_ptax=cotacao["brl_usd"],
            instante_decisao=config["instante_decisao"],
        )
        for campo in ["cpv_brl_un", "incremental_brl_un"]:
            valor = custo.get(campo)
            linha[campo] = (
                float(valor) + delta
                if valor is not None and math.isfinite(float(valor))
                else None
            )
        linhas.append(linha)
    versao = identificador([atual, cotacao["resposta_validada"]])
    prefixo = f"gold/industrial/enriquecimento-ptax/v1/versao={versao}/"
    objeto = lake.parquet(prefixo + "custos.parquet", linhas)
    dado = {
        "versao_complementar": versao,
        "versao_contrato": "enriquecimento-ptax-1.0.0",
        "sem_alterar_gold_v1": True,
        "natureza": "recalculo_retrospectivo; não disponível historicamente para OS",
        "fonte_gold": atual["manifesto"],
        "fonte_gold_sha256": identificador(manifesto),
        "publicado_em": agora().isoformat(),
        "cotacao": cotacao,
        "arquivo": objeto,
        "custos": linhas,
    }
    destino = prefixo + "manifesto.json"
    if not lake.existe(destino):
        lake.json(destino, dado)
    else:
        dado = json.loads(lake.ler(destino))
    return {**dado, "manifesto": destino}
