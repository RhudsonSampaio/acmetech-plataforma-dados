"""Validação final real, preservando a série histórica de 13/12."""

import argparse
import base64
import concurrent.futures
import json
import ssl
import statistics
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from uuid import uuid4

from scripts.kubernetes import NS, PASTA, RAIZ, kubectl
from scripts.token_sd import emitir

SAIDA = RAIZ / 'docs/entregas/sd-final/validacao-2026-12-15'
COTACAO = dict(cotacao_id='FINAL-15', cliente_id='CLI-00000', instancia_id=0,
              sku='SKU-100', unidade_fabril_id='MATRIZ', quantidade=80,
              preco_candidato=22., preco_referencia=22., segmento='Fabricantes de engenhocas',
              historico_aceite=.5, key_account=True)


def salvar(nome, dados):
    SAIDA.mkdir(parents=True, exist_ok=True)
    (SAIDA / (nome+'.json')).write_text(json.dumps(
        {'executado_em': datetime.now(timezone.utc).isoformat(), **dados}, indent=2, ensure_ascii=False)+'\n')


def token(segundos=600):
    return emitir(PASTA/'segredos/jwt-privada.pem','demonstracao','acmetech-api',['comercial'],segundos)


def requisicao(caminho, dados=None, autorizacao=None, headers=None):
    req=urllib.request.Request('https://localhost:18443'+caminho,
        data=json.dumps(dados).encode() if dados is not None else None,
        headers={'Content-Type':'application/json', 'Authorization': autorizacao or 'Bearer '+token(), **(headers or {})})
    inicio=time.perf_counter()
    try:
        r=urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context(cafile=str(PASTA/'segredos/tls.crt')))
    except urllib.error.HTTPError as erro:
        r=erro
    with r:
        corpo=r.read().decode()
        try: corpo=json.loads(corpo)
        except ValueError: pass
        return r.status,corpo,{k.lower():v for k,v in r.headers.items()},(time.perf_counter()-inicio)*1000


def executar_em(servico, codigo):
    saida=kubectl('exec','-i','deployment/'+servico,'-n',NS,'--','python','-c',codigo,capturar=True)
    return json.loads(saida.strip().splitlines()[-1])


def esperar_lote(lote_id, limite=120):
    inicio=time.monotonic()
    while time.monotonic()-inicio<limite:
        status,dados,_,_=requisicao('/v1/lotes/'+lote_id)
        if status==200 and dados['status']=='concluido': return dados,time.monotonic()-inicio
        if status==200 and dados['status']=='falhou': raise AssertionError(dados)
        time.sleep(.25)
    raise TimeoutError(lote_id)


