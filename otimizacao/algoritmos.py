from time import perf_counter

import numpy as np
from scipy.optimize import minimize


def reparar_para_teto(problema, precos, observar=None):
    p = np.clip(precos, problema.inferior, problema.superior)
    if problema.avaliar(p)["viavel"]:
        if observar:
            observar("reparo_dispensado", precos=p.tolist())
        return p
    if problema.diagnosticar():
        return None
    esquerda, direita = 0.0, 1.0
    # A carga decresce em cada preço. O segmento até o teto fornece um reparo viável.
    for etapa in range(45):
        meio = (esquerda + direita) / 2
        candidato = p + meio * (problema.superior - p)
        viavel = np.all(problema.A @ problema.probabilidades(candidato) <= problema.B)
        if observar:
            observar(
                "reparo",
                etapa=etapa,
                esquerda=esquerda,
                direita=direita,
                fracao=meio,
                precos=candidato.tolist(),
                viavel=bool(viavel),
            )
        if viavel:
            direita = meio
        else:
            esquerda = meio
    reparado = p + direita * (problema.superior - p)
    if observar:
        observar(
            "reparo_concluido", fracao=direita, precos=reparado.tolist(), iteracoes=45
        )
    return reparado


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


def gradiente_penalidades(problema, inicial=None, observar=None):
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
        problema, referencia_markup(problema) if inicial is None else inicial, observar
    )
    u = np.clip(problema.normalizar(inicial), 0, 1)
    melhor = inicial.copy()
    melhor_F = problema.avaliar(melhor)["contribuicao_esperada_brl"]
    historico = []
    iteracao = 0
    status = "limite_iteracoes"
    for rho in parametros["penalidades"]:
        if observar:
            observar("penalidade", rho=rho, u=u.tolist(), iteracao=iteracao)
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
            if observar:
                observar(
                    "gradiente",
                    iteracao=iteracao,
                    rho=rho,
                    u=u.tolist(),
                    valor=valor,
                    gradiente=grad.tolist(),
                    norma=norma,
                    melhor_precos=melhor.tolist(),
                    melhor_F=melhor_F,
                )
            if norma <= parametros["tolerancia"]:
                status = "estacionariedade_caixa"
                if observar:
                    observar(
                        "parada_etapa", iteracao=iteracao, criterio=status, norma=norma
                    )
                break
            passo = parametros["passo_inicial"]
            for _ in range(50):
                novo = np.clip(u - passo * grad, 0, 1)
                valor_novo, _ = problema.penalizada(novo, rho)
                limite = valor + parametros["armijo"] * np.dot(grad, novo - u)
                if observar:
                    observar(
                        "armijo",
                        iteracao=iteracao,
                        rho=rho,
                        passo=passo,
                        u=u.tolist(),
                        novo=novo.tolist(),
                        valor=valor,
                        valor_novo=valor_novo,
                        limite=float(limite),
                        aceito=bool(valor_novo <= limite),
                    )
                if valor_novo <= limite:
                    break
                passo *= parametros["reducao_passo"]
            else:
                status = "busca_linear_sem_passo"
                if observar:
                    observar("parada_etapa", iteracao=iteracao, criterio=status)
                break
            if observar:
                observar(
                    "atualizacao",
                    iteracao=iteracao,
                    u=u.tolist(),
                    novo=novo.tolist(),
                    passo=passo,
                    rho=rho,
                )
            u = novo
            iteracao += 1
        candidato = reparar_para_teto(problema, problema.precos(u), observar)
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


def simulated_annealing(problema, semente, inicial=None, observar=None):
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
        problema, referencia_markup(problema) if inicial is None else inicial, observar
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
            sorteio = None
            prob_aceitacao = 1.0 if delta <= 0 else float(np.exp(-delta / temperatura))
            if delta > 0:
                sorteio = float(rng.random())
            aceitar = delta <= 0 or sorteio < prob_aceitacao
            if observar:
                observar(
                    "vizinho",
                    iteracao=tentativas,
                    u=u.tolist(),
                    vizinho=vizinho.tolist(),
                    coordenada=int(i),
                    temperatura=temperatura,
                    valor=valor,
                    valor_novo=novo_J,
                    delta=delta,
                    prob_aceitacao=prob_aceitacao,
                    sorteio=sorteio,
                    aceito=bool(aceitar),
                    melhor_precos=melhor.tolist(),
                    melhor_F=melhor_F,
                    rho=cfg["penalidade"],
                )
            if aceitar:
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
        if observar:
            observar(
                "resfriamento",
                iteracao=tentativas,
                temperatura=temperatura,
                u=u.tolist(),
                melhor_precos=melhor.tolist(),
                melhor_F=melhor_F,
            )
    candidato = reparar_para_teto(
        problema, problema.precos(melhor_penalizado), observar
    )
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
