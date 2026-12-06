"""Eventos opcionais de execução e apresentação dos cálculos do backend."""

import csv
import hashlib
import io
import json
import os
from pathlib import Path
from threading import Lock, Semaphore, Thread
from uuid import uuid4

import numpy as np

from otimizacao.algoritmos import (
    busca_grade,
    gradiente_penalidades,
    otimizar_individual,
    referencia_markup,
    referencia_slsqp,
    simulated_annealing,
)
from otimizacao.integracao import serializar
from otimizacao.modelagem import Problema


def numero(x):
    representacao = f"{float(x):.7g}"
    if "e" in representacao:
        mantissa, expoente = representacao.split("e")
        return mantissa + r"\times10^{" + str(int(expoente)) + "}"
    return representacao


def vetor(x):
    return (
        r"\begin{bmatrix}"
        + r"\\".join(numero(v) for v in np.atleast_1d(x))
        + r"\end{bmatrix}"
    )


def quadro(titulo, formula, substituicao, resultado, passo):
    return dict(
        titulo=titulo,
        formula=formula,
        substituicao=substituicao,
        resultado=resultado,
        passo=passo,
    )


def estado(problema, p, rho=0):
    p = np.asarray(p)
    prob = problema.probabilidades(p)
    dp = problema.b * prob * (1 - prob)
    grad_f = problema.q * (prob + (p - problema.c) * dp)
    g = (problema.A @ prob - problema.B) / problema.escala_h
    penalidade = 2 * rho * dp * (problema.A.T @ (np.maximum(g, 0) / problema.escala_h))
    u = problema.normalizar(p)
    valor, grad = problema.penalizada(u, rho)
    return {
        "precos": p.tolist(),
        "u": u.tolist(),
        "probabilidades": prob.tolist(),
        "derivada_probabilidade": dp.tolist(),
        "gradiente_F": grad_f.tolist(),
        "gradiente_penalidade_p": penalidade.tolist(),
        "gradiente_J_u": grad.tolist(),
        "g": g.tolist(),
        "J": valor,
        "rho": rho,
        **problema.avaliar(p),
    }


def formulacao(problema):
    p = problema
    inicial = referencia_markup(p)
    recursos = [j for j, a in enumerate(p.A) if np.any(a)]
    cards = [
        quadro(
            "Variáveis e preços selecionados",
            r"p=(p_1,\ldots,p_n)\in\mathbb{R}^n",
            "n=" + str(len(p.q)),
            "p^{usuario}=" + vetor([c.preco_candidato for c in p.carteira.cotacoes]),
            "inicializar",
        ),
        quadro(
            "Regressão logística preservada",
            r"P_i(p_i)=\sigma(a_i+b_i p_i),\quad b_i=\beta_{rel}/p_i^{ref}",
            r"\beta_{rel}=" + numero(p.preditor.beta_preco),
            "a=" + vetor(p.a) + r",\quad b=" + vetor(p.b),
            "probabilidade",
        ),
        quadro(
            "Probabilidade no preço tradicional",
            r"P_i=\frac{1}{1+e^{-(a_i+b_i p_i)}}",
            "p^{markup}=" + vetor(inicial),
            "P=" + vetor(p.probabilidades(inicial)),
            "probabilidade",
        ),
        quadro(
            "Contribuição esperada",
            r"\max_p F(p)=\sum_i q_i(p_i-c_i)P_i(p_i)",
            "q=" + vetor(p.q) + r",\quad c=" + vetor(p.c),
            "F(p^{markup})=" + numero(p.avaliar(inicial)["contribuicao_esperada_brl"]),
            "objetivo",
        ),
        quadro(
            "Piso, margem e teto",
            r"\ell_i=\max\{CPV_i/(1-m_i),0.75p_i^{ref}\},\quad h_i=1.45p_i^{ref}",
            "CPV=" + vetor(p.cpv) + r",\quad m=" + vetor(p.margens),
            r"\ell=" + vetor(p.inferior) + r",\quad h=" + vetor(p.superior),
            "limites",
        ),
        quadro(
            "Normalização dos preços",
            r"u_i=(p_i-\ell_i)/(h_i-\ell_i),\quad 0\leq u_i\leq1",
            r"\Delta p=" + vetor(p.amplitude),
            "u^{markup}=" + vetor(p.normalizar(inicial)),
            "normalizar",
        ),
        quadro(
            "Escalas da função e das restrições",
            r"S_F=\max\{\sum_iq_i\max(h_i-c_i,0),1\},\quad s_j=\max(|B_j|,1)",
            "B=" + vetor(p.B),
            "S_F=" + numero(p.escala_F) + r",\quad s=" + vetor(p.escala_h),
            "normalizar",
        ),
        quadro(
            "Função minimizada com penalidades",
            r"J_\rho(u)=-F(p(u))/S_F+\rho\sum_j[\max(g_j(u),0)]^2",
            r"g_j=(\sum_i A_{ji}P_i-B_j)/s_j",
            r"\rho\in\{1,10,100,1000,10000\}\ (gradiente),\quad\rho=10000\ (SA)",
            "penalidade",
        ),
    ]
    for j in recursos:
        cards.insert(
            5,
            quadro(
                "Capacidade: " + p.capacidades[j].maquina_id,
                r"\sum_i A_{ji}P_i(p_i)\leq B_j",
                "A_{j,:}=" + vetor(p.A[j]) + r",\quad B_j=" + numero(p.B[j]),
                r"A_{j,:}P(p^{markup})=" + numero((p.A @ p.probabilidades(inicial))[j]),
                "capacidade",
            ),
        )
    return cards


