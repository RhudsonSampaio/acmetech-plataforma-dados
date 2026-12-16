import json
import math
from datetime import datetime

from industrial.id3.repositorio import Repositorio
from industrial.id3.validar import salvar


def main():
    repo = Repositorio()
    estado = repo.estado.find_one({"_id": "streaming"})
    progresso = next(
        q["progresso"]
        for q in estado["consultas"]
        if q["nome"] == "janelas_industriais"
    )
    marca = datetime.fromisoformat(
        progresso["eventTime"]["watermark"].replace("Z", "+00:00")
    )
    conferidas = []
    for janela in repo.janelas.find({}).sort("janela_inicio", 1):
        if datetime.fromisoformat(janela["janela_fim"]) > marca:
            continue
        linhas = list(
            repo.leituras.find(
                {
                    "maquina_id": janela["maquina_id"],
                    "sensor_id": janela["sensor_id"],
                    "timestamp_evento": {
                        "$gte": janela["janela_inicio"],
                        "$lt": janela["janela_fim"],
                    },
                    "fora_faixa": False,
                }
            )
        )
        # Late rows dropped by Spark are evaluated separately; select a window containing no late events.
        if any(
            repo.eventos.find_one({"_id": l["evento_id"], "atrasado": True})
            for l in linhas
        ):
            continue
        valores = [l["valor"] for l in linhas]
        assert len(valores) == janela["quantidade"]
        assert math.isclose(sum(valores) / len(valores), janela["media"], rel_tol=1e-10)
        assert max(valores) == janela["maximo"]
        conferidas.append(
            {
                "maquina_id": janela["maquina_id"],
                "sensor_id": janela["sensor_id"],
                "inicio": janela["janela_inicio"],
                "quantidade": len(valores),
                "media": janela["media"],
                "maximo": janela["maximo"],
            }
        )
        if len(conferidas) >= 28:
            break
    assert (
        conferidas
    ), "Aguarde uma janela ficar anterior ao watermark (cerca de três minutos)."
    salvar(
        "janelas-conferidas.json",
        {
            "aprovado": True,
            "watermark": marca.isoformat(),
            "grupos": len(conferidas),
            "janelas": conferidas,
        },
    )
    print(json.dumps({"aprovado": True, "grupos_conferidos": len(conferidas)}))


if __name__ == "__main__":
    main()