def integrar():
    assert requisicao('/health/ready')[0]==200
    auth={}
    for nome,credencial in [('ausente',' '),('invalido','Bearer incorreto'),('expirado','Bearer '+token(-60)),('valido','Bearer '+token())]:
        auth[nome]=requisicao('/v1/inferencias',COTACAO,credencial)[0]
    assert auth==dict(ausente=401,invalido=401,expirado=401,valido=200),auth
    assert requisicao('/v1/inferencias',{**COTACAO,'quantidade':0})[0]==422
    assert requisicao('/v1/inferencias',{**COTACAO,'unidade_fabril_id':'FILIAL-02'})[0]==422
    assert requisicao('/metrics')[0]==404
    assert requisicao('/interno/posses',{})[0]==404
    assert requisicao('/v1/inferencias',{**COTACAO,'extra':'x'*270000})[0]==413
    rastro=uuid4().hex
    headers={'traceparent':'00-'+rastro+'-'+uuid4().hex[:16]+'-01','x-request-id':'final-'+rastro[:12]}
    latencias=[]
    for i in range(30):
        requisicao_id=str(uuid4())
        status,predicao,h,ms=requisicao('/v1/inferencias',{**COTACAO,'requisicao_id':requisicao_id},headers=headers)
        assert status==200,predicao
        assert h['traceparent'].split('-')[1]==rastro
        latencias.append(ms)
    status,historico,_,_=requisicao('/v1/historico/'+requisicao_id)
    assert status==200 and historico['resultados'][0]==predicao
    lote_id=str(uuid4());cotacoes=[{**COTACAO,'cotacao_id':f'FINAL-{i}'} for i in range(100)]
    assert requisicao('/v1/lotes',{'lote_id':lote_id,'cotacoes':cotacoes},headers=headers)[0]==202
    lote,segundos=esperar_lote(lote_id)
    assert len(lote['resultados'])==100 and lote['processamentos_concluidos']==1
    assert all(p['probabilidade_aceite']==predicao['probabilidade_aceite'] for p in lote['resultados'])
    assert requisicao('/v1/historico/'+lote_id)[1]['resultados']==lote['resultados']
    # Reentrega real pelo broker, seguida da confirmação do offset e da quarentena.
    codigo='''import json,time
from confluent_kafka import Consumer,TopicPartition
from sd.configuracao import Configuracao,opcoes_kafka
from sd.repositorio import Repositorio
from sd.mensageria import Publicador
from sd.contratos import EventoLote
c=Configuracao();r=Repositorio(c);p=Publicador(c)
d=r.obter(LOTE)
part,offset=p.publicar(EventoLote(lote_id=LOTE,conteudo_sha256=d['conteudo_sha256']))
entregas=[]
p.producer.produce(c.topico,key='invalida-final',value='{invalido',on_delivery=lambda erro,m:entregas.append((erro is None,m.partition(),m.offset())))
assert p.producer.flush(6)==0 and entregas[0][0]
chave=f'{c.topico}:{entregas[0][1]}:{entregas[0][2]}'
o=Consumer({**opcoes_kafka(c),'group.id':c.grupo,'enable.auto.commit':False})
limite=time.monotonic()+40
while time.monotonic()<limite:
    confirmado=o.committed([TopicPartition(c.topico,part)],timeout=5)[0].offset
    rejeitada=r.rejeitadas.find_one({'_id':chave})
    if confirmado>offset and rejeitada:break
    time.sleep(.2)
assert confirmado>offset and rejeitada
atual=r.obter(LOTE);assert atual['processamentos_concluidos']==1
o.close()
print(json.dumps({'offset':offset,'offset_confirmado':confirmado,'quarentena':chave,'processamentos':atual['processamentos_concluidos']}))'''.replace('LOTE',repr(lote_id))
    reentrega=executar_em('pedidos',codigo)
    salvar('integracao',{'autenticacao':auth,'latencia_sincrona_ms':{'p50':statistics.median(latencias),'p95':sorted(latencias)[28]},
        'lote_id':lote_id,'cotacoes':100,'tempo_lote_s':segundos,'probabilidade':predicao['probabilidade_aceite'],
        'modelo_sha256':predicao['modelo_sha256'],'historico_sincrono':requisicao_id,'historico_assincrono':lote_id,
        'reentrega':reentrega,'trace_id':rastro,'concluido':True})
    print('JWT, contratos, histórico, inferência, lote, reentrega e quarentena validados.')


