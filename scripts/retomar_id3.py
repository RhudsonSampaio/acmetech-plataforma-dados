"""Reinicia somente ID3 e comprova deduplicação lógica com checkpoints preservados."""

import json
import subprocess
import time

COMPOSE = [
    "docker",
    "compose",
    "-f",
    "docker-compose.yml",
    "-f",
    "infra/compose.id3.yaml",
    "--profile",
    "id",
    "--profile",
    "id3",
]


def executar(codigo):
    resultado = subprocess.run(
        COMPOSE + ["exec", "-T", "streaming-id3", "python", "-c", codigo],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(resultado.stdout)


def main():
    antes = executar(
        """
import json
from industrial.id3.repositorio import Repositorio
r=Repositorio()
a=r.alertas.find_one({'publicado':True})
assert a,'Injete uma anomalia antes do ensaio de retomada.'
e=r.eventos.find_one({'_id':a['evento_id']},{'_id':0,'lote_id':0,'entrega_id':0,'sha256':0,'atrasado':0})
print(json.dumps({'evento':e,'alertas':r.alertas.count_documents({'evento_id':a['evento_id']}),
'leituras':r.leituras.count_documents({'evento_id':a['evento_id']}),'consultas':r.estado.find_one({'_id':'streaming'},{'_id':0})}))
"""
    )
    inicio = time.monotonic()
    subprocess.run(COMPOSE + ["restart", "streaming-id3"], check=True)
    for _ in range(90):
        try:
            executar(
                "import json,urllib.request; print(json.dumps(json.load(urllib.request.urlopen('http://localhost:8000/health/live'))))"
            )
            break
        except subprocess.CalledProcessError:
            time.sleep(1)
    else:
        raise RuntimeError("Streaming não retomou em 90 segundos.")
    evento = repr(antes["evento"])
    depois = executar(
        f"""
import json,time
from industrial.id3.repositorio import Repositorio
from industrial.id3.produtor import Produtor
r=Repositorio();p=Produtor();e={evento}
antes=r.entregas.count_documents({{'evento_id':e['evento_id'],'situacao':'duplicado'}})
p.enviar(e);p.confirmar()
for _ in range(90):
 if r.entregas.count_documents({{'evento_id':e['evento_id'],'situacao':'duplicado'}})>antes:break
 time.sleep(1)
else:raise AssertionError('Reentrega não consumida.')
print(json.dumps({{'evento_id':e['evento_id'],'alertas':r.alertas.count_documents({{'evento_id':e['evento_id']}}),
'leituras':r.leituras.count_documents({{'evento_id':e['evento_id']}}),'duplicatas_antes':antes,
'duplicatas_depois':r.entregas.count_documents({{'evento_id':e['evento_id'],'situacao':'duplicado'}}),
'consultas':r.estado.find_one({{'_id':'streaming'}},{{'_id':0}})}}))
"""
    )
    assert (
        antes["alertas"] == depois["alertas"]
        and antes["leituras"] == depois["leituras"]
    )
    ids_antes = {q["nome"]: q["id"] for q in antes["consultas"]["consultas"]}
    ids_depois = {q["nome"]: q["id"] for q in depois["consultas"]["consultas"]}
    assert ids_antes == ids_depois, "IDs de consultas persistentes mudaram."
    with open("docs/entregas/entrega-3/retomada.json", "w") as f:
        json.dump(
            {
                "aprovado": True,
                "tempo_s": time.monotonic() - inicio,
                "antes": antes,
                "depois": depois,
                "ids_checkpoint_preservados": True,
                "garantia": "deduplicação lógica; não exactly-once entre Mongo/S3/Kafka",
            },
            f,
            indent=2,
            ensure_ascii=False,
        )
    print("Retomada e reentrega aprovadas; alertas e leituras sem duplicação lógica.")


if __name__ == "__main__":
    main()
