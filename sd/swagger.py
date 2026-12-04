import hashlib
import io
import os
import tarfile
import urllib.request
from pathlib import Path

DIRETORIO = Path(os.getenv("DIRETORIO_SWAGGER", "/tmp/acmetech-swagger-ui"))
URL = "https://registry.npmjs.org/swagger-ui-dist/-/swagger-ui-dist-5.18.2.tgz"
SHA256 = "8c87031bfd483b8e0d835faf0d09d82464642ac41d674ffca44efc22bd0a9c24"


def preparar(arquivo=None):
    dados = (
        Path(arquivo).read_bytes()
        if arquivo
        else urllib.request.urlopen(URL, timeout=60).read()
    )
    if hashlib.sha256(dados).hexdigest() != SHA256:
        raise ValueError("Distribuição Swagger UI diverge do hash fixado.")
    DIRETORIO.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(dados), mode="r:gz") as tar:
        for nome in [
            "swagger-ui-bundle.js",
            "swagger-ui.css",
            "favicon-32x32.png",
            "LICENSE",
        ]:
            origem = tar.extractfile("package/" + nome)
            if origem is None:
                raise ValueError("Arquivo ausente na distribuição Swagger UI.")
            (DIRETORIO / nome).write_bytes(origem.read())


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Prepara Swagger UI local na construção da imagem."
    )
    parser.add_argument("--arquivo")
    preparar(parser.parse_args().arquivo)
