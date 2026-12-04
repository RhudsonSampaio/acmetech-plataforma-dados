import numpy as np
import pandas as pd


def calcular_historico(cotacoes):
    chaves = ["instancia_id", "cliente_id"]
    resultados = cotacoes.loc[cotacoes["aceite"].notna(), chaves + ["data_desfecho", "aceite"]].copy()
    resultados = resultados.sort_values("data_desfecho", kind="stable")
    grupo = resultados.groupby(chaves, sort=False)
    resultados["historico_observacoes"] = grupo.cumcount() + 1
    resultados["historico_aceites"] = grupo["aceite"].cumsum().astype(int)
    resultados = resultados.drop(columns="aceite")
    consultas = cotacoes[chaves + ["data_cotacao"]].copy()
    consultas["ordem"] = np.arange(len(consultas))
    consultas = consultas.sort_values("data_cotacao", kind="stable")
    if resultados.empty:
        consultas["data_desfecho"] = pd.NaT
        consultas["historico_observacoes"] = 0
        consultas["historico_aceites"] = 0
        unido = consultas
    else:
        unido = pd.merge_asof(
            consultas, resultados, left_on="data_cotacao", right_on="data_desfecho",
            by=chaves, direction="backward", allow_exact_matches=False,
        )
    unido = unido.sort_values("ordem")
    saida = cotacoes.copy()
    for coluna in ["historico_observacoes", "historico_aceites"]:
        saida[coluna] = unido[coluna].fillna(0).to_numpy(dtype=np.int64)
    saida["historico_aceite"] = np.divide(
        saida["historico_aceites"], saida["historico_observacoes"],
        out=np.full(len(saida), np.nan), where=saida["historico_observacoes"].to_numpy() > 0,
    )
    saida["ultimo_desfecho_historico"] = pd.to_datetime(unido["data_desfecho"].to_numpy(), utc=True)
    return saida
