import numpy as np
from pydantic import BaseModel, ConfigDict, Field
from scipy.special import expit

from industrial.configuracao import instante
from industrial.contratos import ContratoGold
from sd.contratos import Cotacao


class CotacaoOS(Cotacao):
    maquina_id: str = Field(min_length=1)
    contexto_disponivel_em: str
    referencia_disponivel_em: str
    ultimo_desfecho_historico: str | None


class Carteira(BaseModel):
    model_config = ConfigDict(extra="forbid")
    carteira_id: str = Field(min_length=1, max_length=100)
    cenario: str
    semente: int
    dataset_gold: str
    instante_decisao: str
    horizonte_inicio: str
    horizonte_fim: str
    cotacoes: list[CotacaoOS] = Field(min_length=1, max_length=100)


class DadosIndisponiveis(ValueError):
    pass


class Problema:
    def __init__(self, carteira, snapshot, preditor, config):
        self.carteira = Carteira.model_validate(carteira)
        self.config = config
        self.preditor = preditor
        gold = ContratoGold.model_validate(snapshot["contratos"])
        c = self.carteira
        manifesto = snapshot["manifesto"]
        for campo in ["instante_decisao", "horizonte_inicio", "horizonte_fim"]:
            if instante(getattr(c, campo)) != instante(manifesto[campo]):
                raise DadosIndisponiveis(f"Horizonte ou corte incompatível: {campo}.")
        corte = instante(c.instante_decisao)
        if instante(manifesto["publicado_em"]) > corte:
            raise DadosIndisponiveis("Gold publicada depois da decisão.")
        if c.dataset_gold != manifesto["dataset_id"]:
            raise DadosIndisponiveis("Dataset Gold incompatível.")
        if snapshot["modelo_sha256"] != preditor.metadados["modelo_sha256"]:
            raise DadosIndisponiveis("Modelo diverge do snapshot.")
        if instante(snapshot["modelo_disponivel_em"]) > corte:
            raise DadosIndisponiveis("Modelo indisponível no corte.")
        self.custos = {r.maquina_id: r for r in gold.custos}
        self.capacidades = sorted(gold.capacidade, key=lambda r: r.maquina_id)
        if any(r.status_qualidade != "apto" for r in [*gold.custos, *gold.capacidade]):
            raise DadosIndisponiveis("Custos ou capacidade indisponíveis na Gold.")
        for r in [*gold.custos, *gold.capacidade]:
            if (
                getattr(r, "moeda", None) != "BRL"
                or getattr(r, "unidade_produto", None) != "un"
            ):
                raise DadosIndisponiveis(
                    "Unidades monetárias ou de produto incompatíveis."
                )
            if r.dataset_id != c.dataset_gold or any(
                instante(getattr(r, campo)) != instante(getattr(c, campo))
                for campo in ["instante_decisao", "horizonte_inicio", "horizonte_fim"]
            ):
                raise DadosIndisponiveis(
                    "Linhas Gold pertencem a outro horizonte/dataset."
                )
        ids = [q.cotacao_id for q in c.cotacoes]
        if len(set(ids)) != len(ids):
            raise ValueError("Cotações duplicadas.")
        for q in c.cotacoes:
            if (
                q.quantidade
                > preditor.metadados["configuracao"]["quantidade"]["maximo"]
            ):
                raise ValueError("Quantidade fora do domínio do modelo comercial v1.")
            if q.historico_aceite is not None and q.ultimo_desfecho_historico is None:
                raise DadosIndisponiveis(
                    "Histórico informado sem data do último desfecho."
                )
            if q.maquina_id not in self.custos:
                raise DadosIndisponiveis("Recurso ausente na Gold.")
            r = self.custos[q.maquina_id]
            if (q.sku, q.unidade_fabril_id) != (r.sku, r.unidade_fabril_id):
                raise ValueError("Fábrica, SKU e recurso incompatíveis.")
            for campo in [
                "contexto_disponivel_em",
                "referencia_disponivel_em",
                "ultimo_desfecho_historico",
            ]:
                if getattr(q, campo) and instante(getattr(q, campo)) >= corte:
                    raise DadosIndisponiveis(
                        "Contexto comercial futuro ou não anterior à decisão."
                    )
        self.q = np.array([q.quantidade for q in c.cotacoes], dtype=float)
        self.c = np.array(
            [self.custos[q.maquina_id].incremental_brl_un for q in c.cotacoes]
        )
        self.cpv = np.array([self.custos[q.maquina_id].cpv_brl_un for q in c.cotacoes])
        self.ref = np.array([q.preco_referencia for q in c.cotacoes])
        self.margens = np.array([config["margens_minimas"][q.sku] for q in c.cotacoes])
        self.inferior = np.maximum(
            self.cpv / (1 - self.margens), self.ref * config["preco_relativo_minimo"]
        )
        self.superior = self.ref * config["preco_relativo_maximo"]
        self.amplitude = self.superior - self.inferior
        self.B = np.array([r.capacidade_residual_h for r in self.capacidades])
        self.A = np.array(
            [
                [
                    (
                        r.horas_por_unidade * q.quantidade
                        if r.maquina_id == q.maquina_id
                        else 0.0
                    )
                    for q in c.cotacoes
                ]
                for r in self.capacidades
            ]
        )
        self.a, self.b = preditor.preparar(c.cotacoes)
        self.escala_h = np.maximum(np.abs(self.B), 1.0)
        self.escala_F = max(
            float(np.sum(self.q * np.maximum(self.superior - self.c, 0))), 1.0
        )

    def diagnosticar(self):
        motivos = []
        for i in np.flatnonzero(self.inferior > self.superior):
            motivos.append(
                {
                    "tipo": "piso_acima_teto",
                    "cotacao_id": self.carteira.cotacoes[i].cotacao_id,
                }
            )
        carga_minima = self.A @ self.probabilidades(self.superior)
        for j, r in enumerate(self.capacidades):
            if (
                self.B[j] < 0
                or carga_minima[j] - self.B[j] > self.config["tolerancia_viabilidade_h"]
            ):
                motivos.append(
                    {
                        "tipo": (
                            "deficit_previo"
                            if self.B[j] < 0
                            else "capacidade_insuficiente_no_teto"
                        ),
                        "maquina_id": r.maquina_id,
                        "unidade_fabril_id": r.unidade_fabril_id,
                        "residual_h": float(self.B[j]),
                        "carga_minima_h": float(carga_minima[j]),
                    }
                )
        return motivos

    def precos(self, u):
        return self.inferior + self.amplitude * np.asarray(u)

    def normalizar(self, p):
        return np.divide(
            p - self.inferior,
            self.amplitude,
            out=np.zeros_like(self.inferior),
            where=self.amplitude > 0,
        )

    def probabilidades(self, p):
        return expit(self.a + self.b * p)

    def avaliar(self, p):
        p = np.asarray(p, dtype=float)
        if p.shape != self.q.shape or not np.isfinite(p).all():
            raise ValueError("Vetor de preços inválido.")
        prob = self.probabilidades(p)
        carga = self.A @ prob
        violacao = np.maximum(carga - self.B, 0)
        caixa = max(
            float(np.max(self.inferior - p)), float(np.max(p - self.superior)), 0.0
        )
        return {
            "contribuicao_esperada_brl": float(np.sum(self.q * (p - self.c) * prob)),
            "faturamento_esperado_brl": float(np.sum(self.q * p * prob)),
            "probabilidade_media": float(np.mean(prob)),
            "participacao_receita_acme": float(
                np.sum(
                    self.q
                    * p
                    * prob
                    * np.array([q.key_account for q in self.carteira.cotacoes])
                )
                / np.sum(self.q * p * prob)
            ),
            "probabilidades": prob.tolist(),
            "carga_h": carga.tolist(),
            "utilizacao_residual": [
                float(v / b) if b > 0 else None
                for v, b in zip(carga, self.B, strict=True)
            ],
            "violacao_maxima_h": float(violacao.max()),
            "violacao_total_h": float(violacao.sum()),
            "violacao_preco_brl": caixa,
            "viavel": bool(
                violacao.max() <= self.config["tolerancia_viabilidade_h"]
                and caixa <= self.config["tolerancia_preco_brl"]
                and not np.any(self.B < 0)
            ),
        }

    def penalizada(self, u, rho):
        p = self.precos(u)
        prob = self.probabilidades(p)
        derivada = self.b * prob * (1 - prob)
        F = np.sum(self.q * (p - self.c) * prob)
        grad_F = self.q * (prob + (p - self.c) * derivada)
        g = (self.A @ prob - self.B) / self.escala_h
        violacao = np.maximum(g, 0)
        valor = -F / self.escala_F + rho * np.dot(violacao, violacao)
        grad = -grad_F / self.escala_F + 2 * rho * derivada * (
            self.A.T @ (violacao / self.escala_h)
        )
        return float(valor), grad * self.amplitude