def coordenacao():
    # Acesso HTTP direto às duas réplicas, a partir de um pod efêmero autorizado.
    pods=json.loads(kubectl('get','pods','-n',NS,'-l','app=pedidos','-o','json',capturar=True))['items']
    enderecos=[p['status']['podIP'] for p in pods if p['status'].get('phase')=='Running' and not p['metadata'].get('deletionTimestamp')]
    assert len(enderecos)==2,enderecos
    codigo='''import json,time,threading,httpx
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
from pathlib import Path
from sd.contratos import Lote
base=ENTRADA
urls=URLS
h={'Authorization':'Bearer '+Path('/segredos/jwt-gateway').read_text().strip(),'Host':'pedidos'}
l=Lote(cotacoes=[base]);evento={'lote_id':str(l.lote_id),'conteudo_sha256':l.hash_conteudo()}
with httpx.Client(headers=h,timeout=10) as c:
    r=c.post(urls[0]+'/interno/lotes',json=l.model_dump(mode='json'));r.raise_for_status()
barreira=threading.Barrier(16)
def adquirir(i):
    barreira.wait()
    r=httpx.post(urls[i%2]+'/interno/posses',json={'evento':evento,'segundos':3},headers=h,timeout=20)
    r.raise_for_status();return r.json()
with ThreadPoolExecutor(max_workers=16) as pool: resultados=list(pool.map(adquirir,range(16)))
vencedores=[x for x in resultados if x];assert len(vencedores)==1
primeiro=vencedores[0];time.sleep(3.1)
r=httpx.post(urls[1]+'/interno/posses',json={'evento':evento,'segundos':30},headers=h);r.raise_for_status();novo=r.json()
assert novo and novo['token']!=primeiro['token']
falha={'token':primeiro['token'],'erro':'posse-antiga','definitivo':True}
r=httpx.post(urls[0]+'/interno/lotes/'+str(l.lote_id)+'/falhar',json=falha,headers=h)
assert r.status_code==409
r=httpx.post(urls[1]+'/interno/lotes/'+str(l.lote_id)+'/falhar',json={**falha,'token':novo['token']},headers=h);r.raise_for_status()
print(json.dumps({'concorrentes':16,'replicas_pedidos':len(urls),'vencedores':len(vencedores),'perdedores':15,'posse_expirada_reassumida':True,'token_antigo_status':409,'lote_id':str(l.lote_id)}))'''.replace('ENTRADA',repr(COTACAO)).replace('URLS',repr(['http://'+ip+':8000' for ip in enderecos]))
    escalar('deployment/consumidor',0)
    kubectl('wait','--for=delete','pod','-l','app=consumidor','-n',NS,'--timeout=60s',capturar=True)
    try:
        resultado=sonda(codigo)
    finally:
        escalar('deployment/consumidor',2)
        kubectl('rollout','status','deployment/consumidor','-n',NS,'--timeout=180s',capturar=True)
    salvar('coordenacao',resultado)
    print('16 concorrentes, duas réplicas, um vencedor; fencing rejeitou a posse antiga.')


def sonda(codigo, app='verificador'):
    nome='sonda-final-'+uuid4().hex[:6]
    job={'apiVersion':'batch/v1','kind':'Job','metadata':{'name':nome,'namespace':NS},'spec':{'backoffLimit':0,'activeDeadlineSeconds':120,'ttlSecondsAfterFinished':3600,
        'template':{'metadata':{'labels':{'app':app}},'spec':{'restartPolicy':'Never','serviceAccountName':'sd','automountServiceAccountToken':False,
        'securityContext':{'runAsNonRoot':True,'runAsUser':10001,'runAsGroup':10001,'fsGroup':10001,'seccompProfile':{'type':'RuntimeDefault'}},
        'containers':[{'name':'sonda','image':'acmetech-sd-gateway:1.2.0','imagePullPolicy':'Never','command':['python','-c',codigo],
            'securityContext':{'allowPrivilegeEscalation':False,'readOnlyRootFilesystem':True,'capabilities':{'drop':['ALL']}},
            'resources':{'requests':{'cpu':'50m','memory':'64Mi'},'limits':{'cpu':'1','memory':'192Mi'}},
            'volumeMounts':[{'name':'segredo','mountPath':'/segredos','readOnly':True}]}],
        'volumes':[{'name':'segredo','secret':{'secretName':'credenciais-sd','defaultMode':288,'items':[{'key':'jwt-gateway','path':'jwt-gateway'}]}}]}}}}
    kubectl('apply','-f','-',entrada=json.dumps(job),capturar=True)
    try: kubectl('wait','--for=condition=complete','job/'+nome,'-n',NS,'--timeout=125s',capturar=True)
    except subprocess.CalledProcessError:
        print(kubectl('logs','job/'+nome,'-n',NS,capturar=True));raise
    return json.loads(kubectl('logs','job/'+nome,'-n',NS,capturar=True).strip().splitlines()[-1])


