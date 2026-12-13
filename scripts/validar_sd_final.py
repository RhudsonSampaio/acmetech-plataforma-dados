"""Verificações reais da entrega SD; evidências novas, dados do Compose preservados."""

import argparse
import json
import ssl
import statistics
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from scripts.kubernetes import NS, PASTA, RAIZ, kubectl

SAIDA = RAIZ / "docs/entregas/sd-final"
COTACAO = dict(
    cotacao_id="SD-FINAL-1",
    cliente_id="CLI-00000",
    instancia_id=0,
    sku="SKU-100",
    unidade_fabril_id="MATRIZ",
    quantidade=80,
    preco_candidato=22.0,
    preco_referencia=22.0,
    segmento="Fabricantes de engenhocas",
    historico_aceite=0.5,
    key_account=True,
)


def salvar(nome, resultado):
    SAIDA.mkdir(parents=True, exist_ok=True)
    resultado["executado_em"] = datetime.now(timezone.utc).isoformat()
    (SAIDA / (nome + ".json")).write_text(
        json.dumps(resultado, indent=2, ensure_ascii=False) + "\n"
    )


def requisicao(caminho, dados=None, *, token=True, headers=None, timeout=25):
    cabecalhos = {"Content-Type": "application/json"}
    if token:
        cabecalhos["Authorization"] = (
            "Bearer " + (PASTA / "segredos/token-api").read_text().strip()
        )
    cabecalhos.update(headers or {})
    corpo = json.dumps(dados).encode() if dados is not None else None
    req = urllib.request.Request(
        "https://localhost:18443" + caminho, data=corpo, headers=cabecalhos
    )
    contexto_tls = ssl.create_default_context(cafile=str(PASTA / "segredos/tls.crt"))
    inicio = time.perf_counter()
    try:
        resposta = urllib.request.urlopen(req, context=contexto_tls, timeout=timeout)
    except urllib.error.HTTPError as erro:
        resposta = erro
    with resposta:
        conteudo = resposta.read()
        try:
            conteudo = json.loads(conteudo)
        except (json.JSONDecodeError, UnicodeDecodeError):
            conteudo = conteudo.decode(errors="replace")
        return (
            resposta.status,
            conteudo,
            dict(resposta.headers),
            (time.perf_counter() - inicio) * 1000,
        )


def aguardar_lote(identificador, limite=120):
    inicio = time.monotonic()
    while time.monotonic() - inicio < limite:
        status, lote, _, _ = requisicao("/v1/lotes/" + identificador)
        if status == 200 and lote["status"] == "concluido":
            return lote, time.monotonic() - inicio
        if status == 200 and lote["status"] == "falhou":
            raise AssertionError(lote)
        time.sleep(0.3)
    raise TimeoutError("Lote não concluído: " + identificador)


def em_gateway(codigo):
    saida = kubectl(
        "exec",
        "-i",
        "deployment/gateway",
        "-n",
        NS,
        "--",
        "python",
        "-c",
        codigo,
        capturar=True,
    )
    return json.loads(saida.strip().splitlines()[-1])


