"""Operação do ambiente SD isolado; não administra volumes do Compose."""

import argparse
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PASTA = RAIZ / "artefatos/kubernetes"
BIN = RAIZ / "artefatos/ferramentas/bin"
CONFIG = json.loads((RAIZ / "configs/kubernetes-v1.json").read_text())
NS = CONFIG["namespace"]


def executar(args, *, entrada=None, capturar=False):
    return subprocess.run(
        [str(a) for a in args],
        input=entrada,
        text=True,
        check=True,
        cwd=RAIZ,
        capture_output=capturar,
    ).stdout


def kubectl(*args, entrada=None, capturar=False):
    return executar(
        [
            BIN / "kubectl",
            "--kubeconfig",
            PASTA / "kubeconfig",
            "--context",
            "kind-" + CONFIG["cluster"],
            *args,
        ],
        entrada=entrada,
        capturar=capturar,
    )


def preparar():
    PASTA.mkdir(parents=True, exist_ok=True)
    BIN.mkdir(parents=True, exist_ok=True)
    for nome in ["kind", "kubectl"]:
        arquivo = BIN / nome
        esperado = CONFIG[nome]["sha256"]
        if not arquivo.exists():
            urllib.request.urlretrieve(CONFIG[nome]["url"], arquivo)
        if hashlib.sha256(arquivo.read_bytes()).hexdigest() != esperado:
            raise RuntimeError("Hash inválido da ferramenta " + nome)
        arquivo.chmod(0o755)
    raiz_docker = executar(
        ["docker", "info", "--format", "{{.DockerRootDir}}"], capturar=True
    ).strip()
    existente = (
        CONFIG["cluster"]
        in executar([BIN / "kind", "get", "clusters"], capturar=True).splitlines()
    )
    minimo_disco = (4 if existente else 25) * 1024**3
    livre = shutil.disk_usage(raiz_docker).free
    if livre < minimo_disco:
        raise RuntimeError(
            f"Partição do Docker com {livre / 1024**3:.1f} GiB livres; disponibilize {minimo_disco / 1024**3:.0f} GiB. Nenhum volume será removido automaticamente."
        )
    memoria = int(
        next(
            l.split()[1]
            for l in Path("/proc/meminfo").read_text().splitlines()
            if l.startswith("MemAvailable:")
        )
    )
    if memoria < 8 * 1024 * 1024:
        raise RuntimeError(
            "Disponibilize pelo menos 8 GiB antes de iniciar o cluster, preservando o Compose."
        )
    for nome in ["mongodb", "kafka", "prometheus", "grafana"]:
        (PASTA / "dados" / nome).mkdir(parents=True, exist_ok=True)
    template = (RAIZ / "infra/kubernetes/kind.yaml").read_text()
    (PASTA / "kind.yaml").write_text(
        template.replace("__DADOS_K8S__", str(PASTA / "dados"))
    )
    segredos = PASTA / "segredos"
    segredos.mkdir(exist_ok=True, mode=0o700)
    segredos.chmod(0o700)
    for nome in [
        "token-api",
        "mongo-admin",
        "mongo-app",
        "kafka-admin",
        "kafka-app",
        "grafana-admin",
    ]:
        arquivo = segredos / nome
        if not arquivo.exists():
            arquivo.write_text(secrets.token_hex(32))
        arquivo.chmod(0o600)

    def ler(nome):
        return (segredos / nome).read_text().strip()

    privada = segredos / "jwt-privada.pem"
    publica = segredos / "jwt-publica.pem"
    if not privada.exists():
        executar(["openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048", "-out", privada], capturar=True)
    privada.chmod(0o600)
    executar(["openssl", "pkey", "-in", privada, "-pubout", "-out", publica], capturar=True)
    from scripts.token_sd import emitir
    for servico in ["gateway", "inferencia", "pedidos", "consumidor"]:
        arquivo = segredos / ("jwt-" + servico)
        arquivo.write_text(emitir(privada, servico, "acmetech-interno", ["servico"], 86400))
        arquivo.chmod(0o600)
    gerados = {
        "uri-mongo": f"mongodb://acmetech_sd:{ler('mongo-app')}@mongodb:27017/acmetech_sd?authSource=acmetech_sd",
        "kafka-cliente.json": json.dumps(
            {"usuario": "acmetech", "senha": ler("kafka-app")}
        ),
        "htpasswd": "acmetech:"
        + executar(
            ["openssl", "passwd", "-apr1", "-stdin"],
            entrada=ler("grafana-admin") + "\n",
            capturar=True,
        ).strip()
        + "\n",
    }
    for nome, conteudo in gerados.items():
        arquivo = segredos / nome
        arquivo.write_text(conteudo)
        arquivo.chmod(0o600)
    if not (segredos / "tls.crt").exists():
        executar(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-sha256",
                "-nodes",
                "-days",
                "90",
                "-subj",
                "/CN=localhost",
                "-addext",
                "subjectAltName=DNS:localhost,IP:127.0.0.1",
                "-keyout",
                segredos / "tls.key",
                "-out",
                segredos / "tls.crt",
            ],
            capturar=True,
        )
    (segredos / "tls.key").chmod(0o600)
    return segredos


