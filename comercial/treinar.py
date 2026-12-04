import argparse
import hashlib
import json
import platform
import time
import warnings
from importlib.metadata import version
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from threadpoolctl import threadpool_limits

from comercial import __version__
from comercial.configuracao import carregar_configuracao, identificador_configuracao, limites_temporais, salvar_json
from comercial.modelo import construir_pipeline, validar_atributos, prever_probabilidade, verificar_monotonicidade


def separar_temporalmente(dados, config):
    inicio, fim = limites_temporais(config)
    if dados["cotacao_id"].duplicated().any() or not dados["aceite"].dropna().isin([0, 1]).all():
        raise ValueError("Identificadores ou rótulos inválidos.")
    if not ((dados["data_cotacao"] >= inicio) & (dados["data_cotacao"] < fim)).all():
        raise ValueError("Cotação fora do horizonte configurado.")
    if not (dados["data_desfecho"] > dados["data_cotacao"]).all():
        raise ValueError("Desfechos devem ocorrer depois da cotação.")
    anteriores = dados["ultimo_desfecho_historico"].notna()
    if not (dados.loc[anteriores, "ultimo_desfecho_historico"] < dados.loc[anteriores, "data_cotacao"]).all():
        raise ValueError("Histórico contém desfecho não anterior à cotação.")
    datas = dados["data_cotacao"]
    a = datas.quantile(config["modelo"]["fracao_treino"])
    b = datas.quantile(config["modelo"]["fracao_treino"] + config["modelo"]["fracao_validacao"])
    observadas = dados["aceite"].notna()
    treino = dados.loc[(dados["data_cotacao"] < a) & (dados["data_desfecho"] < a) & observadas].copy()
    validacao = dados.loc[(dados["data_cotacao"] >= a) & (dados["data_cotacao"] < b) & (dados["data_desfecho"] < b) & observadas].copy()
    teste = dados.loc[(dados["data_cotacao"] >= b) & (dados["data_desfecho"] < fim) & observadas].copy()
    for nome, parte in [("treino", treino), ("validacao", validacao), ("teste", teste)]:
        if parte.empty or parte["aceite"].nunique() != 2:
            raise ValueError(f"Partição {nome} precisa de ambas as classes e observações suficientes.")
    return {"treino": treino, "validacao": validacao, "teste": teste}, {
        "inicio": inicio.isoformat(), "corte_treino": a.isoformat(), "corte_validacao": b.isoformat(),
        "fim": fim.isoformat(), "excluidas_por_desfecho": len(dados) - len(treino) - len(validacao) - len(teste),
        "linhas": {"treino": len(treino), "validacao": len(validacao), "teste": len(teste)},
        "politica": "70/15/15 por quantis de emissao; purga de desfechos nos cortes; historico prequential",
        "linhas_antes_purga": {
            "treino": int((datas < a).sum()),
            "validacao": int(((datas >= a) & (datas < b)).sum()),
            "teste": int((datas >= b).sum()),
        },
    }


def avaliar(y, probabilidade, bins=10):
    y = np.asarray(y, dtype=int)
    p = np.asarray(probabilidade, dtype=float)
    if len(y) == 0:
        return {"n": 0, "log_loss": None, "brier": None, "roc_auc": None, "ece": None, "calibracao": []}
    indices = np.minimum((p * bins).astype(int), bins - 1)
    calibracao = []
    for i in range(bins):
        mask = indices == i
        if mask.any():
            calibracao.append({
                "bin": i, "limite_inferior": i / bins, "limite_superior": (i + 1) / bins,
                "n": int(mask.sum()), "probabilidade_media": float(p[mask].mean()),
                "frequencia_aceite": float(y[mask].mean()),
            })
    ece = sum(b["n"] * abs(b["probabilidade_media"] - b["frequencia_aceite"]) for b in calibracao) / len(y)
    return {
        "n": len(y), "taxa_aceite": float(y.mean()), "log_loss": float(log_loss(y, p, labels=[0, 1])),
        "brier": float(brier_score_loss(y, p)),
        "roc_auc": float(roc_auc_score(y, p)) if len(np.unique(y)) == 2 else None,
        "ece": float(ece), "calibracao": calibracao,
    }


def avaliar_grupos(dados, probabilidades, config):
    resultados = {}
    for coluna, valores in [("segmento", [s["nome"] for s in config["segmentos"]]), ("key_account", [False, True])]:
        resultados[coluna] = {}
        for valor in valores:
            mask = dados[coluna].to_numpy() == valor
            resultados[coluna][str(valor)] = avaliar(dados.loc[mask, "aceite"], probabilidades[mask], config["modelo"]["bins_calibracao"])
    return resultados