def etapas(evento, parametros=None):
    t, d = evento["tipo"], evento["dados"]
    if t == "formulacao":
        return d["quadros"]
    if t == "gradiente":
        e = d["estado"]
        substituicao_prob = "P=" + vetor(e["probabilidades"])
        substituicao_grad = "p=" + vetor(e["precos"])
        if parametros:

            def alinhado(linhas):
                return r"\begin{aligned}" + r"\\".join(linhas) + r"\end{aligned}"

            substituicao_prob = alinhado(
                [
                    "P'_{"
                    + str(i + 1)
                    + "}="
                    + numero(b)
                    + r"\cdot"
                    + numero(prob)
                    + "(1-"
                    + numero(prob)
                    + ")"
                    for i, (b, prob) in enumerate(
                        zip(parametros["b"], e["probabilidades"], strict=True)
                    )
                ]
            )
            substituicao_grad = alinhado(
                [
                    r"\partial_{p_"
                    + str(i + 1)
                    + "}F="
                    + numero(q)
                    + "["
                    + numero(prob)
                    + "+("
                    + numero(preco)
                    + "-"
                    + numero(c)
                    + ")("
                    + numero(dp)
                    + ")]"
                    for i, (q, prob, preco, c, dp) in enumerate(
                        zip(
                            parametros["q"],
                            e["probabilidades"],
                            e["precos"],
                            parametros["c"],
                            e["derivada_probabilidade"],
                            strict=True,
                        )
                    )
                ]
            )
        return [
            quadro(
                "Vetor de preços",
                r"p=\ell+\Delta p\odot u",
                "u=" + vetor(e["u"]),
                "p=" + vetor(e["precos"]),
                "gradiente",
            ),
            quadro(
                "Probabilidades de aceite",
                r"P_i=\sigma(a_i+b_i p_i)",
                "p=" + vetor(e["precos"]),
                "P=" + vetor(e["probabilidades"]),
                "probabilidade",
            ),
            quadro(
                "Contribuição e carga esperadas",
                r"F=\sum_i q_i(p_i-c_i)P_i,\quad L=AP",
                "L=" + vetor(e["carga_h"]),
                "F=" + numero(e["contribuicao_esperada_brl"]),
                "objetivo",
            ),
            quadro(
                "Violações normalizadas",
                r"g_j=(L_j-B_j)/s_j,\quad v_j=\max(g_j,0)",
                "g=" + vetor(e["g"]),
                r"\max_j[L_j-B_j]_+=" + numero(e["violacao_maxima_h"]),
                "capacidade",
            ),
            quadro(
                "Função penalizada",
                r"J_\rho=-F/S_F+\rho v^Tv",
                r"\rho=" + numero(d["rho"]),
                "J=" + numero(e["J"]),
                "penalidade",
            ),
            quadro(
                "Derivada da probabilidade",
                r"P_i'=b_iP_i(1-P_i)",
                substituicao_prob,
                "P'=" + vetor(e["derivada_probabilidade"]),
                "derivar",
            ),
            quadro(
                "Gradiente da contribuição",
                r"\partial F/\partial p_i=q_i[P_i+(p_i-c_i)P_i']",
                substituicao_grad,
                r"\nabla_pF=" + vetor(e["gradiente_F"]),
                "derivar",
            ),
            quadro(
                "Gradiente da penalidade",
                r"\nabla_pR=2\rho P'\odot A^T(v/s)",
                r"\rho=" + numero(d["rho"]),
                r"\nabla_pR=" + vetor(e["gradiente_penalidade_p"]),
                "derivar",
            ),
            quadro(
                "Regra da cadeia e parada na caixa",
                r"\nabla_uJ=(-\nabla_pF/S_F+\nabla_pR)\odot\Delta p",
                r"\nabla_uJ=" + vetor(e["gradiente_J_u"]),
                r"\|u-\Pi_{[0,1]}(u-\nabla J)\|_\infty=" + numero(d["norma"]),
                "parada",
            ),
        ]
    if t == "armijo":
        return [
            quadro(
                "Busca linear de Armijo",
                r"J(u^+)\leq J(u)+c\nabla J^T(u^+-u)",
                r"\alpha="
                + numero(d["passo"])
                + r",\quad J(u^+)="
                + numero(d["valor_novo"]),
                numero(d["valor_novo"])
                + r"\leq"
                + numero(d["limite"])
                + r"\quad\mathrm{"
                + ("aceito" if d["aceito"] else "reduzir passo")
                + "}",
                "armijo",
            )
        ]
    if t == "atualizacao":
        return [
            quadro(
                "Projeção e atualização",
                r"u^+=\Pi_{[0,1]}(u-\alpha\nabla_uJ)",
                "u=" + vetor(d["u"]) + r",\quad\alpha=" + numero(d["passo"]),
                "u^+=" + vetor(d["novo"]),
                "atualizar",
            )
        ]
    if t == "vizinho":
        e, v = d["estado"], d["estado_vizinho"]
        return [
            quadro(
                "Solução atual e vizinha",
                r"u_i^{viz}=\Pi_{[0,1]}(u_i+\epsilon),\quad\epsilon\sim U(-0.12,0.12)",
                "p=" + vetor(e["precos"]),
                r"p^{viz}=" + vetor(v["precos"]),
                "vizinho",
            ),
            quadro(
                "Temperatura e função penalizada",
                r"\Delta J=J(u^{viz})-J(u)",
                "J="
                + numero(d["valor"])
                + r",\quad J^{viz}="
                + numero(d["valor_novo"]),
                r"T="
                + numero(d["temperatura"])
                + r",\quad\Delta J="
                + numero(d["delta"]),
                "avaliar",
            ),
            quadro(
                "Teste de aceitação",
                r"\alpha=\min\{1,e^{-\Delta J/T}\},\quad r\sim U(0,1)\ (\Delta J>0)",
                r"\alpha="
                + numero(d["prob_aceitacao"])
                + r",\quad r="
                + (
                    numero(d["sorteio"])
                    if d["sorteio"] is not None
                    else r"\mathrm{dispensado}"
                ),
                r"\mathrm{"
                + (
                    r"Piora\ aceita"
                    if d["aceito"] and d["delta"] > 0
                    else "Aceito" if d["aceito"] else "Rejeitado"
                )
                + "}",
                "aceitar",
            ),
            quadro(
                "Melhor solução viável antes do movimento",
                r"p^{best}=\arg\max_{p\ viavel\ visitado}F(p)",
                r"p^{best}=" + vetor(d["melhor_precos"]),
                r"F^{best}=" + numero(d["melhor_F"]),
                "melhor",
            ),
        ]
    if t == "resfriamento":
        return [
            quadro(
                "Resfriamento efetivamente aplicado",
                r"T^+=0.96T,\quad T>T_{min}",
                r"T_{min}=10^{-6}",
                r"T^+=" + numero(d["temperatura"]),
                "resfriar",
            )
        ]
    if t == "reparo":
        return [
            quadro(
                "Reparo explícito de viabilidade",
                r"p(t)=p+t(h-p),\quad t\in[0,1]",
                "t="
                + numero(d["fracao"])
                + r",\quad[a,b]=["
                + numero(d["esquerda"])
                + ","
                + numero(d["direita"])
                + "]",
                "p(t)="
                + vetor(d["precos"])
                + r"\quad\mathrm{"
                + ("viavel" if d["viavel"] else "inviavel")
                + "}",
                "reparar",
            )
        ]
    if t == "reparo_concluido":
        return [
            quadro(
                "Reparo concluído após 45 bisseções",
                r"p^{rep}=p+t(h-p)",
                "t=" + numero(d["fracao"]),
                r"p^{rep}=" + vetor(d["precos"]),
                "reparar",
            )
        ]
    if t == "reparo_dispensado":
        return [
            quadro(
                "Inicialização ou reparo",
                r"AP(p)\leq B",
                "p=" + vetor(d["precos"]),
                r"\mathrm{Reparo\ dispensado:\ vetor\ ja\ viavel}",
                "reparar",
            )
        ]
    if t == "penalidade":
        return [
            quadro(
                "Coeficiente de penalização",
                r"J_\rho=-F/S_F+\rho\|[g]_+\|^2",
                "u=" + vetor(d["u"]),
                r"\rho=" + numero(d["rho"]),
                "penalidade",
            )
        ]
    if t == "parada_etapa":
        return [
            quadro(
                "Critério da etapa",
                r"\|u-\Pi(u-\nabla J)\|_\infty\leq10^{-4}",
                r"\mathrm{" + d["criterio"].replace("_", r"\ ") + "}",
                "" if "norma" not in d else numero(d["norma"]),
                "parada",
            )
        ]
    if t == "final":
        r = d["resultado"]
        return [
            quadro(
                "Melhor solução viável retornada",
                r"\max F(p)\quad\mathrm{entre\ os\ candidatos\ viaveis\ visitados}",
                "p^*=" + vetor(r["precos"]),
                r"F(p^*)="
                + numero(r["contribuicao_esperada_brl"])
                + r",\quad\mathrm{"
                + r["status"].replace("_", r"\ ")
                + "}",
                "final",
            )
        ]
    return []


