import json
import sys


def main():
    config = json.load(sys.stdin)
    print("Interfaces locais: make subir; portal e Airflow requerem make subir-id; precificação requer make subir-os:")
    for nome, servico, caminho in [
        ("Gateway / Swagger", "gateway", "/docs"),
        ("Gateway / saúde", "gateway", "/health/ready"),
        ("Jaeger Compose", "jaeger", "/jaeger/"),
        ("Kafka UI", "kafka-ui", ""),
        ("Mongo Express", "mongo-express", ""),
        ("SeaweedFS Filer", "seaweedfs", ""),
        ("SeaweedFS Master", "seaweedfs", ""),
        ("Portal industrial e precificação", "portal", "/"),
        ("Airflow", "airflow", ""),
    ]:
        alvo = {"SeaweedFS Filer": 8888, "SeaweedFS Master": 9333}.get(nome)
        portas = config["services"][servico]["ports"]
        porta = next(p for p in portas if alvo is None or p["target"] == alvo)
        print(f"  {nome}: http://localhost:{porta['published']}{caminho}")


if __name__ == "__main__":
    main()