def admin(caminho):
    segredo=(PASTA/'segredos/grafana-admin').read_text().strip()
    autorizacao='Basic '+base64.b64encode(('acmetech:'+segredo).encode()).decode()
    return requisicao(caminho,autorizacao=autorizacao)[1]


def observabilidade():
    dados=json.loads((SAIDA/'integracao.json').read_text());rastro=dados['trace_id']
    trace=admin('/jaeger/api/traces/'+rastro)
    assert trace.get('data'),trace
    spans=trace['data'][0]['spans'];processos=trace['data'][0]['processes']
    servicos={p['serviceName'] for p in processos.values()}
    assert {'gateway','inferencia','pedidos'}<=servicos,servicos
    inferencias=[s for s in spans if processos[s['processID']]['serviceName']=='inferencia']
    ids={s['spanID'] for s in spans if processos[s['processID']]['serviceName']=='gateway'}
    assert any(any(r['spanID'] in ids for r in s['references']) for s in inferencias)
    salvar('trace-jaeger',trace)
    logs=[]
    for servico in ('gateway','inferencia','pedidos','consumidor'):
        texto=kubectl('logs','-n',NS,'-l','app='+servico,'--tail=5000','--max-log-requests=4',capturar=True)
        for linha in texto.splitlines():
            try: registro=json.loads(linha)
            except ValueError:continue
            if registro.get('trace_id')==rastro:logs.append(registro)
    assert {'gateway','inferencia','pedidos','consumidor'}<={l['servico'] for l in logs}
    (SAIDA/'logs-correlacionados.jsonl').write_text(''.join(json.dumps(l,ensure_ascii=False)+'\n' for l in logs))
    limite = time.monotonic() + 60
    while True:
        alvos = admin('/prometheus/api/v1/targets')['data']['activeTargets']
        if len(alvos) >= 8 and all(a['health'] == 'up' for a in alvos):
            break
        if time.monotonic() > limite:
            raise AssertionError([(a['labels'].get('pod'), a['health']) for a in alvos])
        time.sleep(2)
    salvar('observabilidade',{'servicos_trace':sorted(servicos),'spans':len(spans),'trace_id':rastro,
        'logs_correlacionados':len(logs),'alvos':[{'servico':a['labels']['servico'],'pod':a['labels']['pod'],'saude':a['health']} for a in alvos],'concluido':True})
    print('Spans reais gateway → inferência no Jaeger, logs correlacionados e métricas dos quatro serviços validados.')



def escalar(recurso, numero):
    kubectl('scale',recurso,'-n',NS,'--replicas='+str(numero),capturar=True)


def cache_metricas():
    pods=json.loads(kubectl('get','pods','-n',NS,'-l','app=inferencia','-o','json',capturar=True))['items']
    urls=['http://'+p['status']['podIP']+':8000/metrics' for p in pods if p['status'].get('podIP') and not p['metadata'].get('deletionTimestamp')]
    codigo=r"""import httpx,json,re
contagens={}
for url in URLS:
    texto=httpx.get(url,timeout=5).text
    for tipo,valor in re.findall(r'acmetech_eventos_total\{servico="inferencia",tipo="(cache_[a-z]+)"\} ([0-9.e+]+)',texto):
        contagens[tipo]=contagens.get(tipo,0)+float(valor)
print(json.dumps(contagens))""".replace('URLS',repr(urls))
    return executar_em('gateway',codigo)


