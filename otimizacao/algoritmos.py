from time import perf_counter

import numpy as np
from scipy.optimize import minimize


def reparar_para_teto(problema, precos):
    p = np.clip(precos, problema.inferior, problema.superior)
    if problema.avaliar(p)["viavel"]:
        return p
    if problema.diagnosticar():
        return None
    esquerda, direita = 0.0, 1.0
    # A carga decresce em cada preço. O segmento até o teto fornece um reparo viável.
    for _ in range(45):
        meio = (esquerda + direita) / 2
        candidato = p + meio * (problema.superior - p)
        if np.all(problema.A @ problema.probabilidades(candidato) <= problema.B):
            direita = meio
        else:
            esquerda = meio
    return p + direita * (problema.superior - p)


def referencia_markup(problema):
    return np.clip(
        problema.cpv * (1 + problema.config["markup_cpv"]),
        problema.inferior,
        problema.superior,
    )


def resultado(problema, metodo, precos, inicio, historico=None, **detalhes):
    return {
        "metodo": metodo,
        "precos": np.asarray(precos).tolist(),
        **problema.avaliar(precos),
        "tempo_s": perf_counter() - inicio,
        "historico": historico or [],
        **detalhes,
    }


def gradiente_penalidades(problema, inicial=None):
    inicio = perf_counter()
    diagnostico = problema.diagnosticar()
    if diagnostico:
        return {
            "metodo": "gradiente",
            "status": "inviavel",
            "diagnostico": diagnostico,
            "tempo_s": perf_counter() - inicio,
            "precos": None,
            "viavel": False,
            "historico": [],
        }
    parametros = problema.config["gradiente"]
    inicial = reparar_para_teto(
        problema, referencia_markup(problema) if inicial is None else inicial
    )
    u = np.clip(problema.normalizar(inicial), 0, 1)
    melhor = inicial.copy()
    melhor_F = problema.avaliar(melhor)["contribuicao_esperada_brl"]
    historico = []
    iteracao = 0
    status = "limite_iteracoes"
    for rho in parametros["penalidades"]:
        for _ in range(parametros["iteracoes_por_penalidade"]):
            valor, grad = problema.penalizada(u, rho)
            norma = float(np.max(np.abs(u - np.clip(u - grad, 0, 1))))
            p = problema.precos(u)
            metricas = problema.avaliar(p)
            if metricas["viavel"] and metricas["contribuicao_esperada_brl"] > melhor_F:
                melhor, melhor_F = p.copy(), metricas["contribuicao_esperada_brl"]
            historico.append(
                {
                    "iteracao": iteracao,
                    "rho": rho,
                    "penalizada": valor,
                    "contribuicao_brl": metricas["contribuicao_esperada_brl"],
                    "violacao_h": metricas["violacao_maxima_h"],
                    "norma_caixa": norma,
                    "melhor_viavel_brl": melhor_F,
                }
            )
            if norma <= parametros["tolerancia"]:
                status = "estacionariedade_caixa"
                break
            passo = parametros["passo_inicial"]
            for _ in range(50):
                novo = np.clip(u - passo * grad, 0, 1)
                valor_novo, _ = problema.penalizada(novo, rho)
                if valor_novo <= valor + parametros["armijo"] * np.dot(grad, novo - u):
                    break
                passo *= parametros["reducao_passo"]
            else:
                status = "busca_linear_sem_passo"
                break
            u = novo
            iteracao += 1
        candidato = reparar_para_teto(problema, problema.precos(u))
        f = problema.avaliar(candidato)["contribuicao_esperada_brl"]
        if f > melhor_F:
            melhor, melhor_F = candidato, f
        if (
            norma <= parametros["tolerancia"]
            and problema.avaliar(problema.precos(u))["viavel"]
        ):
            break
    bruto = problema.avaliar(problema.precos(u))
    return resultado(
        problema,
        "gradiente",
        melhor,
        inicio,
        historico,
        status=status,
        iteracoes=iteracao,
        rho_final=rho,
        norma_final_caixa=norma,
        violacao_iterado_final_h=bruto["violacao_maxima_h"],
        contribuicao_iterado_final_brl=bruto["contribuicao_esperada_brl"],
        reparo_avaliado=True,
    )