def aplicar_objeto(dados):
    kubectl("apply", "--server-side", "-f", "-", entrada=dados)


def configmap(nome, caminhos):
    args = ["create", "configmap", nome, "-n", NS, "--dry-run=client", "-o", "json"]
    args.extend("--from-file=" + str(c) for c in caminhos)
    aplicar_objeto(kubectl(*args, capturar=True))


def subir():
    segredos = preparar()
    clusters = executar([BIN / "kind", "get", "clusters"], capturar=True).splitlines()
    if CONFIG["cluster"] not in clusters:
        executar(
            [
                BIN / "kind",
                "create",
                "cluster",
                "--name",
                CONFIG["cluster"],
                "--config",
                PASTA / "kind.yaml",
                "--kubeconfig",
                PASTA / "kubeconfig",
            ]
        )
    else:
        nos = executar(
            [BIN / "kind", "get", "nodes", "--name", CONFIG["cluster"]], capturar=True
        ).splitlines()
        executar(["docker", "start", *nos])
        executar(
            [
                BIN / "kind",
                "export",
                "kubeconfig",
                "--name",
                CONFIG["cluster"],
                "--kubeconfig",
                PASTA / "kubeconfig",
            ]
        )
    executar(
        [
            "docker",
            "update",
            "--cpus",
            "2",
            "--memory",
            "1536m",
            "--memory-swap",
            "1536m",
            CONFIG["cluster"] + "-control-plane",
        ]
    )
    executar(
        [
            "docker",
            "update",
            "--cpus",
            "2",
            "--memory",
            "3g",
            "--memory-swap",
            "3g",
            CONFIG["cluster"] + "-worker",
            CONFIG["cluster"] + "-worker2",
        ]
    )
    kubectl("apply", "--server-side", "-f", "infra/kubernetes/vendor/calico-vxlan.yaml")
    kubectl("apply", "-f", "infra/kubernetes/vendor/metrics-server.yaml")
    kubectl("wait", "--for=condition=Ready", "nodes", "--all", "--timeout=240s")
    executar(["docker", "compose", "build", "gateway", "inferencia", "consumidor", "pedidos"])
    imagens = []
    for nome in ["gateway", "inferencia", "consumidor", "pedidos"]:
        imagem = "acmetech-sd-" + nome + ":1.2.0"
        compose = json.loads(
            executar(["docker", "compose", "config", "--format", "json"], capturar=True)
        )
        origem = (
            compose["services"][nome].get("image")
            or compose["name"] + "-" + nome + ":latest"
        )
        executar(["docker", "tag", origem, imagem])
        imagens.append(imagem)
    for nos, lista in [
        (CONFIG["cluster"] + "-worker," + CONFIG["cluster"] + "-worker2", imagens),
        (CONFIG["cluster"] + "-worker2", ["mongo:7.0", "apache/kafka:3.9.0"]),
    ]:
        executar(
            [
                BIN / "kind",
                "load",
                "docker-image",
                *lista,
                "--name",
                CONFIG["cluster"],
                "--nodes",
                nos,
            ]
        )
    kubectl("apply", "-f", "infra/kubernetes/00-namespace.yaml")
    arquivos = [p for p in segredos.iterdir() if p.name not in {"tls.crt", "tls.key", "jwt-privada.pem", "jwt-publica.pem", "token-demo", "token-api"}]
    segredo = kubectl(
        "create",
        "secret",
        "generic",
        "credenciais-sd",
        "-n",
        NS,
        "--dry-run=client",
        "-o",
        "json",
        *["--from-file=" + str(p) for p in arquivos],
        capturar=True,
    )
    aplicar_objeto(segredo)
    aplicar_objeto(
        kubectl(
            "create",
            "secret",
            "tls",
            "tls-sd",
            "-n",
            NS,
            "--cert=" + str(segredos / "tls.crt"),
            "--key=" + str(segredos / "tls.key"),
            "--dry-run=client",
            "-o",
            "json",
            capturar=True,
        )
    )
    pastas = RAIZ / "infra/kubernetes/configs"
    configmap(
        "kafka-config",
        [
            pastas / n
            for n in ["kafka.properties", "iniciar-kafka.sh", "inicializar-kafka.sh"]
        ],
    )
    configmap("jwt-publica", [segredos / "jwt-publica.pem"])
    configmap("mongo-config", [pastas / "usuario-mongo.js"])
    configmap("edge-config", [pastas / "nginx.conf"])
    configmap(
        "prometheus-config",
        [RAIZ / "infra/observabilidade" / n for n in ["prometheus.yml", "alertas.yml"]],
    )
    for nome, arquivo in [
        ("grafana-datasource", "datasources.yaml"),
        ("grafana-provider", "dashboards.yaml"),
        ("grafana-dashboard", "sd.json"),
    ]:
        configmap(nome, [RAIZ / "infra/observabilidade/grafana" / arquivo])
    for arquivo in ["10-persistencia.yaml", "20-dados.yaml", "60-rede.yaml"]:
        kubectl("apply", "-f", "infra/kubernetes/" + arquivo)
    for nome in ["mongodb", "kafka"]:
        kubectl("rollout", "status", "statefulset/" + nome, "-n", NS, "--timeout=300s")
    kubectl("delete", "job/kafka-init", "-n", NS, "--ignore-not-found=true")
    kubectl("apply", "-f", "infra/kubernetes/25-kafka-init.yaml")
    kubectl(
        "wait", "--for=condition=complete", "job/kafka-init", "-n", NS, "--timeout=180s"
    )
    for arquivo in ["35-cache-traces.yaml", "30-servicos.yaml", "40-entrada.yaml", "50-observabilidade.yaml"]:
        kubectl("apply", "-f", "infra/kubernetes/" + arquivo)
    for nome in ["gateway", "inferencia", "consumidor", "pedidos"]:
        kubectl("rollout", "restart", "deployment/" + nome, "-n", NS)
    for nome in ["gateway", "inferencia", "consumidor", "pedidos", "entrada"]:
        kubectl("rollout", "status", "deployment/" + nome, "-n", NS, "--timeout=240s")
    for nome in ["prometheus", "grafana"]:
        kubectl("rollout", "status", "statefulset/" + nome, "-n", NS, "--timeout=240s")
    status()


