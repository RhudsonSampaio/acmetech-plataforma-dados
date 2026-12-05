import hashlib
import io
import json
import os
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

from industrial.armazenamento import Lakehouse
from industrial.configuracao import instante
from industrial.contratos import ContratoGold
from otimizacao.modelagem import DadosIndisponiveis

RAIZ = Path(__file__).resolve().parents[1]


def configuracao():
    return json.loads((RAIZ / "configs/otimizacao-v1.json").read_text())


def serializar(dados):
    return json.dumps(
        dados, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False
    ).encode()


def identificador(dados):
    return hashlib.sha256(serializar(dados)).hexdigest()


def ler_snapshot(pasta):
    pasta = Path(pasta)
    corpo = (pasta / "entradas.json").read_bytes()
    if (
        hashlib.sha256(corpo).hexdigest()
        != (pasta / "entradas.sha256").read_text().strip()
    ):
        raise DadosIndisponiveis("Hash das entradas congeladas divergente.")
    return json.loads(corpo)


def congelar(pasta, preditor, config, lake=None):
    pasta = Path(pasta)
    if (pasta / "entradas.json").exists():
        snapshot = ler_snapshot(pasta)
        if snapshot["configuracao"] != config:
            raise DadosIndisponiveis(
                "Diretório já contém outra configuração; use uma saída nova."
            )
        return snapshot
    lake = lake or Lakehouse()
    corpo = lake.ler(config["manifesto_gold"])
    manifesto = json.loads(corpo)
    corte = instante(manifesto["instante_decisao"])
    if instante(manifesto["publicado_em"]) > corte:
        raise DadosIndisponiveis("Publicação Gold posterior ao corte decisório.")
    validacao = json.loads(
        lake.ler(config["manifesto_gold"].replace("manifesto.json", "validacao.json"))
    )
    if (
        not validacao["contratos_validos"]
        or validacao["dataset_id"] != manifesto["dataset_id"]
    ):
        raise DadosIndisponiveis("Gold não validada.")
    tabelas = {}
    for arquivo in manifesto["arquivos"]:
        partes = []
        for objeto in arquivo["objetos"]:
            parquet = lake.ler(objeto["chave"])
            if hashlib.sha256(parquet).hexdigest() != objeto["sha256"]:
                raise DadosIndisponiveis("Hash do Parquet Gold divergente.")
            partes.append(pd.read_parquet(io.BytesIO(parquet)))
        tabela = pd.concat(partes, ignore_index=True)
        if len(tabela) != arquivo["linhas"]:
            raise DadosIndisponiveis("Contagem Gold divergente.")
        tabelas[arquivo["tabela"]] = json.loads(
            tabela.to_json(orient="records", double_precision=15)
        )
    ContratoGold.model_validate(tabelas)
    indice_corpo = lake.ler(config["manifesto_comercial"])
    indice = json.loads(indice_corpo)
    comercial = {}
    origens = []
    for a in indice["arquivos"]:
        if a["origem"] not in {"clientes.parquet", "cotacoes-0000.parquet"}:
            continue
        chave = indice["prefixo"] + a["destino"]
        conteudo = lake.ler(chave)
        if hashlib.sha256(conteudo).hexdigest() != a["sha256"]:
            raise DadosIndisponiveis("Base comercial diverge da versão publicada.")
        comercial[a["origem"]] = pd.read_parquet(io.BytesIO(conteudo))
        origens.append({"chave": chave, "sha256": a["sha256"]})
    clientes = comercial["clientes.parquet"]
    cotacoes = comercial["cotacoes-0000.parquet"]
    if not (cotacoes["instancia_id"] == 0).all():
        raise DadosIndisponiveis("Histórico deve pertencer somente à instância 0.")
    conhecidos = cotacoes[
        cotacoes["aceite"].notna() & (cotacoes["data_desfecho"] < pd.Timestamp(corte))
    ]
    historico = conhecidos.groupby("cliente_id").agg(
        historico_aceite=("aceite", "mean"),
        ultimo_desfecho_historico=("data_desfecho", "max"),
    )
    pool = clientes.merge(historico, on="cliente_id", how="left")
    outros = pool[~pool["key_account"]].sample(
        n=config["clientes_contexto"] - 1, random_state=config["semente"]
    )
    pool = pd.concat([pool[pool["key_account"]], outros]).sort_values("cliente_id")
    pool = pool[
        [
            "cliente_id",
            "segmento",
            "key_account",
            "historico_aceite",
            "ultimo_desfecho_historico",
        ]
    ]
    mercado = cotacoes[cotacoes["data_cotacao"] < pd.Timestamp(corte)]
    final_mercado = mercado["data_cotacao"].max()
    mercado = mercado[mercado["data_cotacao"] >= final_mercado - pd.Timedelta(days=30)]
    referencias = {
        sku: float(v)
        for sku, v in mercado.groupby("sku")["preco_referencia"].median().items()
    }
    snapshot = {
        "versao": "entradas-os-1.0.0",
        "configuracao": config,
        "manifesto_chave": config["manifesto_gold"],
        "manifesto_sha256": hashlib.sha256(corpo).hexdigest(),
        "manifesto": manifesto,
        "contratos": tabelas,
        "validacao_gold": validacao,
        "comercial_sha256": hashlib.sha256(indice_corpo).hexdigest(),
        "origens_comerciais": origens,
        "contextos": json.loads(
            pool.to_json(orient="records", date_format="iso", double_precision=15)
        ),
        "referencias": referencias,
        "referencia_disponivel_em": final_mercado.isoformat(),
        "contexto_disponivel_em": max(
            conhecidos["data_desfecho"].max(), final_mercado
        ).isoformat(),
        "modelo_sha256": preditor.metadados["modelo_sha256"],
        "modelo_id": preditor.metadados["modelo_id"],
        "modelo_disponivel_em": config["modelo_disponivel_em"],
        "modelo_commit": config["modelo_commit"],
        "metadados_modelo_sha256": hashlib.sha256(
            (RAIZ / "modelos/aceite-v1/metadados.json").read_bytes()
        ).hexdigest(),
    }
    pasta.mkdir(parents=True, exist_ok=True)
    dados = serializar(snapshot)
    (pasta / "entradas.json").write_bytes(dados)
    (pasta / "entradas.sha256").write_text(hashlib.sha256(dados).hexdigest() + "\n")
    return snapshot


