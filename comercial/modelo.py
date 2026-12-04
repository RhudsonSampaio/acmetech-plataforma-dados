import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

CATEGORICAS = ["sku", "segmento"]
NUMERICAS = ["preco_relativo", "historico_aceite"]
ATRIBUTOS = ["sku", "quantidade", "preco_relativo", "segmento", "historico_aceite"]


def validar_atributos(dados, incluir_key_account=False):
    colunas = ATRIBUTOS + (["key_account"] if incluir_key_account else [])
    faltantes = set(colunas) - set(dados.columns)
    if faltantes:
        raise ValueError(f"Atributos ausentes: {sorted(faltantes)}")
    if dados.empty:
        raise ValueError("É necessária pelo menos uma cotação.")
    x = dados[colunas].copy()
    if not x["sku"].isin(["SKU-100", "SKU-200", "SKU-300"]).all():
        raise ValueError("SKU desconhecido.")
    if not x["segmento"].map(lambda v: isinstance(v, str) and bool(v.strip())).all():
        raise ValueError("Segmento deve ser um texto não vazio.")
    for coluna in ["quantidade", "preco_relativo", "historico_aceite"]:
        x[coluna] = pd.to_numeric(x[coluna], errors="raise")
    for coluna in ["quantidade", "preco_relativo"]:
        if not (np.isfinite(x[coluna]) & (x[coluna] > 0)).all():
            raise ValueError(f"{coluna} deve ser finito e positivo.")
    if not (x["quantidade"] == np.floor(x["quantidade"])).all():
        raise ValueError("Quantidade deve ser inteira.")
    historico = x["historico_aceite"].dropna()
    if not (np.isfinite(historico) & historico.between(0, 1)).all():
        raise ValueError("Histórico deve estar entre zero e um, ou ausente para cliente novo.")
    if incluir_key_account:
        if not x["key_account"].isin([False, True, 0, 1]).all():
            raise ValueError("Indicador de Key Account deve ser booleano.")
        x["key_account"] = x["key_account"].astype(int)
    return x


def construir_pipeline(config, incluir_key_account=False):
    numericas = NUMERICAS + (["key_account"] if incluir_key_account else [])
    preprocessing = ColumnTransformer([
        ("categoricas", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAS),
        ("quantidade", Pipeline([
            ("log", FunctionTransformer(np.log1p, feature_names_out="one-to-one")),
            ("escala", StandardScaler()),
        ]), ["quantidade"]),
        ("numericas", Pipeline([
            ("imputacao", SimpleImputer(strategy="median", add_indicator=True)),
            ("escala", StandardScaler()),
        ]), numericas),
    ], remainder="drop")
    parametros = config["modelo"]
    return Pipeline([
        ("preprocessing", preprocessing),
        ("regressao", LogisticRegression(
            C=parametros["C"], max_iter=parametros["max_iter"], tol=parametros["tol"],
            solver="lbfgs", random_state=config["semente"],
        )),
    ])


def prever_probabilidade(pipeline, dados):
    incluir_key = "key_account" in pipeline.feature_names_in_
    x = validar_atributos(dados, incluir_key)
    classes = pipeline.named_steps["regressao"].classes_
    probabilidade = pipeline.predict_proba(x)[:, list(classes).index(1)]
    if not (np.isfinite(probabilidade) & (probabilidade >= 0) & (probabilidade <= 1)).all():
        raise ValueError("O modelo não produziu probabilidades válidas.")
    return probabilidade


def verificar_monotonicidade(pipeline, amostra, config):
    x = amostra.head(1000).copy()
    pr = config["preco_relativo"]
    grade = np.linspace(pr["minimo"], pr["maximo"], 11)
    probabilidades = []
    for preco in grade:
        probabilidades.append(prever_probabilidade(pipeline, x.assign(preco_relativo=preco)))
    nomes = list(pipeline.named_steps["preprocessing"].get_feature_names_out())
    coeficiente = float(pipeline.named_steps["regressao"].coef_[0, nomes.index("numericas__preco_relativo")])
    violacoes = int((np.diff(probabilidades, axis=0) > 1e-12).sum())
    return {
        "coeficiente_preco_padronizado": coeficiente, "contextos": len(x),
        "precos_relativos": grade.tolist(), "violacoes": violacoes,
        "relacao_inversa": coeficiente < 0 and violacoes == 0,
    }


def carregar_pipeline(pasta):
    pasta = Path(pasta)
    metadata = json.loads((pasta / "metadados.json").read_text())
    modelo = pasta / "pipeline.joblib"
    if hashlib.sha256(modelo.read_bytes()).hexdigest() != metadata["modelo_sha256"]:
        raise ValueError("Hash do pipeline divergente dos metadados.")
    return joblib.load(modelo)
