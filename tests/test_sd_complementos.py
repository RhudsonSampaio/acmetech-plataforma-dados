import json
from unittest.mock import Mock, MagicMock

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from redis import ConnectionError

from sd.autenticacao import emitir, verificar
from sd.cache import CachePredicoes
from sd.contratos import Cotacao
from scripts.demonstrar_sd import COTACAO


@pytest.fixture
def chave(monkeypatch, tmp_path):
    privada = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    publica = tmp_path / 'publica.pem'
    publica.write_bytes(privada.public_key().public_bytes(serialization.Encoding.PEM,
                                                        serialization.PublicFormat.SubjectPublicKeyInfo))
    monkeypatch.setenv('SD_CHAVE_PUBLICA_ARQUIVO', str(publica))
    return privada


@pytest.mark.parametrize('sujeito,audiencia,escopos,segundos', [
    ('demo','acmetech-api',['comercial'],-10),
    ('demo','outro',['comercial'],60),
    ('demo','acmetech-api',['outro'],60),
])
def test_jwt_expiracao_audiencia_escopo(chave, sujeito, audiencia, escopos, segundos):
    token = emitir(chave, sujeito, audiencia, escopos, segundos)
    with pytest.raises(jwt.InvalidTokenError):
        verificar('Bearer '+token, '/v1/inferencias')


def test_jwt_assinatura_e_fronteira(chave):
    token = emitir(chave, 'demo', 'acmetech-api', ['comercial'])
    assert verificar('Bearer '+token, '/v1/lotes')['sub']=='demo'
    with pytest.raises(jwt.InvalidTokenError):
        verificar('Bearer '+token, '/interno/posses')
    outra = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    with pytest.raises(jwt.InvalidTokenError):
        verificar('Bearer '+emitir(outra,'demo','acmetech-api',['comercial']), '/v1/lotes')


def test_cache_chave_modelo_atributos_e_ids(monkeypatch):
    monkeypatch.delenv('URL_REDIS', raising=False)
    cache = CachePredicoes('a'*64, Mock())
    base = Cotacao(**COTACAO)
    chave = cache.chave(base)
    assert cache.chave(Cotacao(**{**COTACAO,'cotacao_id':'outra'}))==chave
    assert CachePredicoes('b'*64, Mock()).chave(base)!=chave
    for campo,valor in [('quantidade',81),('preco_candidato',23),('sku','SKU-200'),
                        ('historico_aceite',.7),('key_account',False),('unidade_fabril_id','FILIAL-01')]:
        assert cache.chave(Cotacao(**{**COTACAO,campo:valor}))!=chave


def test_cache_miss_hit_ttl_corrupcao_e_falha(monkeypatch):
    monkeypatch.delenv('URL_REDIS', raising=False)
    cache = CachePredicoes('a'*64, Mock())
    redis = cache.redis = MagicMock()
    calcular = Mock(return_value=[.62])
    cotacoes = [Cotacao(**COTACAO)]
    redis.mget.return_value=[None]
    assert cache.executar(cotacoes,calcular)==[.62]
    pipe=redis.pipeline.return_value.__enter__.return_value
    assert pipe.set.call_args.kwargs['ex']==300
    redis.mget.return_value=['.62']
    assert cache.executar(cotacoes,calcular)==[.62]
    assert calcular.call_count==1
    redis.mget.return_value=['nan']
    assert cache.executar(cotacoes,calcular)==[.62]
    redis.mget.side_effect=ConnectionError('sem Redis')
    assert cache.executar(cotacoes,calcular)==[.62]
    assert cache.executar(cotacoes,calcular)==[.62]
    assert calcular.call_count==4