def status():
    kubectl("get", "nodes")
    kubectl("get", "pods,svc,hpa,pvc", "-n", NS)


def parar():
    nos = executar(
        [BIN / "kind", "get", "nodes", "--name", CONFIG["cluster"]], capturar=True
    ).splitlines()
    executar(["docker", "stop", *nos])


def logs(rastro=None):
    for nome in ["gateway", "inferencia", "consumidor", "pedidos"]:
        linhas = kubectl(
            "logs",
            "-n",
            NS,
            "-l",
            "app=" + nome,
            "--all-containers",
            "--tail=500",
            "--prefix=false",
            capturar=True,
        )
        for linha in linhas.splitlines():
            if not rastro or rastro in linha:
                print(linha)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "acao", choices=["preparar", "subir", "status", "parar", "logs", "interfaces"]
    )
    parser.add_argument("--rastro")
    args = parser.parse_args()
    if args.acao == "interfaces":
        print(
            "Gateway/Swagger: https://localhost:18443/docs\nJaeger: https://localhost:18443/jaeger/\nPrometheus: https://localhost:18443/prometheus/\nGrafana: http://localhost:13000/d/acmetech-sd\nCredenciais locais: artefatos/kubernetes/segredos (arquivos 0600, fora do Git)."
        )
    elif args.acao == "logs":
        logs(args.rastro)
    else:
        globals()[args.acao]()


if __name__ == "__main__":
    main()