def simulated_annealing(problema, semente, inicial=None):
    inicio = perf_counter()
    if problema.diagnosticar():
        return {
            "metodo": "annealing",
            "status": "inviavel",
            "diagnostico": problema.diagnosticar(),
            "tempo_s": perf_counter() - inicio,
            "precos": None,
            "viavel": False,
            "historico": [],
        }
    cfg = problema.config["annealing"]
    rng = np.random.default_rng(semente)
    inicial = reparar_para_teto(
        problema, referencia_markup(problema) if inicial is None else inicial
    )
    u = np.clip(problema.normalizar(inicial), 0, 1)
    valor, _ = problema.penalizada(u, cfg["penalidade"])
    melhor = inicial.copy()
    melhor_F = problema.avaliar(melhor)["contribuicao_esperada_brl"]
    melhor_penalizado, melhor_J = u.copy(), valor
    temperatura = cfg["temperatura_inicial"]
    historico, tentativas, aceitos = [], 0, 0
    while temperatura > cfg["temperatura_minima"]:
        for _ in range(cfg["tentativas_por_temperatura"]):
            vizinho = u.copy()
            i = rng.integers(len(u))
            vizinho[i] += rng.uniform(
                -cfg["amplitude_vizinhanca"], cfg["amplitude_vizinhanca"]
            )
            vizinho[i] = np.clip(vizinho[i], 0, 1)
            novo_J, _ = problema.penalizada(vizinho, cfg["penalidade"])
            delta = novo_J - valor
            tentativas += 1
            if delta <= 0 or rng.random() < np.exp(-delta / temperatura):
                u, valor = vizinho, novo_J
                aceitos += 1
                if valor < melhor_J:
                    melhor_penalizado, melhor_J = u.copy(), valor
                p = problema.precos(u)
                m = problema.avaliar(p)
                if m["viavel"] and m["contribuicao_esperada_brl"] > melhor_F:
                    melhor, melhor_F = p.copy(), m["contribuicao_esperada_brl"]
        m = problema.avaliar(problema.precos(u))
        historico.append(
            {
                "iteracao": tentativas,
                "temperatura": temperatura,
                "penalizada": valor,
                "contribuicao_brl": m["contribuicao_esperada_brl"],
                "violacao_h": m["violacao_maxima_h"],
                "melhor_viavel_brl": melhor_F,
            }
        )
        temperatura *= cfg["resfriamento"]
    candidato = reparar_para_teto(problema, problema.precos(melhor_penalizado))
    if problema.avaliar(candidato)["contribuicao_esperada_brl"] > melhor_F:
        melhor = candidato
    return resultado(
        problema,
        "annealing",
        melhor,
        inicio,
        historico,
        status="temperatura_minima",
        tentativas=tentativas,
        aceitos=aceitos,
        semente=semente,
        temperatura_final=temperatura,
        reparo_avaliado=True,
    )


def otimizar_individual(problema):
    inicio = perf_counter()
    inferior, superior = problema.inferior.copy(), problema.superior.copy()
    for _ in range(60):
        meio = (inferior + superior) / 2
        prob = problema.probabilidades(meio)
        sinal = 1 + (meio - problema.c) * problema.b * (1 - prob)
        inferior = np.where(sinal > 0, meio, inferior)
        superior = np.where(sinal <= 0, meio, superior)
    p = (inferior + superior) / 2
    return resultado(
        problema, "individual", p, inicio, status="raiz_derivada_com_limites"
    )


def referencia_slsqp(problema):
    inicio = perf_counter()
    if problema.diagnosticar():
        return {
            "metodo": "slsqp",
            "status": "inviavel",
            "precos": None,
            "viavel": False,
            "tempo_s": perf_counter() - inicio,
        }

    def objetivo(u):
        p = problema.precos(u)
        return (
            -np.sum(problema.q * (p - problema.c) * problema.probabilidades(p))
            / problema.escala_F
        )

    def capacidade(u):
        return (
            problema.B - problema.A @ problema.probabilidades(problema.precos(u))
        ) / problema.escala_h

    # A referência usa diferenças finitas independentes do gradiente implementado.
    res = minimize(
        objetivo,
        np.ones(len(problema.q)),
        method="SLSQP",
        bounds=[(0, 1)] * len(problema.q),
        constraints={"type": "ineq", "fun": capacidade},
        options={"ftol": 1e-10, "maxiter": 1000},
    )
    return resultado(
        problema,
        "slsqp",
        problema.precos(res.x),
        inicio,
        status=str(res.message),
        sucesso_numerico=bool(res.success),
        iteracoes=int(res.nit),
    )


def busca_grade(problema, pontos=101):
    if len(problema.q) != 2:
        raise ValueError("A referência em grade utiliza exatamente duas cotações.")
    inicio = perf_counter()
    melhor, f = None, -np.inf
    for a in np.linspace(0, 1, pontos):
        for b in np.linspace(0, 1, pontos):
            p = problema.precos([a, b])
            m = problema.avaliar(p)
            if m["viavel"] and m["contribuicao_esperada_brl"] > f:
                melhor, f = p, m["contribuicao_esperada_brl"]
    if melhor is None:
        return {
            "metodo": "grade",
            "status": "sem_ponto_viavel_na_grade",
            "viavel": False,
            "precos": None,
        }
    return resultado(
        problema,
        "grade",
        melhor,
        inicio,
        pontos_por_eixo=pontos,
        status="melhor_ponto_amostrado",
    )
