import hashlib
import json
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit

from comercial.modelo import carregar_pipeline, prever_probabilidade


class Preditor:
    def __init__(self, pasta="modelos/aceite-v1"):
        pasta = Path(pasta)
        self.metadados = json.loads((pasta / "metadados.json").read_text())
        for pacote, esperado in self.metadados["dependencias"].items():
            if version(pacote) != esperado:
                raise ValueError(f"Dependência incompatível com aceite-v1: {pacote}.")
        raiz = Path(__file__).resolve().parents[1]
        for nome, esperado in self.metadados["codigo_sha256"].items():
            if (
                hashlib.sha256((raiz / "comercial" / nome).read_bytes()).hexdigest()
                != esperado
            ):
                raise ValueError(f"Código comercial alterado: {nome}.")
        self.pipeline = carregar_pipeline(pasta)
        pre = self.pipeline.named_steps["preprocessing"]
        reg = self.pipeline.named_steps["regressao"]
        if list(reg.classes_) != [0, 1]:
            raise ValueError("Classes do estimador incompatíveis.")
        nomes = list(pre.get_feature_names_out())
        numericas = list(next(t[2] for t in pre.transformers_ if t[0] == "numericas"))
        indice = numericas.index("preco_relativo")
        escala = (
            pre.named_transformers_["numericas"].named_steps["escala"].scale_[indice]
        )
        self.beta_preco = float(
            reg.coef_[0, nomes.index("numericas__preco_relativo")] / escala
        )
        if self.beta_preco >= 0 or not np.isfinite(self.beta_preco):
            raise ValueError("O preço deve ter efeito negativo no modelo preservado.")

    def preparar(self, cotacoes):
        dados = pd.DataFrame([c.atributos() for c in cotacoes])
        dados["preco_relativo"] = 1.0
        interceptos = self.pipeline.decision_function(dados) - self.beta_preco
        inclinacoes = self.beta_preco / np.array([c.preco_referencia for c in cotacoes])
        return np.asarray(interceptos), inclinacoes

    def conferir(self, cotacoes, precos):
        a, b = self.preparar(cotacoes)
        dados = pd.DataFrame([c.atributos() for c in cotacoes])
        dados["preco_relativo"] = precos / np.array(
            [c.preco_referencia for c in cotacoes]
        )
        esperado = prever_probabilidade(self.pipeline, dados)
        erro = float(np.max(np.abs(expit(a + b * precos) - esperado)))
        if erro > 1e-12:
            raise ValueError("Probabilidades analíticas divergem do pipeline.")
        return erro
