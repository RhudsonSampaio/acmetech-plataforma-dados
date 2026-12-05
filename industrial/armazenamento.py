import hashlib
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import boto3
import pandas as pd
from botocore.config import Config
from botocore.exceptions import ClientError
from pymongo import MongoClient


class Lakehouse:
    def __init__(self):
        self.bucket = os.getenv("BUCKET_S3", "acmetech-lake")
        self.s3 = boto3.client(
            "s3",
            endpoint_url=os.getenv("ENDPOINT_S3", "http://localhost:8333"),
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID", "acmetech"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY", "acmetech123"),
            region_name="us-east-1",
            config=Config(s3={"addressing_style": "path"}),
        )

    def ler(self, chave):
        return self.s3.get_object(Bucket=self.bucket, Key=chave)["Body"].read()

    def existe(self, chave):
        try:
            self.s3.head_object(Bucket=self.bucket, Key=chave)
            return True
        except ClientError as erro:
            if erro.response["Error"]["Code"] not in {"404", "NoSuchKey", "NotFound"}:
                raise
            return False

    def imutavel(self, chave, corpo):
        if self.existe(chave):
            if self.ler(chave) != corpo:
                raise ValueError(f"Tentativa de alterar objeto imutável: {chave}")
            return False
        self.s3.put_object(Bucket=self.bucket, Key=chave, Body=corpo)
        if self.ler(chave) != corpo:
            raise ValueError("Falha na reconciliação S3.")
        return True

    def json(self, chave, dados, imutavel=True):
        corpo = json.dumps(
            dados, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False
        ).encode()
        if imutavel:
            return self.imutavel(chave, corpo)
        self.s3.put_object(
            Bucket=self.bucket, Key=chave, Body=corpo, ContentType="application/json"
        )

    def parquet(self, chave, linhas):
        buffer = io.BytesIO()
        pd.DataFrame(linhas).to_parquet(buffer, index=False, compression="zstd")
        dados = buffer.getvalue()
        self.imutavel(chave, dados)
        return {
            "chave": chave,
            "linhas": len(linhas),
            "sha256": hashlib.sha256(dados).hexdigest(),
        }

    def tabela(self, prefixo):
        objetos = [
            o
            for p in self.s3.get_paginator("list_objects_v2").paginate(
                Bucket=self.bucket, Prefix=prefixo
            )
            for o in p.get("Contents", [])
        ]
        partes = [
            pd.read_parquet(io.BytesIO(self.ler(o["Key"])))
            for o in objetos
            if o["Key"].endswith(".parquet")
        ]
        if not partes:
            raise ValueError(f"Tabela indisponível: {prefixo}")
        return pd.concat(partes, ignore_index=True)


def mongo():
    return MongoClient(
        os.getenv(
            "URI_MONGO",
            "mongodb://acmetech:acmetech123@localhost:27017/?authSource=admin",
        ),
        serverSelectionTimeoutMS=5000,
    )


def publicar_catalogo(tabelas):
    with mongo() as cliente:
        banco = cliente[os.getenv("BANCO_MONGO", "acmetech")]
        for nome, linhas in tabelas.items():
            colecao = banco[f"industrial_{nome}"]
            chave = {
                "produtos": "sku",
                "fabricas": "unidade_fabril_id",
                "maquinas": "maquina_id",
                "roteiros": "maquina_id",
                "custos": "maquina_id",
                "clientes": "cliente_id",
            }[nome]
            colecao.create_index([("dataset_id", 1), (chave, 1)], unique=True)
            for linha in linhas:
                filtro = {"dataset_id": linha["dataset_id"], chave: linha[chave]}
                colecao.update_one(filtro, {"$setOnInsert": linha}, upsert=True)
                if colecao.find_one(filtro, {"_id": 0}) != linha:
                    raise ValueError("Snapshot cadastral divergente.")


def ler_catalogo(dataset):
    with mongo() as cliente:
        banco = cliente[os.getenv("BANCO_MONGO", "acmetech")]
        return {
            nome: list(
                banco[f"industrial_{nome}"].find({"dataset_id": dataset}, {"_id": 0})
            )
            for nome in [
                "maquinas",
                "custos",
                "roteiros",
                "produtos",
                "fabricas",
                "clientes",
            ]
        }


def publicar_spark(df, prefixo, lake):
    objetos = []
    with TemporaryDirectory(prefix="acmetech-spark-") as pasta:
        saida = Path(pasta) / "parquet"
        df.write.mode("errorifexists").parquet(str(saida))
        for arquivo in sorted(saida.glob("*.parquet")):
            chave = prefixo + arquivo.name
            corpo = arquivo.read_bytes()
            lake.imutavel(chave, corpo)
            objetos.append(
                {"chave": chave, "sha256": hashlib.sha256(corpo).hexdigest()}
            )
    if not objetos:
        raise ValueError("Spark não produziu arquivos Parquet.")
    return objetos


def conferir_hashes(lake, objetos):
    for objeto in objetos:
        if hashlib.sha256(lake.ler(objeto["chave"])).hexdigest() != objeto["sha256"]:
            raise ValueError(f"Objeto divergente do manifesto: {objeto['chave']}")
