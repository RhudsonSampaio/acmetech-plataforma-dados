"""Ensaio limpo com a árvore modificada, projeto e persistência independentes."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

RAIZ = Path(__file__).resolve().parents[1]


def liberar_reserva_temporaria(pasta):
    codigo = """
import hashlib,json,os
from pathlib import Path
arquivos=[]
for p in Path('/temporario').glob('*.dat'):
    antes=p.stat(); digest=hashlib.sha256(p.read_bytes()).hexdigest()
    with p.open('r+b') as f:
        os.ftruncate(f.fileno(),antes.st_size)
    depois=p.stat()
    assert antes.st_size==depois.st_size and digest==hashlib.sha256(p.read_bytes()).hexdigest()
    arquivos.append({'arquivo':p.name,'bytes_logicos':antes.st_size,'sha256':digest,
        'bytes_liberados':(antes.st_blocks-depois.st_blocks)*512})
print(json.dumps({'arquivos':arquivos,'bytes_liberados':sum(a['bytes_liberados'] for a in arquivos),
    'tamanhos_e_conteudos_preservados':True}))
"""
    saida = subprocess.check_output(
        [
            "docker",
            "run",
            "--rm",
            "-v",
            str(pasta) + ":/temporario",
            "--entrypoint",
            "python",
            "acmetech-industrial:entrega-3",
            "-c",
            codigo,
        ],
        text=True,
    )
    return json.loads(saida)


def main():
    if shutil.disk_usage(RAIZ).free < 18 * 1024**3:
        raise RuntimeError(
            "O ensaio isolado requer inicialmente 18 GiB livres em /home; nenhum volume foi removido."
        )
    nome = "acmetech-id3-limpo-" + time.strftime("%Y%m%d-%H%M%S")
    destino = RAIZ / "artefatos" / "entrega-3" / nome
    fonte = destino / "fonte"
    fonte.mkdir(parents=True)
    arquivos = (
        subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=RAIZ,
        )
        .decode()
        .split("\0")
    )
    hashes = {}
    for relativo in arquivos:
        if not relativo or relativo == ".env" or relativo.startswith("artefatos/"):
            continue
        origem = RAIZ / relativo
        if not origem.is_file():
            continue
        alvo = fonte / relativo
        alvo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origem, alvo)
        hashes[relativo] = hashlib.sha256(alvo.read_bytes()).hexdigest()
    shutil.copy2(fonte / ".env.example", fonte / ".env")
    persistencia = destino / "persistencia"
    for pasta in ["mongo", "seaweed", "kafka", "postgres", "airflow"]:
        (persistencia / pasta).mkdir(parents=True)
    # Apache Kafka runs as UID 1000; Airflow as 50000. The temporary directories are new.
    (persistencia / "kafka").chmod(0o777)
    (persistencia / "airflow").chmod(0o777)
    portas = {
        "PORTA_MONGO": "37017",
        "PORTA_S3": "28333",
        "PORTA_FILER": "28888",
        "PORTA_MASTER": "29333",
        "PORTA_KAFKA": "29092",
        "PORTA_KAFKA_UI": "28082",
        "PORTA_MONGO_EXPRESS": "28081",
        "PORTA_PORTAL": "28083",
        "PORTA_AIRFLOW": "28084",
    }
    ambiente = {**os.environ, **portas}
    override = destino / "persistencia.yaml"
    evidencias_novas = destino / "evidencias"
    evidencias_novas.mkdir()
    override.write_text(
        "services:\n"
        + "".join(
            f"  {servico}:\n    volumes:\n      - {persistencia/pasta}:{ponto}\n"
            for servico, pasta, ponto in [
                ("mongodb", "mongo", "/data/db"),
                ("seaweedfs", "seaweed", "/data"),
                ("kafka", "kafka", "/var/lib/kafka/data"),
                ("postgres-airflow", "postgres", "/var/lib/postgresql/data"),
                ("airflow", "airflow", "/opt/airflow/logs"),
                ("airflow-init", "airflow", "/opt/airflow/logs"),
                ("airflow-scheduler", "airflow", "/opt/airflow/logs"),
            ]
        )
        + f"  streaming-id3:\n    volumes:\n      - {evidencias_novas}:/evidencias\n  spark:\n    volumes:\n      - {evidencias_novas}:/evidencias\n"
    )
    compose = [
        "docker",
        "compose",
        "-p",
        nome,
        "-f",
        "docker-compose.yml",
        "-f",
        "infra/compose.id3.yaml",
        "-f",
        str(override),
        "--profile",
        "id",
        "--profile",
        "id3",
    ]
    make_args = ["COMPOSE_SD=" + " ".join(compose), "COMPOSE_ID3=" + " ".join(compose)]
    registro = destino / "execucao.log"

    def executar(args, timeout=1200):
        with registro.open("a") as log:
            log.write("\n$ " + " ".join(args) + "\n")
            log.flush()
            subprocess.run(
                args,
                cwd=fonte,
                env=ambiente,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=timeout,
            )

    inicio = time.monotonic()
    evidencia = {
        "projeto": nome,
        "fonte_modificada_copiada": str(fonte),
        "hashes_fontes": hashes,
        "portas": portas,
        "persistencia": str(persistencia),
        "inicio_em": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    try:
        # make is the same interface used in the main working copy, with a separate project.
        executar(["make", "subir-id3", *make_args])
        executar(["make", "batch-id3", *make_args])
        executar(["make", "testar-id3", *make_args])
        executar(["make", "integrar-id3", *make_args])
        evidencia.update(aprovado=True, tempo_total_s=time.monotonic() - inicio)
    except Exception as erro:
        evidencia.update(
            aprovado=False, erro=str(erro), tempo_total_s=time.monotonic() - inicio
        )
        raise
    finally:
        # Stop this project even if /home is full; do not depend on writing its log.
        parada = subprocess.run(
            compose + ["stop"],
            cwd=fonte,
            env=ambiente,
            capture_output=True,
            text=True,
            timeout=120,
        )
        evidencia["parada_codigo"] = parada.returncode
        evidencia["reserva_temporaria"] = liberar_reserva_temporaria(
            persistencia / "seaweed"
        )
        (destino / "reproducao.json").write_text(
            json.dumps(evidencia, indent=2, ensure_ascii=False)
        )
        saida = RAIZ / "docs/entregas/entrega-3/reproducao-limpa"
        saida.mkdir(parents=True, exist_ok=True)
        shutil.copy2(destino / "reproducao.json", saida / "reproducao.json")
        for arquivo in evidencias_novas.glob("*.json"):
            shutil.copy2(arquivo, saida / arquivo.name)
        for arquivo in evidencias_novas.glob("*.xml"):
            shutil.copy2(arquivo, saida / arquivo.name)
    print(
        json.dumps(
            {
                "aprovado": True,
                "evidencias": str(saida),
                "log_completo_ignorado": str(registro),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
