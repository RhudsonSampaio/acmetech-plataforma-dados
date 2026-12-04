import argparse
import hashlib
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit

from comercial import __version__
from comercial.configuracao import (
    CONFIG_PADRAO, carregar_configuracao, identificador_configuracao,
    limites_temporais, pesos_normalizados, salvar_json,
)
from comercial.historico import calcular_historico
from pipelines.popular_catalogo import MAQUINAS, CUSTOS_SKU


def gerar_clientes(config):
    rng = np.random.default_rng(np.random.SeedSequence([config["semente"], 0]))
    n = config["clientes"]
    segmentos = config["segmentos"]
    indices = rng.choice(len(segmentos), n, p=pesos_normalizados([s["peso"] for s in segmentos]))
    indices[0] = next(i for i, s in enumerate(segmentos) if s["nome"] == config["key_account"]["segmento"])
    clientes = pd.DataFrame({
        "cliente_id": [f"CLI-{i:05d}" for i in range(n)],
        "nome": [config["key_account"]["nome"]] + [f"Industria Ficticia {i:05d}" for i in range(1, n)],
        "segmento": [segmentos[i]["nome"] for i in indices],
        "key_account": np.arange(n) == 0,
    })
    h = config["heterogeneidade"]
    latentes = {
        "frequencia": rng.lognormal(0, h["desvio_log_frequencia"], n),
        "quantidade": rng.lognormal(0, h["desvio_log_quantidade_cliente"], n),
        "efeito": rng.normal(0, h["desvio_efeito_cliente"], n),
        "sensibilidade": rng.lognormal(0, h["desvio_log_sensibilidade_preco"], n),
        "segmento": indices,
    }
    latentes["quantidade"][0] = 1.0
    latentes["efeito"][0] = 0.0
    latentes["sensibilidade"][0] = 1.0
    return clientes, latentes


def gerar_instancia(config, clientes, latentes, instancia, quantidade):
    rng = np.random.default_rng(np.random.SeedSequence([config["semente"], 1, instancia]))
    inicio, fim = limites_temporais(config)
    pesos = latentes["frequencia"].copy()
    fracao = config["key_account"]["fracao_cotacoes"]
    pesos[0] = 0
    pesos = pesos_normalizados(pesos) * (1 - fracao)
    pesos[0] = fracao
    cliente = rng.choice(len(clientes), quantidade, p=pesos)
    mes = np.arange(config["meses"])
    peso_mes = 1 + config["sazonalidade_frequencia"] * np.sin(2 * np.pi * mes / 12)
    meses = rng.choice(mes, quantidade, p=pesos_normalizados(peso_mes))
    inicios_mes = pd.date_range(inicio, periods=config["meses"] + 1, freq="MS")
    duracoes = np.diff(inicios_mes.asi8) // 1_000_000_000
    segundos = (rng.random(quantidade) * duracoes[meses]).astype(np.int64)
    datas = pd.to_datetime(inicios_mes.asi8[meses] + segundos * 1_000_000_000, utc=True)
    produtos = list(config["produtos"])
    sku_idx = rng.choice(len(produtos), quantidade, p=pesos_normalizados([config["produtos"][s]["peso"] for s in produtos]))
    sku = np.array(produtos)[sku_idx]
    unidades = np.empty(quantidade, dtype=object)
    for produto in produtos:
        mask = sku == produto
        elegiveis = [f for f, skus in config["elegibilidade"].items() if produto in skus]
        unidades[mask] = rng.choice(elegiveis, int(mask.sum()))
    key = cliente == 0
    segmento_idx = latentes["segmento"][cliente]
    fator_segmento = np.array([s["fator_quantidade"] for s in config["segmentos"]])[segmento_idx]
    q = config["quantidade"]
    quantidades = np.rint(
        q["mediana"] * latentes["quantidade"][cliente] * fator_segmento
        * np.where(key, config["key_account"]["fator_quantidade"], 1.0)
        * (1 + 0.15 * np.sin(2 * np.pi * meses / 12))
        * rng.lognormal(0, q["desvio_log"], quantidade)
    ).clip(q["minimo"], q["maximo"]).astype(np.int64)
    mercado = config["mercado"]
    referencia = np.array([config["produtos"][s]["referencia_brl"] for s in sku])
    referencia *= np.exp(mercado["tendencia_anual"] * meses / 12)
    referencia *= (1 + mercado["sazonalidade"] * np.sin(2 * np.pi * meses / 12))
    referencia *= rng.lognormal(0, mercado["desvio_log"], quantidade)
    referencia = np.round(referencia, 2)
    pr = config["preco_relativo"]
    relativo = rng.normal(pr["media"], pr["desvio"], quantidade).clip(pr["minimo"], pr["maximo"])
    preco = np.round(referencia * relativo, 2)
    relativo = preco / referencia
    a = config["aceite"]
    z = (
        a["intercepto"] + a["coeficiente_preco"] * latentes["sensibilidade"][cliente] * (relativo - 1)
        + a["coeficiente_log_quantidade"] * np.log1p(quantidades / q["mediana"])
        + np.array([s["efeito_aceite"] for s in config["segmentos"]])[segmento_idx]
        + np.array([config["produtos"][s]["efeito_aceite"] for s in sku])
        + latentes["efeito"][cliente] + key * config["key_account"]["efeito_aceite"]
        + a["sazonalidade"] * np.sin(2 * np.pi * meses / 12)
        + rng.normal(0, a["desvio_ruido"], quantidade)
    )
    aceite = rng.binomial(1, expit(z))
    prazo = config["prazo_desfecho_dias"]
    desfechos = datas + pd.to_timedelta(rng.integers(prazo["minimo"], prazo["maximo"] + 1, quantidade), unit="D")
    dados = pd.DataFrame({
        "cotacao_id": [f"I{instancia:04d}-C{i:06d}" for i in range(quantidade)],
        "instancia_id": instancia, "cliente_id": clientes["cliente_id"].to_numpy()[cliente],
        "segmento": clientes["segmento"].to_numpy()[cliente], "key_account": key,
        "sku": sku, "unidade_fabril_id": unidades,
        "data_cotacao": datas, "data_desfecho": desfechos,
        "quantidade": quantidades, "preco_referencia": referencia,
        "preco_unitario": preco, "preco_relativo": relativo,
        "aceite": pd.array(aceite, dtype="Int64"),
        "capacidade_fabril_validada": False,
    }).sort_values(["data_cotacao", "cotacao_id"], kind="stable").reset_index(drop=True)
    dados.loc[dados["data_desfecho"] >= fim, "aceite"] = pd.NA
    return calcular_historico(dados)


