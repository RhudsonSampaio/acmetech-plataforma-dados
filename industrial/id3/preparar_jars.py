import hashlib
import json
import urllib.request
from pathlib import Path

for item in json.loads(Path("/tmp/jars-id3.json").read_text()):
    destino = Path("/opt/spark-jars") / item["arquivo"]
    dados = urllib.request.urlopen(item["url"], timeout=90).read()
    if hashlib.sha256(dados).hexdigest() != item["sha256"]:
        raise ValueError("SHA-256 do conector divergente: " + item["arquivo"])
    destino.write_bytes(dados)
