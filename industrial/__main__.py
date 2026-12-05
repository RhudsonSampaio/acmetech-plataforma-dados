import argparse
import json
import os
import urllib.request


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "etapa", choices=["bronze", "silver", "gold", "validar", "pipeline"]
    )
    args = parser.parse_args()
    for etapa in (
        ["bronze", "silver", "gold", "validar"]
        if args.etapa == "pipeline"
        else [args.etapa]
    ):
        req = urllib.request.Request(
            os.getenv("URL_SPARK", "http://spark:8000") + f"/etapas/{etapa}",
            data=b"{}",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=600) as resposta:
            print(json.dumps(json.load(resposta), ensure_ascii=False))


if __name__ == "__main__":
    main()
