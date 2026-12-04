from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from industrial.configuracao import ELEGIBILIDADE, instante


class RegistroGold(BaseModel):
    model_config = ConfigDict(extra="allow", allow_inf_nan=False)
    dataset_id: str = Field(pattern=r"^[a-f0-9]{64}$")
    versao_contrato: Literal["gold-industrial-1.0.0"]
    unidade_fabril_id: Literal["MATRIZ", "FILIAL-01", "FILIAL-02"]
    maquina_id: str
    sku: Literal["SKU-100", "SKU-200", "SKU-300"]
    horizonte_inicio: str
    horizonte_fim: str
    instante_decisao: str
    disponivel_em: str
    status_qualidade: Literal["apto", "indisponivel"]
    motivos_qualidade: list[str]
    hipotese_sintetica: Literal[True]

    @model_validator(mode="after")
    def contexto(self):
        if self.sku not in ELEGIBILIDADE[self.unidade_fabril_id]:
            raise ValueError("Atribuição fabril inelegível.")
        if (
            not instante(self.disponivel_em)
            <= instante(self.instante_decisao)
            < instante(self.horizonte_inicio)
            < instante(self.horizonte_fim)
        ):
            raise ValueError("Contrato temporal incompatível.")
        if (self.status_qualidade == "apto") != (not self.motivos_qualidade):
            raise ValueError("Estado de qualidade inconsistente.")
        return self


class CustoGold(RegistroGold):
    material_brl_un: float = Field(gt=0)
    mod_brl_un: float = Field(ge=0)
    energia_brl_un: float | None = Field(ge=0)
    cif_brl_un: float = Field(ge=0)
    cpv_brl_un: float | None = Field(ge=0)
    incremental_brl_un: float | None = Field(ge=0)
    fracao_importada: float = Field(ge=0, le=1)
    fracao_mod_evitavel: float = Field(ge=0, le=1)
    cobertura_energia: float | None = Field(ge=0, le=1)

    @model_validator(mode="after")
    def parcelas(self):
        if self.status_qualidade == "apto":
            if any(
                v is None
                for v in [
                    self.energia_brl_un,
                    self.cpv_brl_un,
                    self.incremental_brl_un,
                    self.cobertura_energia,
                ]
            ):
                raise ValueError("Custo apto exige parcelas disponíveis.")
            if (
                abs(
                    self.cpv_brl_un
                    - self.material_brl_un
                    - self.mod_brl_un
                    - self.energia_brl_un
                    - self.cif_brl_un
                )
                > 1e-9
            ):
                raise ValueError("CPV não reconciliado.")
            if (
                abs(
                    self.incremental_brl_un
                    - self.material_brl_un
                    - self.energia_brl_un
                    - self.mod_brl_un * self.fracao_mod_evitavel
                )
                > 1e-9
            ):
                raise ValueError("Incremental não reconciliado.")
        return self


class CapacidadeGold(RegistroGold):
    horas_por_unidade: float = Field(gt=0)
    capacidade_nominal_un: float = Field(gt=0)
    capacidade_efetiva_un: float = Field(gt=0)
    capacidade_normal_un: float = Field(gt=0)
    capacidade_efetiva_h: float = Field(gt=0)
    capacidade_residual_h: float | None
    carga_regular_h: float | None = Field(ge=0)
    compromisso_acme_un: int | None = Field(ge=0)
    demanda_concorrencial_un: int | None = Field(ge=0)
    carteira_excluida: Literal[True]
    deficit_previo: bool | None

    @model_validator(mode="after")
    def reconciliar(self):
        if self.status_qualidade == "apto":
            if self.carga_regular_h is None or self.capacidade_residual_h is None:
                raise ValueError("Capacidade apta exige demanda disponível.")
            if (
                abs(
                    self.capacidade_residual_h
                    - self.capacidade_efetiva_h
                    + self.carga_regular_h
                )
                > 1e-9
            ):
                raise ValueError("Residual não reconciliado.")
            if self.deficit_previo != (self.capacidade_residual_h < 0):
                raise ValueError("Déficit não reconciliado.")
        return self


class ContratoGold(BaseModel):
    versao_contrato: Literal["gold-industrial-1.0.0"] = "gold-industrial-1.0.0"
    custos: list[CustoGold]
    capacidade: list[CapacidadeGold]

    @model_validator(mode="after")
    def chaves(self):
        def chaves(linhas):
            return [
                (
                    r.dataset_id,
                    r.unidade_fabril_id,
                    r.maquina_id,
                    r.sku,
                    r.horizonte_inicio,
                    r.horizonte_fim,
                )
                for r in linhas
            ]

        custos, capacidade = chaves(self.custos), chaves(self.capacidade)
        if (
            not custos
            or len(set(custos)) != len(custos)
            or len(set(capacidade)) != len(capacidade)
            or set(custos) != set(capacidade)
        ):
            raise ValueError("Chaves dos contratos incompatíveis.")
        return self