def instancias(snapshot, preditor, pasta):
    pequena = json.loads((Path(pasta) / "referencia-pequena.json").read_text())[
        "carteira"
    ]
    ativa = json.loads(json.dumps(pequena))
    ativa["carteira_id"] = "auditoria-capacidade-ativa"
    ativa["cenario"] = "auditoria_interativa"
    p = Problema(ativa, snapshot, preditor, snapshot["configuracao"])
    individual = otimizar_individual(p)
    j = int(np.argmax(p.A.sum(axis=1)))
    fator = 1.12 * p.B[j] / individual["carga_h"][j]
    for c in ativa["cotacoes"]:
        c["quantidade"] = max(1, int(round(c["quantidade"] * fator)))
    p = Problema(ativa, snapshot, preditor, snapshot["configuracao"])
    if p.diagnosticar() or otimizar_individual(p)["viavel"]:
        raise ValueError(
            "Instância ativa não apresenta competição viável pelo recurso."
        )
    return {"grade": pequena, "ativa": ativa}


class Auditorias:
    def __init__(self, pasta=None):
        self.pasta = Path(
            pasta or os.getenv("PASTA_AUDITORIAS_OS", "/dados/otimizacao/auditorias")
        )
        self.processo = uuid4().hex
        self.vaga = Semaphore(1)
        self.lock = Lock()

    def caminho(self, identificacao):
        if len(identificacao) != 32 or any(
            c not in "0123456789abcdef" for c in identificacao
        ):
            raise FileNotFoundError("Auditoria não encontrada.")
        pasta = self.pasta / identificacao
        if not (pasta / "execucao.json").exists():
            raise FileNotFoundError("Auditoria não encontrada.")
        return pasta

    def gravar(self, pasta, metadados):
        temporario = pasta / "execucao.tmp"
        temporario.write_bytes(serializar(metadados))
        temporario.replace(pasta / "execucao.json")

    def consultar(self, identificacao):
        d = json.loads((self.caminho(identificacao) / "execucao.json").read_text())
        if d["status"] == "executando" and d["processo"] != self.processo:
            d["status"] = "interrompida"
        return d

    def listar(self):
        if not self.pasta.exists():
            return []
        return [
            {k: d[k] for k in ["execucao_id", "status", "metodo", "criada_em"]}
            for d in [
                self.consultar(p.name)
                for p in sorted(
                    self.pasta.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True
                )[:50]
                if p.is_dir() and (p / "execucao.json").exists()
            ]
        ]

    def eventos(self, identificacao, inicio=0, limite=200):
        from itertools import islice

        arquivo = self.caminho(identificacao) / "eventos.jsonl"
        if not arquivo.exists():
            return []
        with self.lock, arquivo.open() as f:
            return [json.loads(l) for l in islice(f, inicio, inicio + limite)]

    def iniciar(self, problema, metodo, semente, conferir, origens=None):
        from datetime import datetime, timezone

        if (
            len(problema.q) > 2
            or len({c.maquina_id for c in problema.carteira.cotacoes}) != 1
        ):
            raise ValueError("Auditoria admite uma ou duas cotações no mesmo recurso.")
        if problema.diagnosticar():
            raise ValueError("Instância inviável nos limites de preço.")
        if not self.vaga.acquire(blocking=False):
            raise RuntimeError("Uma auditoria está em execução. Aguarde sua conclusão.")
        try:
            identificacao = uuid4().hex
            pasta = self.pasta / identificacao
            pasta.mkdir(parents=True)
            inicial = referencia_markup(problema)
            metadados = {
                "execucao_id": identificacao,
                "status": "executando",
                "processo": self.processo,
                "criada_em": datetime.now(timezone.utc).isoformat(),
                "metodo": metodo,
                "semente": semente,
                "carteira": problema.carteira.model_dump(),
                "configuracao": problema.config,
                "modelo_sha256": problema.preditor.metadados["modelo_sha256"],
                "modelo_id": problema.preditor.metadados["modelo_id"],
                "origens": origens or {},
                "codigo_sha256": {
                    nome: hashlib.sha256(
                        Path(__file__).with_name(nome).read_bytes()
                    ).hexdigest()
                    for nome in ["algoritmos.py", "modelagem.py", "auditoria.py"]
                },
                "parametros": {
                    "a": problema.a.tolist(),
                    "b": problema.b.tolist(),
                    "q": problema.q.tolist(),
                    "c": problema.c.tolist(),
                    "cpv": problema.cpv.tolist(),
                    "A": problema.A.tolist(),
                    "B": problema.B.tolist(),
                    "inferior": problema.inferior.tolist(),
                    "superior": problema.superior.tolist(),
                    "escala_F": problema.escala_F,
                    "escala_h": problema.escala_h.tolist(),
                },
                "inicial_markup": problema.avaliar(inicial),
                "precos_markup": inicial.tolist(),
                "eventos": 0,
                "benchmark_cientifico": False,
            }
            self.gravar(pasta, metadados)
            Thread(
                target=self.executar,
                args=(pasta, metadados, problema, metodo, semente, conferir),
                daemon=True,
            ).start()
            return metadados
        except Exception:
            self.vaga.release()
            raise

    def executar(self, pasta, metadados, problema, metodo, semente, conferir):
        contador = 0
        try:
            with (pasta / "eventos.jsonl").open("w", buffering=1) as f:

                def observar(tipo, **dados):
                    nonlocal contador
                    if tipo in {"gradiente", "vizinho", "resfriamento", "atualizacao"}:
                        dados["estado"] = estado(
                            problema, problema.precos(dados["u"]), dados.get("rho", 0)
                        )
                    if tipo == "vizinho":
                        dados["estado_vizinho"] = estado(
                            problema, problema.precos(dados["vizinho"]), dados["rho"]
                        )
                    if (
                        tipo in {"gradiente", "vizinho"}
                        and "inicial_algoritmo" not in metadados
                    ):
                        metadados["inicial_algoritmo"] = dados["estado"]
                    evento = {"sequencia": contador, "tipo": tipo, "dados": dados}
                    with self.lock:
                        f.write(
                            json.dumps(evento, ensure_ascii=False, allow_nan=False)
                            + "\n"
                        )
                    contador += 1

                observar("formulacao", quadros=formulacao(problema))
                algoritmo = (
                    gradiente_penalidades
                    if metodo == "gradiente"
                    else simulated_annealing
                )
                r = (
                    algoritmo(problema, observar=observar)
                    if metodo == "gradiente"
                    else algoritmo(problema, semente, observar=observar)
                )
                verificacao = conferir(problema, r["precos"])
                r.pop("historico", None)
                observar("final", resultado=r)
            referencias = [referencia_slsqp(problema)]
            grade = None
            if len(problema.q) == 2:
                referencias.append(busca_grade(problema, 121))
                pontos = np.linspace(0, 1, 41)
                grade = {
                    "x": problema.precos([0, 0])[0] + problema.amplitude[0] * pontos,
                    "y": problema.precos([0, 0])[1] + problema.amplitude[1] * pontos,
                    "pontos": [],
                }
                for y in grade["y"]:
                    for x in grade["x"]:
                        m = problema.avaliar([x, y])
                        grade["pontos"].append(
                            {
                                "x": float(x),
                                "y": float(y),
                                "F": m["contribuicao_esperada_brl"],
                                "viavel": m["viavel"],
                            }
                        )
                grade["x"], grade["y"] = grade["x"].tolist(), grade["y"].tolist()
            m = problema.avaliar(r["precos"])
            ativos = [
                c.maquina_id
                for j, c in enumerate(problema.capacidades)
                if np.any(problema.A[j])
                and abs(m["carga_h"][j] - problema.B[j])
                <= problema.config["tolerancia_viabilidade_h"]
            ]
            limites = [
                {
                    "cotacao_id": c.cotacao_id,
                    "piso": bool(abs(r["precos"][i] - problema.inferior[i]) <= 1e-8),
                    "teto": bool(abs(r["precos"][i] - problema.superior[i]) <= 1e-8),
                }
                for i, c in enumerate(problema.carteira.cotacoes)
            ]
            metadados.update(
                status="concluida",
                resultado=r,
                referencias=[
                    {k: v for k, v in ref.items() if k != "historico"}
                    for ref in referencias
                ],
                grade=grade,
                restricoes_ativas=ativos,
                limites_ativos=limites,
                verificacao_inferencia=verificacao,
                eventos_sha256=hashlib.sha256(
                    (pasta / "eventos.jsonl").read_bytes()
                ).hexdigest(),
            )
        except Exception as erro:
            metadados.update(status="falhou", erro=str(erro))
        finally:
            metadados["eventos"] = contador
            self.gravar(pasta, metadados)
            self.vaga.release()

    def csv(self, identificacao):
        saida = io.StringIO()
        escritor = csv.writer(saida)
        escritor.writerow(["sequencia", "tipo", "iteracao", "dados_json"])
        metadados = self.consultar(identificacao)
        escritor.writerow(
            [
                "",
                "parametros",
                "",
                json.dumps(
                    {
                        k: v
                        for k, v in metadados.items()
                        if k not in {"resultado", "grade", "referencias"}
                    },
                    ensure_ascii=False,
                ),
            ]
        )
        escritor.writerow(
            [
                "",
                "resultado",
                "",
                json.dumps(
                    {
                        k: metadados.get(k)
                        for k in [
                            "resultado",
                            "referencias",
                            "restricoes_ativas",
                            "limites_ativos",
                        ]
                    },
                    ensure_ascii=False,
                ),
            ]
        )
        arquivo = self.caminho(identificacao) / "eventos.jsonl"
        with self.lock, arquivo.open() as f:
            for linha in f:
                e = json.loads(linha)
                escritor.writerow(
                    [
                        e["sequencia"],
                        e["tipo"],
                        e["dados"].get("iteracao", ""),
                        json.dumps(e["dados"], ensure_ascii=False),
                    ]
                )
        return saida.getvalue()