def falhas():
    resultados={}
    cotacao={**COTACAO,'quantidade':int(time.time())%100000+10000}
    antes=cache_metricas()
    status,p,_,miss_ms=requisicao('/v1/inferencias',cotacao)
    assert status==200,p
    status,hit,_,hit_ms=requisicao('/v1/inferencias',cotacao)
    assert status==200 and hit['probabilidade_aceite']==p['probabilidade_aceite']
    depois=cache_metricas()
    assert depois.get('cache_hit',0)>antes.get('cache_hit',0),(antes,depois)
    assert depois.get('cache_miss',0)>antes.get('cache_miss',0),(antes,depois)
    try:
        escalar('deployment/redis',0)
        kubectl('wait','--for=delete','pod','-l','app=redis','-n',NS,'--timeout=60s',capturar=True)
        inicio=time.monotonic()
        respostas=[requisicao('/v1/inferencias',cotacao) for _ in range(3)]
        assert all(r[0]==200 and r[1]['probabilidade_aceite']==p['probabilidade_aceite'] for r in respostas)
        resultados['redis']={'antes':antes,'apos_hit_miss':depois,'miss_ms':miss_ms,'hit_ms':hit_ms,
            'indisponivel_status':[r[0] for r in respostas],'indisponivel_latencias_ms':[r[3] for r in respostas],
            'probabilidade_preservada':True,'janela_sem_redis_s':time.monotonic()-inicio}
    finally:
        escalar('deployment/redis',1)
        kubectl('rollout','status','deployment/redis','-n',NS,'--timeout=120s',capturar=True)
    # Timeout real quando todas as réplicas da dependência estão indisponíveis.
    try:
        escalar('deployment/inferencia',0)
        kubectl('wait','--for=delete','pod','-l','app=inferencia','-n',NS,'--timeout=60s',capturar=True)
        inicio=time.monotonic()
        status,dados,_,ms=requisicao('/v1/inferencias',COTACAO)
        assert status in (503,504),(status,dados)
        resultados['inferencia']={'status_indisponivel':status,'latencia_falha_ms':ms}
    finally:
        escalar('deployment/inferencia',2)
        kubectl('rollout','status','deployment/inferencia','-n',NS,'--timeout=180s',capturar=True)
    assert requisicao('/v1/inferencias',COTACAO)[0]==200
    resultados['inferencia']['recuperacao_s']=time.monotonic()-inicio
    pods=json.loads(kubectl('get','pods','-n',NS,'-l','app=inferencia','-o','json',capturar=True))['items']
    pod=next(p['metadata']['name'] for p in pods if not p['metadata'].get('deletionTimestamp'))
    inicio=time.monotonic()
    kubectl('delete','pod/'+pod,'-n',NS,'--wait=false',capturar=True)
    codigos=[]
    for _ in range(30):
        codigos.append(requisicao('/v1/inferencias',COTACAO)[0]);time.sleep(.15)
    kubectl('rollout','status','deployment/inferencia','-n',NS,'--timeout=180s',capturar=True)
    assert requisicao('/v1/inferencias',COTACAO)[0]==200
    resultados['pod']={'removido':pod,'requisicoes':len(codigos),'codigos':{str(c):codigos.count(c) for c in set(codigos)},
                       'recuperacao_observada_s':time.monotonic()-inicio}
    salvar('falhas',resultados)
    print('Hit/miss, degradação sem Redis, timeout e recuperação de pod validados.')

def carga():
    from scripts.kubernetes import configmap

    configmap("carga-sd", [RAIZ / "scripts/carga_sd.py"])
    from scripts.kubernetes import aplicar_objeto
    from scripts.token_sd import emitir
    segredo = {"apiVersion":"v1","kind":"Secret","metadata":{"name":"jwt-carga","namespace":NS},
               "stringData":{"token-demo":token(900)}}
    aplicar_objeto(json.dumps(segredo))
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
                            "image": "acmetech-sd-gateway:1.2.0",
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
                                "secretName": "jwt-carga",
                                "items": [{"key": "token-demo", "path": "token-demo"}],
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
    parser=argparse.ArgumentParser();parser.add_argument('acao',choices=['integrar','coordenacao','observabilidade','falhas','carga'])
    args=parser.parse_args();globals()[args.acao]()


if __name__=='__main__':main()