def conferir_inferencia(problema, precos):
    registros = []
    for q, p in zip(problema.carteira.cotacoes, precos, strict=True):
        registro = q.model_dump()
        for campo in [
            "maquina_id",
            "contexto_disponivel_em",
            "referencia_disponivel_em",
            "ultimo_desfecho_historico",
        ]:
            registro.pop(campo)
        registro["preco_candidato"] = float(p)
        registros.append(registro)
    url = os.getenv("URL_INFERENCIA", "http://localhost:8000")
    resposta = httpx.post(
        url + "/v1/inferencias/lote", json={"cotacoes": registros}, timeout=15
    )
    resposta.raise_for_status()
    resultados = resposta.json()
    if len(resultados) != len(registros):
        raise DadosIndisponiveis("Inferência retornou contagem incompatível.")
    for entrada, r in zip(registros, resultados, strict=True):
        if (
            r["modelo_sha256"] != problema.preditor.metadados["modelo_sha256"]
            or r["cotacao_id"] != entrada["cotacao_id"]
        ):
            raise DadosIndisponiveis("Versão ou correlação da inferência incompatível.")
    esperado = problema.probabilidades(np.asarray(precos))
    erro = float(
        np.max(np.abs(esperado - [r["probabilidade_aceite"] for r in resultados]))
    )
    if erro > 1e-12:
        raise DadosIndisponiveis("Inferência e otimização divergem.")
    return {
        "erro_maximo_probabilidade": erro,
        "cotacoes": len(registros),
        "modelo_sha256": problema.preditor.metadados["modelo_sha256"],
    }
