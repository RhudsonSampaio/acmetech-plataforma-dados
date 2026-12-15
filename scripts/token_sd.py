"""Emissão local de JWT para demonstração, sem expor a chave aos serviços."""
import argparse
from pathlib import Path

import base64
import json
import subprocess
import time
from uuid import uuid4


def emitir(chave, sujeito, audiencia, escopos, segundos=600):
    def codificar(valor):
        return base64.urlsafe_b64encode(valor).rstrip(b"=")
    agora = int(time.time())
    dados = {"iss": "acmetech-local", "sub": sujeito, "aud": audiencia,
             "iat": agora, "nbf": agora, "exp": agora + segundos,
             "jti": uuid4().hex, "scope": " ".join(escopos)}
    conteudo = b".".join(codificar(json.dumps(v, separators=(",", ":")).encode())
                          for v in ({"alg": "RS256", "typ": "JWT"}, dados))
    assinatura = subprocess.run(["openssl", "dgst", "-sha256", "-sign", str(chave)],
                                input=conteudo, capture_output=True, check=True).stdout
    return (conteudo + b"." + codificar(assinatura)).decode()



def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--segundos', type=int, default=600)
    parser.add_argument('--saida', type=Path, default=Path('artefatos/kubernetes/segredos/token-demo'))
    args = parser.parse_args()
    chave = Path('artefatos/kubernetes/segredos/jwt-privada.pem')
    args.saida.write_text(emitir(chave, 'demonstracao', 'acmetech-api', ['comercial'], args.segundos))
    args.saida.chmod(0o600)
    print(f'JWT salvo em {args.saida}; validade {args.segundos}s. Não versionar.')


if __name__ == '__main__':
    main()
