import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from pipelines.popular_catalogo import CUSTOS_SKU

CONFIG_PADRAO = Path(__file__).resolve().parents[1] / "configs/comercial-v1.json"


def carregar_configuracao(caminho=CONFIG_PADRAO):
    config = json.loads(Path(caminho).read_text())
    skus = {item["sku"] for item in CUSTOS_SKU}
    if set(config["produtos"]) != skus:
        raise ValueError("A configuração deve preservar os três SKUs do catálogo.")
    if config["clientes"] < 5 or len(config["segmentos"]) != 5:
        raise ValueError("São necessários pelo menos cinco clientes e cinco segmentos.")
    nomes = [segmento["nome"] for segmento in config["segmentos"]]
    if len(set(nomes)) != 5 or config["key_account"]["segmento"] not in nomes:
        raise ValueError("Segmentos devem ser únicos e incluir o segmento da ACME.")
    if any(not isinstance(v, int) or isinstance(v, bool) or v <= 0 for v in [config["meses"], config["cotacoes_por_instancia"], *config["perfis"].values()]):
        raise ValueError("Horizonte e tamanho da instância devem ser positivos.")
    if not 0 < config["key_account"]["fracao_cotacoes"] < 1:
        raise ValueError("Frequência da ACME deve estar entre zero e um.")
    if set(config["elegibilidade"]) != {"MATRIZ", "FILIAL-01", "FILIAL-02"}:
        raise ValueError("Unidades fabris incompatíveis com a metodologia.")
    esperado = {"MATRIZ": skus, "FILIAL-01": {"SKU-100", "SKU-200"}, "FILIAL-02": {"SKU-200", "SKU-300"}}
    if any(set(config["elegibilidade"][f]) != esperado[f] for f in esperado):
        raise ValueError("Elegibilidade fabril incompatível com a metodologia.")
    for valores in (config["segmentos"], config["produtos"].values()):
        if any(item["peso"] <= 0 for item in valores):
            raise ValueError("Pesos de sorteio devem ser positivos.")
    quantidade = config["quantidade"]
    if not 0 < quantidade["minimo"] <= quantidade["mediana"] <= quantidade["maximo"]:
        raise ValueError("Limites de quantidade inválidos.")
    preco = config["preco_relativo"]
    if not 0 < preco["minimo"] < preco["maximo"] or config["aceite"]["coeficiente_preco"] >= 0:
        raise ValueError("Preços devem ser positivos e sensibilidade ao preço negativa.")
    prazo = config["prazo_desfecho_dias"]
    if not 0 < prazo["minimo"] <= prazo["maximo"]:
        raise ValueError("Prazo de desfecho inválido.")
    inicio, _ = limites_temporais(config)
    if inicio.day != 1 or inicio.hour != 0 or inicio.minute != 0 or inicio.second != 0:
        raise ValueError("O horizonte deve começar no primeiro dia do mês, à meia-noite.")
    if not 0 <= config["sazonalidade_frequencia"] < 1:
        raise ValueError("Sazonalidade de frequência deve estar entre zero e um.")
    referencia = config["referencia_matriz"]
    if referencia["horas_mes"] <= 0 or not 0 < referencia["eficiencia"] <= 1 or not 0 <= referencia["fracao_reservada_regular"] < 1:
        raise ValueError("Referência sintética da matriz inválida.")
    modelo = config["modelo"]
    if not 0 < modelo["fracao_treino"] < modelo["fracao_treino"] + modelo["fracao_validacao"] < 1:
        raise ValueError("Frações temporais inválidas.")
    return config


def identificador_configuracao(config):
    conteudo = json.dumps(config, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(conteudo).hexdigest()


def salvar_json(caminho, dados):
    Path(caminho).write_text(json.dumps(dados, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def pesos_normalizados(valores):
    pesos = np.asarray(valores, dtype=float)
    return pesos / pesos.sum()


def limites_temporais(config):
    inicio = pd.Timestamp(config["inicio"])
    if inicio.tzinfo is None:
        raise ValueError("O início do histórico deve informar fuso horário.")
    return inicio, inicio + pd.DateOffset(months=config["meses"])
