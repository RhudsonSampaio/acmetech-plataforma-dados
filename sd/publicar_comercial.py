import argparse
import hashlib
import json
import os
from pathlib import Path

import boto3
import pandas as pd
from botocore.config import Config
from botocore.exceptions import ClientError

from comercial.configuracao import carregar_configuracao, identificador_configuracao


def preparar_publicacao(pasta):
    pasta = Path(pasta)
    manifesto = json.loads((pasta / "manifesto.json").read_text())
    config = carregar_configuracao(pasta / "configuracao.json")
    if identificador_configuracao(config) != manifesto["config_sha256"]:
        raise ValueError("Configuração divergente do manifesto.")
    arquivos = []
    for item in manifesto["arquivos"]:
        nome = item["arquivo"]
        if Path(nome).name != nome:
            raise ValueError("Caminho inválido no manifesto.")
        caminho = pasta / nome
        sha = hashlib.sha256(caminho.read_bytes()).hexdigest()
        if sha != item["sha256"]:
            raise ValueError("Parquet diverge do manifesto.")
        instancia = int(nome.removeprefix("cotacoes-").removesuffix(".parquet"))
        dados = pd.read_parquet(caminho, columns=["instancia_id"])
        if (
            len(dados) != item["linhas"]
            or not (dados["instancia_id"] == instancia).all()
        ):
            raise ValueError("Instância ou contagem inválida.")
        arquivos.append(
            {
                "origem": nome,
                "destino": f"instancia={instancia:04d}/cotacoes.parquet",
                "sha256": sha,
                "linhas": len(dados),
            }
        )
    if sum(a["linhas"] for a in arquivos) != manifesto["linhas"]:
        raise ValueError("Contagem total divergente.")
    for nome in ["clientes.parquet", "configuracao.json", "manifesto.json"]:
        arquivos.append(
            {
                "origem": nome,
                "destino": nome,
                "sha256": hashlib.sha256((pasta / nome).read_bytes()).hexdigest(),
            }
        )
    conteudo = {
        "perfil": manifesto["perfil"],
        "config_sha256": manifesto["config_sha256"],
        "arquivos": arquivos,
    }
    dataset_id = hashlib.sha256(
        json.dumps(conteudo, sort_keys=True).encode()
    ).hexdigest()
    prefixo = f"bronze/comercial/versao={manifesto['versao_gerador']}/perfil={manifesto['perfil']}/dataset={dataset_id}/"
    return {
        **conteudo,
        "dataset_id": dataset_id,
        "prefixo": prefixo,
        "linhas": manifesto["linhas"],
        "instancias_independentes": manifesto["instancias_independentes"],
        "replicas_nao_somam_demanda": True,
    }


def publicar(pasta, cliente, bucket):
    pasta = Path(pasta)
    indice = preparar_publicacao(pasta)
    try:
        cliente.head_bucket(Bucket=bucket)
    except ClientError as erro:
        if erro.response["Error"]["Code"] not in ("404", "NoSuchBucket"):
            raise
        cliente.create_bucket(Bucket=bucket)
    for arquivo in indice["arquivos"]:
        chave = indice["prefixo"] + arquivo["destino"]
        cliente.upload_file(
            str(pasta / arquivo["origem"]),
            bucket,
            chave,
            ExtraArgs={
                "Metadata": {"sha256": arquivo["sha256"], "perfil": indice["perfil"]}
            },
        )
        corpo = cliente.get_object(Bucket=bucket, Key=chave)["Body"].read()
        if hashlib.sha256(corpo).hexdigest() != arquivo["sha256"]:
            raise ValueError("Falha na reconciliação do objeto publicado.")
    cliente.put_object(
        Bucket=bucket,
        Key=indice["prefixo"] + "manifesto-lakehouse.json",
        Body=json.dumps(indice, ensure_ascii=False, indent=2).encode(),
        ContentType="application/json",
    )
    return indice


def main():
    parser = argparse.ArgumentParser(
        description="Publica base comercial existente no SeaweedFS, sem regerar dados."
    )
    parser.add_argument("--dados", type=Path, required=True)
    parser.add_argument("--evidencia", type=Path)
    args = parser.parse_args()
    cliente = boto3.client(
        "s3",
        endpoint_url=os.getenv("ENDPOINT_S3", "http://localhost:8333"),
        aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID", "acmetech"),
        aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY", "acmetech123"),
        region_name="us-east-1",
        config=Config(s3={"addressing_style": "path"}),
    )
    indice = publicar(args.dados, cliente, os.getenv("BUCKET_S3", "acmetech-lake"))
    if args.evidencia:
        args.evidencia.write_text(
            json.dumps(indice, ensure_ascii=False, indent=2) + "\n"
        )
    print(
        json.dumps(
            {
                "dataset_id": indice["dataset_id"],
                "prefixo": indice["prefixo"],
                "linhas": indice["linhas"],
            }
        )
    )


if __name__ == "__main__":
    main()
