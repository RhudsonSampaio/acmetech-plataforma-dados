"""Cache derivado e descartável; indisponibilidade nunca impede predição."""

import hashlib
import json
import math
import os
import time

from redis import Redis, RedisError


class CachePredicoes:
    def __init__(self, modelo_sha256, telemetria):
        self.modelo = modelo_sha256
        self.telemetria = telemetria
        self.ttl = int(os.getenv("SD_CACHE_TTL", "300"))
        if self.ttl <= 0:
            raise ValueError("TTL deve ser positivo")
        url = os.getenv("URL_REDIS")
        self.redis = Redis.from_url(url, socket_timeout=0.1, socket_connect_timeout=0.1,
                                    decode_responses=True) if url else None
        self.reabrir_em = 0

    def chave(self, cotacao):
        atributos = {**cotacao.atributos(), "unidade_fabril_id": cotacao.unidade_fabril_id}
        serializado = json.dumps(atributos, sort_keys=True, separators=(",", ":"), allow_nan=False)
        return f"aceite:{self.modelo}:{hashlib.sha256(serializado.encode()).hexdigest()}"

    def executar(self, cotacoes, calcular):
        chaves = [self.chave(c) for c in cotacoes]
        valores = [None] * len(chaves)
        disponivel = self.redis is not None and time.monotonic() >= self.reabrir_em
        if disponivel:
            try:
                brutos = self.redis.mget(chaves)
                for i, valor in enumerate(brutos):
                    if valor is not None:
                        try:
                            numero = float(valor)
                            if math.isfinite(numero) and 0 <= numero <= 1:
                                valores[i] = numero
                        except (ValueError, TypeError):
                            pass
            except RedisError:
                self.reabrir_em = time.monotonic() + 2
                disponivel = False
                self.telemetria.evento("cache_erro")
        faltantes = [i for i, valor in enumerate(valores) if valor is None]
        for valor in valores:
            self.telemetria.eventos.labels("inferencia", "cache_miss" if valor is None else "cache_hit").inc()
        if faltantes:
            probabilidades = calcular([cotacoes[i] for i in faltantes])
            for i, probabilidade in zip(faltantes, probabilidades, strict=True):
                valores[i] = float(probabilidade)
            if disponivel:
                try:
                    with self.redis.pipeline(transaction=False) as pipe:
                        for i in faltantes:
                            pipe.set(chaves[i], repr(valores[i]), ex=self.ttl)
                        pipe.execute()
                except RedisError:
                    self.reabrir_em = time.monotonic() + 2
                    self.telemetria.evento("cache_erro")
        return valores

    def close(self):
        if self.redis:
            self.redis.close()
