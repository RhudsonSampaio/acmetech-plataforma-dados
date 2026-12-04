import math
import random
from datetime import timedelta

from industrial.armazenamento import Lakehouse, publicar_catalogo
from industrial.configuracao import catalogo, identificador, instante

CAMPOS = {
    "temperatura": "temp_c",
    "vibracao": "vibracao_mms",
    "pressao": "pressao_bar",
    "potencia": "consumo_kw",
}


def gerar(config):
    dataset = identificador(config)
    cadastro = catalogo(config)
    telemetria, producao, demanda = [], [], []
    inicio = instante(config["inicio_observacao"])
    for r, m in zip(config["recursos"], cadastro["maquinas"]):
        rng = random.Random(
            f"{config['semente']}:{r['unidade_fabril_id']}:{r['maquina_id']}"
        )
        base = {
            "dataset_id": dataset,
            "maquina_id": r["maquina_id"],
            "sku": r["sku"],
            "unidade_fabril_id": r["unidade_fabril_id"],
            "origem": f"simulador-industrial:{r['unidade_fabril_id']}",
            "versao_esquema": "industrial-1.0.0",
        }
        for dia in range(config["dias_observados"]):
            t0 = inicio + timedelta(days=dia)
            fim = t0 + timedelta(hours=r["horas_programadas"])
            if fim + timedelta(minutes=5) > instante(config["instante_decisao"]):
                raise ValueError("Produção não disponível no instante de decisão.")
            quantidade = math.floor(
                r["horas_programadas"]
                * r["produtividade_unid_h"]
                * r["eficiencia"]
                * rng.uniform(0.96, 1)
            )
            producao.append(
                {
                    **base,
                    "registro_id": identificador(
                        [dataset, r["maquina_id"], dia, "producao"]
                    ),
                    "periodo_inicio": t0.isoformat(),
                    "periodo_fim": fim.isoformat(),
                    "horas_operacao": r["horas_programadas"],
                    "quantidade_produzida": quantidade,
                    "eficiencia_realizada": quantidade
                    / (r["horas_programadas"] * r["produtividade_unid_h"]),
                    "disponivel_em": (fim + timedelta(minutes=5)).isoformat(),
                }
            )
            n = round(r["horas_programadas"] * 60 / config["intervalo_minutos"])
            for k in range(n + 1):
                if k not in {0, n} and rng.random() < config["taxa_lacunas"]:
                    continue
                t = t0 + timedelta(minutes=k * config["intervalo_minutos"])
                reg = {
                    **base,
                    "evento_id": identificador(
                        [dataset, r["maquina_id"], t.isoformat()]
                    ),
                    "timestamp_evento": t.isoformat(),
                    "disponivel_em": (t + timedelta(minutes=2)).isoformat(),
                }
                for s in m["sensores"]:
                    reg[CAMPOS[s["tipo"]]] = round(
                        s["min_valido"]
                        + (s["max_valido"] - s["min_valido"]) * rng.uniform(0.45, 0.65),
                        4,
                    )
                if rng.random() < config["taxa_anomalias"]:
                    s = rng.choice(m["sensores"])
                    reg[CAMPOS[s["tipo"]]] = s["max_valido"] * 1.5 + 1
                telemetria.append(
                    {**reg, "registro_id": identificador([reg["evento_id"], 0])}
                )
                if rng.random() < config["taxa_duplicatas"]:
                    telemetria.append(
                        {**reg, "registro_id": identificador([reg["evento_id"], 1])}
                    )
        total = math.floor(
            r["horas_programadas"]
            * r["eficiencia"]
            * r["produtividade_unid_h"]
            * r["ocupacao_regular"]
            * (1 + 0.04 * math.sin(inicio.timetuple().tm_yday))
        )
        cativa = math.floor(total * r["fracao_cativa_regular"])
        demanda.append(
            {
                **base,
                "registro_id": identificador([dataset, r["maquina_id"], "demanda"]),
                "horizonte_inicio": config["horizonte_inicio"],
                "horizonte_fim": config["horizonte_fim"],
                "demanda_regular_un": total,
                "compromisso_acme_un": cativa,
                "demanda_concorrencial_un": total - cativa,
                "cliente_cativo_id": "CLI-00000",
                "origem_demanda": "regular-fora-carteira-v1",
                "carteira_excluida": True,
                "disponivel_em": config["demanda_disponivel_em"],
            }
        )
    return {"telemetria": telemetria, "producao": producao, "demanda": demanda}


def bronze(config):
    lake = Lakehouse()
    tabelas = gerar(config)
    publicar_catalogo(catalogo(config))
    dataset = identificador(config)
    prefixo = f"bronze/industrial/v1/dataset={dataset}/"
    arquivos = []
    for nome, linhas in tabelas.items():
        arquivos.append(lake.parquet(f"{prefixo}{nome}/dados.parquet", linhas))
    lake.json(prefixo + "configuracao.json", config)
    manifesto = {
        "dataset_id": dataset,
        "versao": "industrial-1.0.0",
        "arquivos": arquivos,
        "semente": config["semente"],
        "hipotese_sintetica": True,
        "prefixo": prefixo,
    }
    lake.json(prefixo + "manifesto.json", manifesto)
    return manifesto