def integrar():
    assert requisicao("/health/ready")[0] == 200
    assert requisicao("/docs", token=False)[0] == 200
    assert requisicao("/v1/inferencias", COTACAO, token=False)[0] == 401
    assert (
        requisicao(
            "/v1/inferencias", COTACAO, headers={"Authorization": "Bearer incorreto"}
        )[0]
        == 401
    )
    assert (
        requisicao("/v1/inferencias", COTACAO, headers={"Host": "indevido.local"})[0]
        == 400
    )
    assert requisicao("/v1/inferencias", {**COTACAO, "quantidade": 0})[0] == 422
    assert (
        requisicao("/v1/inferencias", {**COTACAO, "unidade_fabril_id": "FILIAL-02"})[0]
        == 422
    )
    assert requisicao("/v1/inferencias", {**COTACAO, "extra": "x" * 270000})[0] == 413
    assert requisicao("/metrics", token=False)[0] == 404
    assert requisicao("/prometheus/api/v1/query?query=up", token=False)[0] == 401
    rastro = uuid4().hex
    headers = {
        "traceparent": "00-" + rastro + "-" + uuid4().hex[:16] + "-01",
        "x-request-id": "sd-final-" + rastro[:12],
    }
    latencias = []
    for i in range(30):
        status, predicao, recebidos, duracao = requisicao(
            "/v1/inferencias",
            {**COTACAO, "requisicao_id": str(uuid4())},
            headers=headers,
        )
        assert status == 200, predicao
        assert recebidos.get("traceparent", "").split("-")[1] == rastro
        latencias.append(duracao)
    identificador = str(uuid4())
    cotacoes = [{**COTACAO, "cotacao_id": "SD-FINAL-" + str(i)} for i in range(100)]
    status, _, _, _ = requisicao(
        "/v1/lotes", {"lote_id": identificador, "cotacoes": cotacoes}, headers=headers
    )
    assert status == 202
    lote, segundos = aguardar_lote(identificador)
    assert len(lote["resultados"]) == 100
    assert all(
        abs(p["probabilidade_aceite"] - predicao["probabilidade_aceite"]) < 1e-15
        for p in lote["resultados"]
    )
    assert lote["processamentos_concluidos"] == 1
    assert (
        requisicao("/v1/lotes", {"lote_id": identificador, "cotacoes": cotacoes})[1][
            "processamentos_concluidos"
        ]
        == 1
    )
    assert (
        requisicao("/v1/lotes", {"lote_id": identificador, "cotacoes": [COTACAO]})[0]
        == 409
    )
    duplicata = em_gateway(
        '''
import json,time
from confluent_kafka import Consumer, TopicPartition
from sd.configuracao import Configuracao,opcoes_kafka
from sd.repositorio import Repositorio
from sd.mensageria import Publicador
from sd.contratos import EventoLote
config=Configuracao();repo=Repositorio(config);registro=repo.obter("'''
        + identificador
        + """")
pub=Publicador(config);particao,offset=pub.publicar(EventoLote(lote_id=registro["_id"],conteudo_sha256=registro["conteudo_sha256"]))
obs=Consumer({**opcoes_kafka(config),"group.id":config.grupo,"enable.auto.commit":False})
limite=time.monotonic()+40
while True:
    confirmado=obs.committed([TopicPartition(config.topico,particao)],timeout=5)[0].offset
    if confirmado>offset:break
    if time.monotonic()>limite:raise TimeoutError("Offset não confirmado")
    time.sleep(.3)
obs.close();atual=repo.obter(registro["_id"])
assert atual["processamentos_concluidos"]==1
assert len(atual["resultados"])==100
assert repo.lotes.count_documents({"_id":registro["_id"]})==1
print(json.dumps({"particao":particao,"offset_reentregue":offset,"offset_confirmado":confirmado,"processamentos_concluidos":atual["processamentos_concluidos"],"documentos":1}))
"""
    )
    saida = {
        "cenario": "kind isolado / HTTPS",
        "cotacoes_lote": 100,
        "lote_id": identificador,
        "trace_id": rastro,
        "probabilidade": predicao["probabilidade_aceite"],
        "modelo_sha256": predicao["modelo_sha256"],
        "latencia_sincrona_ms": {
            "n": 30,
            "mediana": statistics.median(latencias),
            "p95": sorted(latencias)[28],
            "maximo": max(latencias),
        },
        "lote_ate_conclusao_s": segundos,
        "processamento_lote_ms": lote["processamento_ms"],
        "reentrega": duplicata,
        "seguranca_http": {
            "sem_token": 401,
            "token_invalido": 401,
            "host_invalido": 400,
            "quantidade_invalida": 422,
            "inelegibilidade": 422,
            "corpo_excessivo": 413,
            "metricas_publicas": 404,
            "prometheus_sem_senha": 401,
        },
        "concluido": True,
    }
    linhas = []
    for servico in ["gateway", "inferencia", "consumidor"]:
        for linha in kubectl(
            "logs",
            "-n",
            NS,
            "-l",
            "app=" + servico,
            "--tail=-1",
            "--prefix=false",
            capturar=True,
        ).splitlines():
            if rastro in linha:
                try:
                    linhas.append(json.loads(linha))
                except json.JSONDecodeError:
                    pass
    (SAIDA / "rastreamento.json").write_text(
        json.dumps(linhas, indent=2, ensure_ascii=False) + "\n"
    )
    salvar("integracao", saida)
    print(json.dumps(saida, ensure_ascii=False, indent=2))