def carregar_dados(pasta):
    pasta = Path(pasta)
    manifesto = json.loads((pasta / "manifesto.json").read_text())
    config = carregar_configuracao(pasta / "configuracao.json")
    if identificador_configuracao(config) != manifesto["config_sha256"]:
        raise ValueError("Configuração divergente do manifesto.")
    blocos = []
    for item in manifesto["arquivos"]:
        arquivo = pasta / item["arquivo"]
        if hashlib.sha256(arquivo.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError(f"Dados alterados: {arquivo.name}")
        bloco = pd.read_parquet(arquivo)
        if len(bloco) != item["linhas"]:
            raise ValueError("Contagem divergente no manifesto.")
        blocos.append(bloco)
    dados = pd.concat(blocos, ignore_index=True).sort_values(["data_cotacao", "cotacao_id"], kind="stable")
    if len(dados) != manifesto["linhas"]:
        raise ValueError("Contagem total divergente do manifesto.")
    if dados["cotacao_id"].duplicated().any():
        raise ValueError("Identificadores duplicados na base comercial.")
    return dados, manifesto


@threadpool_limits.wrap(limits=1)
def treinar(dados, config, saida, manifesto=None):
    saida = Path(saida)
    saida.mkdir(parents=True, exist_ok=False)
    inicio_execucao = time.perf_counter()
    partes, cortes = separar_temporalmente(dados, config)
    y_treino = partes["treino"]["aceite"].to_numpy(dtype=int)
    y_validacao = partes["validacao"]["aceite"].to_numpy(dtype=int)
    baseline = DummyClassifier(strategy="prior").fit(np.zeros((len(y_treino), 1)), y_treino)
    candidatos, pipelines = {}, {}
    for incluir_key in [False, True]:
        nome = "com_key_account" if incluir_key else "sem_key_account"
        pipeline = construir_pipeline(config, incluir_key)
        with warnings.catch_warnings():
            warnings.simplefilter("error", ConvergenceWarning)
            pipeline.fit(validar_atributos(partes["treino"], incluir_key), y_treino)
        p = prever_probabilidade(pipeline, partes["validacao"])
        monotonia = verificar_monotonicidade(pipeline, partes["validacao"], config)
        candidatos[nome] = {"validacao": avaliar(y_validacao, p, config["modelo"]["bins_calibracao"]), "monotonicidade": monotonia}
        pipelines[nome] = pipeline
    elegiveis = [nome for nome in candidatos if candidatos[nome]["monotonicidade"]["relacao_inversa"]]
    if not elegiveis:
        raise ValueError("Nenhum candidato apresentou relação inversa entre preço e aceite.")
    escolhido = "sem_key_account" if "sem_key_account" in elegiveis else elegiveis[0]
    if "com_key_account" in elegiveis:
        ganho = candidatos[escolhido]["validacao"]["log_loss"] - candidatos["com_key_account"]["validacao"]["log_loss"]
        if ganho > config["modelo"]["min_ganho_key_account"]:
            escolhido = "com_key_account"
    pipeline = pipelines[escolhido]
    resultados = {}
    for nome in ["validacao", "teste"]:
        parte = partes[nome]
        y = parte["aceite"].to_numpy(dtype=int)
        p = prever_probabilidade(pipeline, parte)
        p_base = baseline.predict_proba(np.zeros((len(parte), 1)))[:, 1]
        resultados[nome] = {
            "modelo": avaliar(y, p, config["modelo"]["bins_calibracao"]),
            "baseline": avaliar(y, p_base, config["modelo"]["bins_calibracao"]),
            "grupos_modelo": avaliar_grupos(parte, p, config),
            "grupos_baseline": avaliar_grupos(parte, p_base, config),
        }
        if nome == "teste":
            predicoes = parte[["cotacao_id", "instancia_id", "data_cotacao", "segmento", "key_account", "aceite"]].copy()
            predicoes["probabilidade_aceite"] = p
            predicoes["probabilidade_baseline"] = p_base
            predicoes.to_parquet(saida / "predicoes_teste.parquet", index=False)
    monotonia = verificar_monotonicidade(pipeline, partes["teste"], config)
    relatorio = {
        "selecionado": escolhido, "candidatos": candidatos, "particoes": cortes,
        "avaliacao": resultados, "monotonicidade_teste": monotonia,
        "criterio_selecao": "menor log loss na validacao; preferir sem Key Account se ganho <= limiar; exigir monotonia",
    }
    joblib.dump(pipeline, saida / "pipeline.joblib", compress=3)
    sha = hashlib.sha256((saida / "pipeline.joblib").read_bytes()).hexdigest()
    metadata = {
        "modelo_id": f"aceite-{__version__}-{sha[:12]}", "versao_implementacao": __version__, "modelo_sha256": sha,
        "atributos": list(pipeline.feature_names_in_), "python": platform.python_version(),
        "dependencias": {p: version(p) for p in ["scikit-learn", "numpy", "pandas", "scipy", "pyarrow", "joblib", "threadpoolctl"]},
        "codigo_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob("*.py")},
        "configuracao": config, "dataset_config_sha256": (manifesto or {}).get("config_sha256"),
        "dados_sha256": [item["sha256"] for item in (manifesto or {}).get("arquivos", [])],
        "perfil": (manifesto or {}).get("perfil"), "particoes": cortes,
        "duracao_segundos": time.perf_counter() - inicio_execucao,
        "treino": "somente primeira particao; sem refit apos selecao",
    }
    salvar_json(saida / "metadados.json", metadata)
    salvar_json(saida / "metricas.json", relatorio)
    pd.DataFrame(resultados["teste"]["modelo"]["calibracao"]).to_csv(saida / "calibracao_teste.csv", index=False)
    return relatorio, metadata


def main():
    parser = argparse.ArgumentParser(description="Treina e avalia regressão logística com separação temporal.")
    parser.add_argument("--dados", type=Path, required=True)
    parser.add_argument("--saida", type=Path, required=True)
    args = parser.parse_args()
    config = carregar_configuracao(args.dados / "configuracao.json")
    dados, manifesto = carregar_dados(args.dados)
    relatorio, metadata = treinar(dados, config, args.saida, manifesto)
    m = relatorio["avaliacao"]["teste"]["modelo"]
    print(f"[aceite] {metadata['modelo_id']}; {relatorio['selecionado']}; log loss={m['log_loss']:.6f}; Brier={m['brier']:.6f}; AUC={m['roc_auc']:.6f}")


if __name__ == "__main__":
    main()