def resumir_instancia(dados, config):
    observadas = dados.loc[dados["aceite"].notna()]
    receita = observadas["quantidade"] * observadas["preco_unitario"] * observadas["aceite"].astype(int)
    total = float(receita.sum())
    capacidade = config["referencia_matriz"]
    taxas = {m["maquina_id"]: m["capacidade_unid_hora"] for m in MAQUINAS}
    limites = {
        s["sku"]: taxas[s["maquina_id"]] * capacidade["horas_mes"] * capacidade["eficiencia"]
        * (1 - capacidade["fracao_reservada_regular"]) for s in CUSTOS_SKU
    }
    matriz = observadas.loc[observadas["unidade_fabril_id"] == "MATRIZ"].copy()
    matriz["mes"] = matriz["data_cotacao"].dt.strftime("%Y-%m")
    matriz["unidades_aceitas"] = matriz["quantidade"] * matriz["aceite"].astype(int)
    cargas = matriz.groupby(["mes", "sku"])["unidades_aceitas"].sum()
    razoes = [float(carga / limites[sku]) for (_, sku), carga in cargas.items()]
    return {
        "instancia_id": int(dados["instancia_id"].iloc[0]), "cotacoes": len(dados),
        "clientes_ativos": int(dados["cliente_id"].nunique()), "desfechos_pendentes": int(dados["aceite"].isna().sum()),
        "taxa_aceite_observada": float(observadas["aceite"].mean()),
        "participacao_receita_acme": float(receita.loc[observadas["key_account"]].sum() / total) if total else None,
        "referencia_matriz_maior_utilizacao_mensal": max(razoes, default=0),
        "referencia_matriz_meses_sku_acima_limite": sum(r > 1 for r in razoes),
        "capacidade_filiais": "nao_validada", "capacidade_matriz": "referencia_sintetica_nao_validada",
    }


def gerar_base(config, perfil, saida):
    if perfil not in config["perfis"]:
        raise ValueError("Perfil inexistente.")
    saida = Path(saida)
    saida.mkdir(parents=True, exist_ok=False)
    inicio_execucao = time.perf_counter()
    clientes, latentes = gerar_clientes(config)
    clientes.to_parquet(saida / "clientes.parquet", index=False)
    salvar_json(saida / "configuracao.json", config)
    total = config["perfis"][perfil]
    tamanho = config["cotacoes_por_instancia"]
    arquivos, resumos = [], []
    for instancia in range(math.ceil(total / tamanho)):
        dados = gerar_instancia(config, clientes, latentes, instancia, min(tamanho, total - instancia * tamanho))
        nome = f"cotacoes-{instancia:04d}.parquet"
        dados.to_parquet(saida / nome, index=False, compression="zstd")
        arquivos.append({"arquivo": nome, "linhas": len(dados), "sha256": hashlib.sha256((saida / nome).read_bytes()).hexdigest()})
        resumos.append(resumir_instancia(dados, config))
    manifesto = {
        "versao_gerador": __version__, "config_sha256": identificador_configuracao(config),
        "perfil": perfil, "linhas": total, "clientes_cadastrados": len(clientes),
        "instancias_independentes": len(arquivos), "arquivos": arquivos, "resumos": resumos,
        "sem_validacao_capacidade_filiais": True,
        "duracao_segundos": time.perf_counter() - inicio_execucao,
    }
    salvar_json(saida / "manifesto.json", manifesto)
    return manifesto


def main():
    parser = argparse.ArgumentParser(description="Gera cotações comerciais sintéticas em instâncias independentes.")
    parser.add_argument("--config", type=Path, default=CONFIG_PADRAO)
    parser.add_argument("--perfil", choices=["desenvolvimento", "experimental", "escalabilidade"], default="desenvolvimento")
    parser.add_argument("--saida", type=Path, required=True)
    args = parser.parse_args()
    manifesto = gerar_base(carregar_configuracao(args.config), args.perfil, args.saida)
    print(f"[comercial] {manifesto['linhas']} cotações; {manifesto['instancias_independentes']} instâncias; {manifesto['duracao_segundos']:.2f}s")


if __name__ == "__main__":
    main()