def executar_sonda(modo):
    from scripts.kubernetes import configmap

    configmap("sondas-sd", [RAIZ / "scripts/sondar_sd.py"])
    nome = "sonda-" + modo + "-" + uuid4().hex[:6]
    pod = {
        "serviceAccountName": "sd",
        "automountServiceAccountToken": False,
        "restartPolicy": "Never",
        "securityContext": {
            "runAsNonRoot": True,
            "runAsUser": 10001,
            "runAsGroup": 10001,
            "fsGroup": 10001,
            "seccompProfile": {"type": "RuntimeDefault"},
        },
        "containers": [
            {
                "name": "sonda",
                "image": "acmetech-sd-gateway:1.1.0",
                "imagePullPolicy": "Never",
                "command": ["python", "/sondas/sondar_sd.py", modo],
                "resources": {
                    "requests": {"cpu": "50m", "memory": "64Mi"},
                    "limits": {"cpu": "500m", "memory": "192Mi"},
                },
                "securityContext": {
                    "allowPrivilegeEscalation": False,
                    "readOnlyRootFilesystem": True,
                    "capabilities": {"drop": ["ALL"]},
                },
                "volumeMounts": [
                    {"name": "codigo", "mountPath": "/sondas", "readOnly": True}
                ],
            }
        ],
        "volumes": [{"name": "codigo", "configMap": {"name": "sondas-sd"}}],
    }
    if modo == "autorizado":
        container = pod["containers"][0]
        container["env"] = [
            {
                "name": "URI_MONGO",
                "valueFrom": {
                    "secretKeyRef": {"name": "credenciais-sd", "key": "uri-mongo"}
                },
            },
            {"name": "KAFKA_BOOTSTRAP_SERVERS", "value": "kafka:9092"},
            {
                "name": "SD_KAFKA_CREDENCIAIS_ARQUIVO",
                "value": "/segredos/kafka-cliente.json",
            },
        ]
        container["volumeMounts"].append(
            {"name": "segredos", "mountPath": "/segredos", "readOnly": True}
        )
        pod["volumes"].append(
            {
                "name": "segredos",
                "secret": {
                    "secretName": "credenciais-sd",
                    "defaultMode": 288,
                    "items": [
                        {"key": n, "path": n}
                        for n in ["token-api", "kafka-cliente.json"]
                    ],
                },
            }
        )
    job = {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {"name": nome, "namespace": NS},
        "spec": {
            "backoffLimit": 0,
            "activeDeadlineSeconds": 90,
            "ttlSecondsAfterFinished": 3600,
            "template": {
                "metadata": {
                    "labels": {
                        "app": "verificador" if modo == "autorizado" else "intruso"
                    }
                },
                "spec": pod,
            },
        },
    }
    kubectl("apply", "-f", "-", entrada=json.dumps(job))
    try:
        kubectl(
            "wait",
            "--for=condition=complete",
            "job/" + nome,
            "-n",
            NS,
            "--timeout=100s",
            capturar=True,
        )
    except subprocess.CalledProcessError:
        print(kubectl("logs", "job/" + nome, "-n", NS, capturar=True))
        raise
    saida = kubectl("logs", "job/" + nome, "-n", NS, capturar=True)
    return json.loads(saida.strip().splitlines()[-1])


