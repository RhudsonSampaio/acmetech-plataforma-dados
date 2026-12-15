"""JWT RS256: o processo de operação assina; os serviços só verificam."""

import os
import time
from pathlib import Path
from uuid import uuid4

import jwt

EMISSOR = "acmetech-local"


def emitir(chave, sujeito, audiencia, escopos, segundos=600):
    agora = int(time.time())
    return jwt.encode(
        {"iss": EMISSOR, "sub": sujeito, "aud": audiencia, "iat": agora,
         "nbf": agora, "exp": agora + segundos, "jti": uuid4().hex,
         "scope": " ".join(escopos)}, chave, algorithm="RS256",
    )


def verificar(autorizacao, caminho):
    arquivo = os.getenv("SD_CHAVE_PUBLICA_ARQUIVO")
    if not arquivo:
        if os.getenv("SD_EXIGIR_TOKEN") == "1":
            raise RuntimeError("Autenticação obrigatória sem chave pública.")
        return None
    if not autorizacao.startswith("Bearer "):
        raise jwt.InvalidTokenError("Bearer ausente")
    interno = caminho.startswith("/interno/") or os.getenv("SD_SERVICO") == "inferencia"
    dados = jwt.decode(
        autorizacao[7:], Path(arquivo).read_bytes(), algorithms=["RS256"],
        issuer=EMISSOR, audience="acmetech-interno" if interno else "acmetech-api",
        options={"require": ["iss", "sub", "aud", "iat", "nbf", "exp", "jti", "scope"]},
    )
    permitido = "servico" if interno else "comercial"
    if (not isinstance(dados["scope"], str) or not isinstance(dados["sub"], str)
            or permitido not in dados["scope"].split() or not dados["sub"]):
        raise jwt.InvalidTokenError("Escopo insuficiente")
    return dados