def seguranca():
    autorizado = executar_sonda("autorizado")
    intruso = executar_sonda("intruso")
    from scripts.kubernetes import BIN

    args = [str(BIN / "kubectl"), "--kubeconfig", str(PASTA / "kubeconfig")]
    r = subprocess.run(
        args
        + [
            "auth",
            "can-i",
            "list",
            "secrets",
            "-n",
            NS,
            "--as=system:serviceaccount:" + NS + ":sd",
        ],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 1 and r.stdout.strip() == "no"
    pod = {
        "apiVersion": "v1",
        "kind": "Pod",
        "metadata": {"name": "privilegio-proibido", "namespace": NS},
        "spec": {
            "containers": [
                {
                    "name": "teste",
                    "image": "acmetech-sd-gateway:1.1.0",
                    "securityContext": {"privileged": True},
                }
            ]
        },
    }
    r = subprocess.run(
        args + ["create", "--dry-run=server", "-f", "-"],
        input=json.dumps(pod),
        capture_output=True,
        text=True,
    )
    assert r.returncode != 0 and "violates PodSecurity" in r.stderr
    salvar(
        "seguranca",
        {
            "sonda_autorizada": autorizado,
            "sonda_intrusa": intruso,
            "serviceaccount_lista_segredos": False,
            "pod_privilegiado_recusado": True,
            "concluido": True,
        },
    )
    print("Segurança de HTTP, Kafka, MongoDB, rede, filesystem e RBAC validada.")


def observabilidade():
    import base64

    senha = (PASTA / "segredos/grafana-admin").read_text().strip()
    credencial = base64.b64encode(("acmetech:" + senha).encode()).decode()

    def ler(url):
        req = urllib.request.Request(
            url, headers={"Authorization": "Basic " + credencial}
        )
        with urllib.request.urlopen(
            req,
            context=ssl.create_default_context(cafile=str(PASTA / "segredos/tls.crt")),
            timeout=15,
        ) as r:
            return json.load(r)

    alvos = ler("https://localhost:18443/prometheus/api/v1/targets")["data"][
        "activeTargets"
    ]
    assert len(alvos) >= 6 and all(a["health"] == "up" for a in alvos)
    dashboard = ler("http://localhost:13000/api/dashboards/uid/acmetech-sd")
    assert dashboard["dashboard"]["uid"] == "acmetech-sd"
    consulta = ler(
        "https://localhost:18443/prometheus/api/v1/query?query=sum(acmetech_http_requisicoes_total)"
    )
    assert float(consulta["data"]["result"][0]["value"][1]) > 0
    trilha = json.loads((SAIDA / "rastreamento.json").read_text())
    assert {l["servico"] for l in trilha} >= {"gateway", "inferencia", "consumidor"}
    assert any(l.get("evento") == "lote_persistido" for l in trilha)
    assert any(l.get("evento") == "offset_confirmado" for l in trilha)
    salvar(
        "observabilidade",
        {
            "alvos": [
                {
                    "servico": a["labels"]["servico"],
                    "pod": a["labels"]["pod"],
                    "saude": a["health"],
                }
                for a in alvos
            ],
            "dashboard_uid": dashboard["dashboard"]["uid"],
            "paineis": len(dashboard["dashboard"]["panels"]),
            "requisicoes_observadas": consulta["data"]["result"],
            "eventos_correlacionados": len(trilha),
            "servicos_rastreados": sorted({l["servico"] for l in trilha}),
            "concluido": True,
        },
    )
    print("Prometheus, dashboard Grafana e correlação de requisições validados.")


def escalar(recurso, numero):
    kubectl("scale", recurso, "-n", NS, "--replicas=" + str(numero), capturar=True)


def aguardar_pronto(recurso):
    kubectl("rollout", "status", recurso, "-n", NS, "--timeout=180s", capturar=True)


def criar_por_pod():
    identificador = str(uuid4())
    codigo = (
        "import json,httpx;from pathlib import Path; r=httpx.post('http://localhost:8000/v1/lotes',json="
        + repr({"lote_id": identificador, "cotacoes": [COTACAO]})
        + ",headers={'Authorization':'Bearer '+Path('/segredos/token-api').read_text().strip()},timeout=10);assert r.status_code==202, r.text;print(json.dumps(r.json()))"
    )
    resultado = em_gateway(codigo)
    return identificador, resultado


def registro_lote(identificador):
    return em_gateway(
        "import json;from sd.configuracao import Configuracao;from sd.repositorio import Repositorio;r=Repositorio(Configuracao());d=r.obter("
        + repr(identificador)
        + ");print(json.dumps({'status':d['status'],'tentativas':d['tentativas'],'processamentos_concluidos':d['processamentos_concluidos'],'resultados':len(d['resultados'])}))"
    )


def falhas():
    resultados = {}
    try:
        escalar("deployment/consumidor", 0)
        kubectl(
            "wait",
            "--for=delete",
            "pod",
            "-l",
            "app=consumidor",
            "-n",
            NS,
            "--timeout=60s",
            capturar=True,
        )
        identificador = str(uuid4())
        assert (
            requisicao("/v1/lotes", {"lote_id": identificador, "cotacoes": [COTACAO]})[
                0
            ]
            == 202
        )
        time.sleep(3)
        antes = registro_lote(identificador)
        assert (
            antes["status"] in ["na_fila", "pendente_publicacao"]
            and antes["resultados"] == 0
        )
        inicio = time.monotonic()
        escalar("deployment/consumidor", 2)
        lote, tempo = aguardar_lote(identificador)
        resultados["consumidores_interrompidos"] = {
            "lote_id": identificador,
            "estado_interrompido": antes,
            "recuperacao_s": time.monotonic() - inicio,
            "processamentos_concluidos": lote["processamentos_concluidos"],
        }
        aguardar_pronto("deployment/consumidor")

        escalar("deployment/inferencia", 0)
        kubectl(
            "wait",
            "--for=delete",
            "pod",
            "-l",
            "app=inferencia",
            "-n",
            NS,
            "--timeout=60s",
            capturar=True,
        )
        identificador, _ = criar_por_pod()
        limite = time.monotonic() + 20
        while True:
            antes = registro_lote(identificador)
            if antes["tentativas"] >= 1:
                break
            if time.monotonic() > limite:
                raise TimeoutError("Consumidor não tentou inferência")
            time.sleep(0.4)
        indisponivel = requisicao("/v1/inferencias", COTACAO)[0]
        assert indisponivel in [502, 503, 504]
        inicio = time.monotonic()
        escalar("deployment/inferencia", 2)
        aguardar_pronto("deployment/inferencia")
        aguardar_pronto("deployment/gateway")
        lote, tempo = aguardar_lote(identificador)
        assert lote["tentativas"] >= 2 and lote["processamentos_concluidos"] == 1
        resultados["inferencia_indisponivel"] = {
            "lote_id": identificador,
            "submissao_diagnostica": "loopback do pod; gateway público fora de readiness",
            "estado_interrompido": antes,
            "http_durante_falha": indisponivel,
            "recuperacao_s": time.monotonic() - inicio,
            "tentativas": lote["tentativas"],
            "processamentos_concluidos": 1,
        }

        escalar("statefulset/kafka", 0)
        kubectl(
            "wait",
            "--for=delete",
            "pod/kafka-0",
            "-n",
            NS,
            "--timeout=90s",
            capturar=True,
        )
        identificador, _ = criar_por_pod()
        time.sleep(3)
        antes = registro_lote(identificador)
        assert antes["status"] == "pendente_publicacao"
        inicio = time.monotonic()
        escalar("statefulset/kafka", 1)
        aguardar_pronto("statefulset/kafka")
        limite = time.monotonic() + 100
        while requisicao("/health/ready")[0] != 200:
            if time.monotonic() > limite:
                raise TimeoutError("Gateway não recuperou Kafka")
            time.sleep(1)
        lote, tempo = aguardar_lote(identificador)
        assert lote["processamentos_concluidos"] == 1
        resultados["kafka_interrompido_outbox"] = {
            "lote_id": identificador,
            "submissao_diagnostica": "loopback do pod",
            "estado_interrompido": antes,
            "recuperacao_s": time.monotonic() - inicio,
            "processamentos_concluidos": 1,
        }

        identificador = lote["lote_id"]
        inicio = time.monotonic()
        kubectl("delete", "pod/mongodb-0", "-n", NS, "--wait=true", capturar=True)
        aguardar_pronto("statefulset/mongodb")
        limite = time.monotonic() + 60
        while requisicao("/health/ready")[0] != 200:
            if time.monotonic() > limite:
                raise TimeoutError("Gateway não recuperou MongoDB")
            time.sleep(1)
        apos = registro_lote(identificador)
        assert apos["status"] == "concluido" and apos["processamentos_concluidos"] == 1
        resultados["mongodb_recriado"] = {
            "lote_preservado": identificador,
            "recuperacao_s": time.monotonic() - inicio,
            "estado_apos": apos,
        }

        pods = json.loads(
            kubectl(
                "get",
                "pods",
                "-l",
                "app=inferencia",
                "-n",
                NS,
                "-o",
                "json",
                capturar=True,
            )
        )["items"]
        pod = pods[0]["metadata"]["name"]
        inicio = time.monotonic()
        kubectl("delete", "pod/" + pod, "-n", NS, "--wait=false", capturar=True)
        codigos = []
        for _ in range(40):
            codigos.append(requisicao("/v1/inferencias", COTACAO)[0])
            time.sleep(0.15)
        aguardar_pronto("deployment/inferencia")
        resultados["replica_inferencia_recriada"] = {
            "pod_removido": pod,
            "http": {str(c): codigos.count(c) for c in set(codigos)},
            "recuperacao_s": time.monotonic() - inicio,
        }
    finally:
        for recurso, numero in [
            ("statefulset/kafka", 1),
            ("statefulset/mongodb", 1),
            ("deployment/consumidor", 2),
            ("deployment/inferencia", 2),
        ]:
            escalar(recurso, numero)
    salvar("recuperacao", {"cenarios": resultados, "concluido": True})
    print(json.dumps(resultados, ensure_ascii=False, indent=2))


def carga():
    from scripts.kubernetes import configmap

    configmap("carga-sd", [RAIZ / "scripts/carga_sd.py"])
    nome = "carga-sd-" + uuid4().hex[:6]
    job = {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {"name": nome, "namespace": NS},
        "spec": {
            "backoffLimit": 0,
            "activeDeadlineSeconds": 240,
            "ttlSecondsAfterFinished": 3600,
            "template": {
                "metadata": {"labels": {"app": "carga"}},
                "spec": {
                    "serviceAccountName": "sd",
                    "automountServiceAccountToken": False,
                    "restartPolicy": "Never",
                    "securityContext": {
                        "runAsNonRoot": True,
                        "runAsUser": 10001,
                        "runAsGroup": 10001,
                        "fsGroup": 10001,
                        "seccompProfile": {"type": "RuntimeDefault"},
                    },
                    "containers": [
                        {
                            "name": "carga",
                            "image": "acmetech-sd-gateway:1.1.0",
                            "imagePullPolicy": "Never",
                            "command": ["python", "-u", "/carga/carga_sd.py"],
                            "resources": {
                                "requests": {"cpu": "100m", "memory": "64Mi"},
                                "limits": {"cpu": "1", "memory": "192Mi"},
                            },
                            "securityContext": {
                                "allowPrivilegeEscalation": False,
                                "readOnlyRootFilesystem": True,
                                "capabilities": {"drop": ["ALL"]},
                            },
                            "volumeMounts": [
                                {
                                    "name": "codigo",
                                    "mountPath": "/carga",
                                    "readOnly": True,
                                },
                                {
                                    "name": "segredo",
                                    "mountPath": "/segredos",
                                    "readOnly": True,
                                },
                            ],
                        }
                    ],
                    "volumes": [
                        {"name": "codigo", "configMap": {"name": "carga-sd"}},
                        {
                            "name": "segredo",
                            "secret": {
                                "secretName": "credenciais-sd",
                                "items": [{"key": "token-api", "path": "token-api"}],
                                "defaultMode": 288,
                            },
                        },
                    ],
                },
            },
        },
    }
    amostras = []

    def amostrar():
        h = json.loads(
            kubectl("get", "hpa/inferencia", "-n", NS, "-o", "json", capturar=True)
        )
        d = json.loads(
            kubectl(
                "get", "deployment/inferencia", "-n", NS, "-o", "json", capturar=True
            )
        )
        a = {
            "instante": datetime.now(timezone.utc).isoformat(),
            "hpa": h.get("status", {}),
            "deployment": d.get("status", {}),
        }
        amostras.append(a)
        destino = RAIZ / "artefatos/entrega-final-sd"
        destino.mkdir(parents=True, exist_ok=True)
        (destino / (nome + "-amostras.json")).write_text(json.dumps(amostras, indent=2))
        return a

    inicial = amostrar()
    assert (
        inicial["deployment"].get("readyReplicas") == 2
    ), "Aguarde a estabilização em duas réplicas antes da carga."
    kubectl("apply", "-f", "-", entrada=json.dumps(job))
    limite = time.monotonic() + 330
    conclusao = None
    while time.monotonic() < limite:
        amostra = amostrar()
        j = json.loads(
            kubectl("get", "job/" + nome, "-n", NS, "-o", "json", capturar=True)
        )
        if j.get("status", {}).get("failed"):
            raise AssertionError("Job de carga falhou")
        if j.get("status", {}).get("succeeded"):
            conclusao = conclusao or time.monotonic()
            if (
                amostra["deployment"].get("readyReplicas") == 2
                and amostra["hpa"].get("desiredReplicas") == 2
            ):
                break
        time.sleep(5)
    maximo = max(a["deployment"].get("readyReplicas", 0) for a in amostras)
    assert maximo >= 3, "HPA não escalou sob carga"
    assert (
        conclusao and amostras[-1]["deployment"].get("readyReplicas") == 2
    ), "HPA não reduziu após a carga"
    resultado = json.loads(
        kubectl("logs", "job/" + nome, "-n", NS, capturar=True).strip().splitlines()[-1]
    )
    assert resultado["codigos"].get("200", 0) > 0
    salvar(
        "escalabilidade",
        {
            "carga": resultado,
            "carga_sem_erros": resultado["codigos"]
            == {"200": resultado["requisicoes"]},
            "replicas_iniciais": 2,
            "maximo_replicas_prontas": maximo,
            "replicas_finais": 2,
            "amostras": amostras,
            "concluido": True,
        },
    )
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    print("HPA: 2 ->", maximo, "-> 2 réplicas prontas.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "acao", choices=["integrar", "seguranca", "observabilidade", "falhas", "carga"]
    )
    args = parser.parse_args()
    globals()[args.acao]()


if __name__ == "__main__":
    main()
