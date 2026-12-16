"use strict";
(() => {
  const cores = ["#b56643", "#527eac", "#57917b", "#a387c2", "#c49b43"];
  const nomes = {
    markup: "Markup fixo",
    markup_viavel: "Markup com ajuste de capacidade",
    individual: "Otimização individual",
    gradiente: "Gradiente com penalidades",
    annealing: "Simulated Annealing",
    slsqp: "SLSQP",
    grade: "Busca em grade",
  };
  const dinheiro = (v) => numero(v) + " BRL";
  const porcento = (v) => numero(v * 100, 2) + "%";
  let catalogo,
    clientes = new Map(),
    itens = [],
    editando = null,
    selecionados = new Set(),
    simulacao,
    recomendada,
    laboratorio,
    pedidoAuditoria;
  let areaAnterior = "precificacao",
    serialSimulacao = 0;
  async function api(caminho, corpo) {
    const r = await fetch(
      "/api/os/" + caminho,
      corpo === undefined
        ? {}
        : {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(corpo),
          },
    );
    const d = await r.json();
    if (!r.ok)
      throw Error(
        typeof d.detail === "string"
          ? d.detail
          : "Atributos inválidos. Confira quantidade, preço e seleção.",
      );
    return d;
  }
  async function acao(botao, estado, fn) {
    $(botao).disabled = true;
    try {
      await fn();
    } catch (e) {
      $(estado).textContent = e.message;
    } finally {
      $(botao).disabled = false;
    }
  }
  function area(nome) {
    ["industria", "precificacao", "laboratorio", "auditoria", "monitoramento"].forEach(
      (n) => ($("area-" + n).hidden = n !== nome),
    );
    document.querySelectorAll("[data-area]").forEach((b) => {
      if (b.dataset.area === nome) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
    });
    $("titulo-area").textContent = {
      industria: "Indústria e capacidade",
      monitoramento: "Monitoramento Industrial",
      precificacao: "Precificação comercial",
      laboratorio: "Laboratório de Otimização",
      auditoria: "Auditoria matemática",
    }[nome];
    if (nome !== "auditoria") areaAnterior = nome;
    location.hash = nome;
    if (nome === "laboratorio" && !laboratorio) carregarLaboratorio();
  }
  document
    .querySelectorAll("[data-area]")
    .forEach((b) => b.addEventListener("click", () => area(b.dataset.area)));
  const ns = "http://www.w3.org/2000/svg";
  function svgNo(tag, attrs = {}, conteudo) {
    const e = document.createElementNS(ns, tag);
    Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v));
    if (conteudo !== undefined) e.textContent = conteudo;
    return e;
  }
  function grafico(
    id,
    series,
    {
      marcas = [],
      xNome = "",
      yNome = "",
      y2Nome = "",
      dominioY,
      pontos = [],
    } = {},
  ) {
    const box = $(id),
      w = 700,
      h = 275,
      m = { l: 62, r: 54, t: 25, b: 43 };
    box.replaceChildren();
    const dadosSeries = series.flatMap((s) => s.pontos);
    if (!dadosSeries.length) {
      box.append(texto("p", "Sem trajetória disponível.", "muted fonte"));
      return;
    }
    let xmin = Math.min(...dadosSeries.map((p) => p[0])),
      xmax = Math.max(...dadosSeries.map((p) => p[0]));
    if (xmax === xmin) xmax = xmin + 1;
    const faixa = series
      .filter((s) => !s.segundo)
      .flatMap((s) => s.pontos.map((p) => p[1]));
    let ymin = dominioY ? dominioY[0] : Math.min(...faixa),
      ymax = dominioY ? dominioY[1] : Math.max(...faixa);
    if (!Number.isFinite(ymin)) {
      ymin = 0;
      ymax = 1;
    }
    if (ymax === ymin) ymax = ymin + 1;
    const X = (x) => m.l + ((x - xmin) / (xmax - xmin)) * (w - m.l - m.r),
      Y = (y, segundo = false) =>
        h - m.b - (segundo ? y : (y - ymin) / (ymax - ymin)) * (h - m.b - m.t);
    const svg = svgNo("svg", {
      viewBox: `0 0 ${w} ${h}`,
      role: "img",
      "aria-label": xNome + " / " + yNome,
    });
    for (let i = 0; i <= 4; i++) {
      const xx = xmin + ((xmax - xmin) * i) / 4,
        yy = ymin + ((ymax - ymin) * i) / 4;
      svg.append(
        svgNo("line", {
          x1: m.l,
          y1: Y(yy),
          x2: w - m.r,
          y2: Y(yy),
          class: "eixo",
        }),
      );
      svg.append(
        svgNo(
          "text",
          { x: m.l - 7, y: Y(yy) + 4, "text-anchor": "end" },
          numero(yy, Math.abs(ymax) > 100 ? 0 : 2),
        ),
      );
      svg.append(
        svgNo(
          "text",
          { x: X(xx), y: h - 23, "text-anchor": "middle" },
          numero(xx, xmax > 100 ? 0 : 2),
        ),
      );
      if (y2Nome)
        svg.append(
          svgNo(
            "text",
            { x: w - m.r + 8, y: Y(i / 4, true) + 4 },
            numero(i * 25, 0) + "%",
          ),
        );
    }
    svg.append(
      svgNo("text", { x: m.l, y: 12 }, yNome),
      svgNo("text", { x: w - m.r, y: 12, "text-anchor": "end" }, y2Nome),
      svgNo("text", { x: w / 2, y: h - 3, "text-anchor": "middle" }, xNome),
    );
    series.forEach((s, i) => {
      svg.append(
        svgNo("path", {
          d: s.pontos
            .map((p, j) => (j ? "L" : "M") + X(p[0]) + "," + Y(p[1], s.segundo))
            .join(" "),
          fill: "none",
          stroke: s.cor || cores[i % cores.length],
          "stroke-width": 2,
          "stroke-dasharray": s.tracejado ? "5 4" : "none",
        }),
      );
    });
    marcas.forEach((m, i) => {
      if (m.valor < xmin || m.valor > xmax) return;
      svg.append(
        svgNo("line", {
          x1: X(m.valor),
          y1: 25,
          x2: X(m.valor),
          y2: h - 43,
          stroke: m.cor || cores[i],
          "stroke-dasharray": "3 4",
          opacity: 0.8,
        }),
      );
    });
    pontos.forEach((p) =>
      svg.append(
        svgNo("circle", { cx: X(p[0]), cy: Y(p[1]), r: 4, fill: cores[0] }),
      ),
    );
    box.append(svg);
  }
  function legenda(id, linhas) {
    $(id).replaceChildren(
      ...linhas.map(([t, c]) => {
        const e = texto("span", t);
        e.style.setProperty("--cor", c);
        return e;
      }),
    );
  }
  function valores(id, linhas) {
    $(id).replaceChildren(
      ...linhas.map(([nome, valor]) => {
        const d = texto("div", "", "valor");
        d.append(texto("span", nome), texto("strong", valor));
        return d;
      }),
    );
  }
  function metricas(id, linhas) {
    $(id).replaceChildren(
      ...linhas.map(([nome, valor]) => {
        const d = texto("div", "", "metrica");
        d.append(texto("span", nome), texto("strong", valor));
        return d;
      }),
    );
  }
  function semente(id) {
    const n = Number($(id).value);
    if (!Number.isInteger(n) || n < 0 || n > 4294967295)
      throw Error("Semente deve ser um inteiro entre 0 e 4294967295.");
    return n;
  }
  function pedido(lista) {
    return {
      itens: lista,
      metodo: $("metodo-comercial").value,
      semente: semente("semente-comercial"),
    };
  }
  function itemAtual() {
    const quantidade = Number($("quantidade").value),
      preco = Number($("preco-proposto").value);
    if (!Number.isInteger(quantidade) || quantidade < 1 || quantidade > 5000)
      throw Error("Quantidade deve estar entre 1 e 5.000 unidades.");
    if (!Number.isFinite(preco) || preco <= 0)
      throw Error("Informe um preço positivo.");
    return {
      cotacao_id: editando || "COT-" + crypto.randomUUID().slice(0, 8),
      cliente_id: $("cliente").value,
      sku: $("produto").value,
      unidade_fabril_id: $("unidade").value,
      maquina_id: $("recurso").value,
      quantidade,
      preco_proposto: preco,
    };
  }
  async function buscarClientes() {
    const consulta = $("busca-cliente").value,
      anterior = $("cliente").value;
    const d = await api("comercial/catalogo?q=" + encodeURIComponent(consulta));
    if ($("busca-cliente").value !== consulta) return;
    d.clientes.forEach((c) => clientes.set(c.cliente_id, c));
    $("cliente").replaceChildren(
      ...d.clientes.map(
        (c) => new Option(c.cliente_id + " · " + c.nome, c.cliente_id),
      ),
    );
    if (d.clientes.some((c) => c.cliente_id === anterior))
      $("cliente").value = anterior;
    $("contexto-comercial").textContent =
      `${d.total_clientes.toLocaleString("pt-BR")} clientes na base · ${d.encontrados} correspondências (até 40 exibidas) · corte ${d.instante_decisao} · horizonte ${d.horizonte_inicio} a ${d.horizonte_fim}.`;
    perfilCliente();
  }
  function perfilCliente() {
    const c = clientes.get($("cliente").value);
    $("perfil-cliente").textContent = c
      ? c.segmento +
        (c.key_account ? " · Key Account" : "") +
        " · histórico anterior: " +
        (c.historico_aceite == null
          ? "indisponível"
          : porcento(c.historico_aceite))
      : "Nenhum cliente encontrado.";
  }
  function unidades() {
    const sku = $("produto").value;
    const anterior = $("unidade").value;
    $("unidade").replaceChildren(
      ...[
        ...new Set(
          catalogo.recursos
            .filter((r) => r.sku === sku)
            .map((r) => r.unidade_fabril_id),
        ),
      ].map((v) => new Option(v, v)),
    );
    if ([...$("unidade").options].some((o) => o.value === anterior))
      $("unidade").value = anterior;
    recursos();
    $("preco-proposto").value = catalogo.referencias[sku].toFixed(2);
  }
  function recursos() {
    const rs = catalogo.recursos.filter(
      (r) =>
        r.sku === $("produto").value &&
        r.unidade_fabril_id === $("unidade").value,
    );
    $("recurso").replaceChildren(
      ...rs.map((r) => new Option(r.maquina_id, r.maquina_id)),
    );
  }
  let temporizador;
  function agendar() {
    clearTimeout(temporizador);
    recomendada = null;
    temporizador = setTimeout(
      () =>
        simular().catch((e) => ($("estado-comercial").textContent = e.message)),
      400,
    );
  }
  async function simular() {
    const seq = ++serialSimulacao,
      item = itemAtual();
    $("estado-comercial").textContent =
      "Consultando inferência e avaliando o preço...";
    const d = await api("comercial/simular", pedido([item]));
    if (seq !== serialSimulacao) return;
    simulacao = d;
    const r = d.itens[0];
    desenharCurva();
    metricas("indicadores-preco", [
      ["Aceite", porcento(r.probabilidade)],
      ["Margem sobre receita", porcento(r.margem)],
      ["Receita esperada", dinheiro(r.faturamento_esperado)],
      ["Contribuição esperada", dinheiro(r.contribuicao_esperada)],
    ]);
    valores("base-economica", [
      ["CPV / unidade", dinheiro(r.cpv)],
      ["Incremental / unidade", dinheiro(r.incremental)],
      ["Margem mínima", porcento(r.margem_minima)],
      ["Preço mínimo", dinheiro(r.preco_minimo)],
      ["Referência de mercado", dinheiro(r.preco_referencia)],
      ["Preço tradicional", dinheiro(r.preco_tradicional)],
      ["Teto comercial", dinheiro(r.preco_maximo)],
      [
        "Residual do recurso",
        numero(r.capacidade.capacidade_residual_h, 3) + " h",
      ],
      ["Carga desta cotação", numero(r.carga_esperada_h, 3) + " h"],
    ]);
    $("composicao-preco").replaceChildren(
      ...[
        ["Material", r.composicao.material_brl_un],
        ["MOD", r.composicao.mod_brl_un],
        ["Energia", r.composicao.energia_brl_un],
        ["CIF", r.composicao.cif_brl_un],
      ].map(([n, v]) => texto("span", n + ": " + dinheiro(v))),
    );
    $("rastro-preco").textContent =
      "Histórico anterior: " +
      (r.historico_aceite == null
        ? "não disponível, imputação do pipeline preservada"
        : porcento(r.historico_aceite) +
          ", último desfecho " +
          r.ultimo_desfecho_historico) +
      ". Dataset Gold " +
      catalogo.dataset_gold.slice(0, 16) +
      "…";
    $("estado-comercial").textContent = d.avaliacao.viavel
      ? "Preço viável no contrato. Probabilidade conferida em SD."
      : "Simulação fora das restrições. Violação de preço: " +
        dinheiro(d.avaliacao.violacao_preco_brl) +
        "; capacidade: " +
        numero(d.avaliacao.violacao_maxima_h, 6) +
        " h.";
  }
  function desenharCurva() {
    if (!simulacao) return;
    const r = simulacao.itens[0];
    const marcas = [
      { nome: "Mínimo", valor: r.preco_minimo, cor: cores[4] },
      { nome: "Tradicional", valor: r.preco_tradicional, cor: cores[3] },
      { nome: "Simulado", valor: r.preco_simulado, cor: cores[0] },
    ];
    if (recomendada != null)
      marcas.push({ nome: "Recomendado", valor: recomendada, cor: cores[2] });
    grafico(
      "curva-preco",
      [
        {
          pontos: r.curva.map((p) => [p.preco, p.contribuicao]),
          cor: cores[0],
        },
        {
          pontos: r.curva.map((p) => [p.preco, p.probabilidade]),
          segundo: true,
          cor: cores[1],
        },
      ],
      {
        marcas,
        xNome: "Preço (BRL/un)",
        yNome: "Contribuição (BRL)",
        y2Nome: "Aceite",
      },
    );
    legenda("legenda-preco", [
      ["Contribuição", cores[0]],
      ["Aceite", cores[1]],
      ...marcas.map((m) => [m.nome + ": " + numero(m.valor), m.cor]),
    ]);
  }
  function renderCarteira() {
    tabela(
      "carteira-comercial",
      [
        "Auditar",
        "Cotação",
        "Cliente",
        "SKU / fábrica / recurso",
        "Quantidade",
        "Proposto",
        "Ações",
      ],
      itens.map((i) => [
        "",
        i.cotacao_id,
        i.cliente_id,
        i.sku + " / " + i.unidade_fabril_id + " / " + i.maquina_id,
        numero(i.quantidade, 0),
        dinheiro(i.preco_proposto),
        "",
      ]),
    );
    [...$("carteira-comercial").tBodies[0].rows].forEach((tr, j) => {
      const item = itens[j],
        check = document.createElement("input");
      check.type = "checkbox";
      check.checked = selecionados.has(item.cotacao_id);
      check.setAttribute("aria-label", "Auditar " + item.cotacao_id);
      check.onchange = () =>
        check.checked
          ? selecionados.add(item.cotacao_id)
          : selecionados.delete(item.cotacao_id);
      tr.cells[0].append(check);
      const editar = texto("button", "Editar", "secundario");
      editar.onclick = () => editarItem(item);
      const remover = texto("button", "Remover", "secundario");
      remover.onclick = () => {
        itens = itens.filter((i) => i.cotacao_id !== item.cotacao_id);
        selecionados.delete(item.cotacao_id);
        $("recomendacao-carteira").hidden = true;
        renderCarteira();
      };
      tr.cells[6].append(editar, remover);
    });
    $("estado-carteira").textContent = itens.length + " cotação(ões).";
  }
  function editarItem(i) {
    editando = i.cotacao_id;
    $("modo-edicao").textContent = "Editando " + i.cotacao_id;
    if (![...$("cliente").options].some((o) => o.value === i.cliente_id))
      $("cliente").append(
        new Option(
          i.cliente_id + " · " + clientes.get(i.cliente_id).nome,
          i.cliente_id,
        ),
      );
    $("cliente").value = i.cliente_id;
    $("produto").value = i.sku;
    unidades();
    $("unidade").value = i.unidade_fabril_id;
    recursos();
    $("recurso").value = i.maquina_id;
    $("quantidade").value = i.quantidade;
    $("preco-proposto").value = i.preco_proposto;
    $("adicionar-cotacao").textContent = "Salvar cotação";
    perfilCliente();
    agendar();
    $("area-precificacao").scrollIntoView({ behavior: "smooth" });
  }
  function comparacao(id, estrategias) {
    tabela(
      id,
      [
        "Método",
        "Contribuição (BRL)",
        "Receita (BRL)",
        "Aceite",
        "Sobrecarga simulada",
        "Tempo (s)",
        "Violação (h)",
        "Situação",
      ],
      estrategias.map((e) => [
        nomes[e.metodo],
        numero(e.contribuicao_esperada_brl),
        numero(e.faturamento_esperado_brl),
        porcento(e.probabilidade_media),
        e.sobrecarga_frequencia == null
          ? "Não calculada"
          : porcento(e.sobrecarga_frequencia),
        numero(e.tempo_s, 5),
        numero(e.violacao_maxima_h, 7),
        e.viavel ? "Viável na tolerância" : "Inviável",
      ]),
    );
  }
  function tabelaCapacidade(id, capacidade) {
    tabela(
      id,
      ["Fábrica", "Recurso", "Residual (h)", "Esperada (h)", "Utilização"],
      capacidade.map((c) => [
        c.unidade_fabril_id,
        c.maquina_id,
        numero(c.residual_h, 3),
        numero(c.carga_carteira_h, 3),
        c.utilizacao_residual == null
          ? "Indisponível"
          : porcento(c.utilizacao_residual),
      ]),
    );
  }
  async function recomendar(lista, individual = false) {
    if (!lista.length) throw Error("Adicione uma cotação à carteira.");
    const d = await api("comercial/recomendar", pedido(lista));
    if (d.status === "inviavel")
      throw Error(
        "Carteira inviável: " +
          d.diagnostico
            .map((d) => d.tipo + " " + (d.maquina_id || d.cotacao_id || ""))
            .join("; "),
      );
    if (individual) {
      recomendada = d.cotacoes[0].preco_recomendado;
      desenharCurva();
      $("estado-comercial").textContent =
        "Preço recomendado: " +
        dinheiro(recomendada) +
        ". " +
        nomes[d.metodo] +
        ", capacidade considerada.";
      return;
    }
    comparacao("comparacao-carteira", d.estrategias);
    tabelaCapacidade("capacidade-carteira", d.capacidade);
    tabela(
      "precos-carteira",
      [
        "Cotação",
        "Cliente",
        "Recurso",
        "Tradicional",
        "Recomendado",
        "Aceite",
        "Contribuição (BRL)",
      ],
      d.cotacoes.map((c) => [
        c.cotacao_id,
        c.cliente_id,
        c.maquina_id,
        numero(c.preco_tradicional),
        numero(c.preco_recomendado),
        porcento(c.probabilidade_aceite),
        numero(c.contribuicao_esperada_brl),
      ]),
    );
    $("recomendacao-carteira").hidden = false;
    $("estado-carteira").textContent =
      "Recomendação conjunta viável. A referência individual pode violar a capacidade compartilhada.";
  }
  $("busca-cliente").addEventListener("input", () => {
    clearTimeout(temporizador);
    temporizador = setTimeout(
      () =>
        buscarClientes()
          .then(agendar)
          .catch((e) => ($("estado-comercial").textContent = e.message)),
      250,
    );
  });
  $("cliente").onchange = () => {
    perfilCliente();
    agendar();
  };
  $("produto").onchange = () => {
    unidades();
    agendar();
  };
  $("unidade").onchange = () => {
    recursos();
    agendar();
  };
  ["recurso", "quantidade", "preco-proposto"].forEach((id) =>
    $(id).addEventListener("change", agendar),
  );
  $("simular-preco").onclick = () =>
    acao("simular-preco", "estado-comercial", simular);
  $("otimizar-cotacao").onclick = () =>
    acao("otimizar-cotacao", "estado-comercial", () =>
      recomendar([itemAtual()], true),
    );
  $("adicionar-cotacao").onclick = () => {
    try {
      const i = itemAtual();
      if (editando)
        itens = itens.map((v) => (v.cotacao_id === editando ? i : v));
      else itens.push(i);
      if (selecionados.size < 2) selecionados.add(i.cotacao_id);
      editando = null;
      $("modo-edicao").textContent = "Rascunho";
      $("adicionar-cotacao").textContent = "Adicionar à carteira";
      $("recomendacao-carteira").hidden = true;
      renderCarteira();
    } catch (e) {
      $("estado-comercial").textContent = e.message;
    }
  };
  $("otimizar-carteira").onclick = () =>
    acao("otimizar-carteira", "estado-carteira", () => recomendar(itens));
  async function carregarComercial() {
    try {
      catalogo = await api("comercial/catalogo");
      catalogo.clientes.forEach((c) => clientes.set(c.cliente_id, c));
      $("cliente").replaceChildren(
        ...catalogo.clientes.map(
          (c) => new Option(c.cliente_id + " · " + c.nome, c.cliente_id),
        ),
      );
      $("produto").replaceChildren(
        ...[...new Set(catalogo.recursos.map((r) => r.sku))].map(
          (s) =>
            new Option(
              s +
                " · " +
                ({
                  "SKU-100": "Resina base",
                  "SKU-200": "Composto polimérico",
                  "SKU-300": "Solvente técnico",
                }[s] || s),
              s,
            ),
        ),
      );
      unidades();
      perfilCliente();
      $("contexto-comercial").textContent =
        "Base sintética: " +
        catalogo.total_clientes.toLocaleString("pt-BR") +
        " clientes · corte " +
        catalogo.instante_decisao +
        " · horizonte " +
        catalogo.horizonte_inicio +
        " a " +
        catalogo.horizonte_fim +
        ".";
      await simular();
    } catch (e) {
      $("contexto-comercial").textContent = e.message;
    }
  }

  async function carregarLaboratorio() {
    try {
      laboratorio = await api("laboratorio");
      renderLaboratorio();
    } catch (e) {
      $("estado-os").textContent = e.message;
    }
  }
  function renderLaboratorio() {
    if (!laboratorio) return;
    const cenario = $("cenario-os").value,
      metodo = $("metodo-os").value,
      d = laboratorio.demonstracoes[cenario],
      r = d.estrategias.find((s) => s.metodo === metodo),
      res = laboratorio.resumo.filter((r) => r.cenario === cenario);
    tabela(
      "estrategias-os",
      [
        "Método",
        "Contribuição média (BRL)",
        "Desvio (BRL)",
        "Tempo médio (s)",
        "Sobrecarga",
        "Viáveis",
      ],
      res.map((r) => [
        nomes[r.metodo],
        numero(r.contribuicao_esperada_brl_mean),
        numero(r.contribuicao_esperada_brl_std),
        numero(r.tempo_s_mean, 5),
        porcento(r.sobrecarga_frequencia_mean),
        r.viaveis + "/" + r.execucoes,
      ]),
    );
    metricas("resumo-laboratorio", [
      ["Carteiras registradas", laboratorio.protocolo.carteiras],
      ["Comparações", laboratorio.protocolo.comparacoes],
      ["Falhas", laboratorio.protocolo.falhas.length],
      ["Método em foco", metodo === "gradiente" ? "Gradiente" : "Annealing"],
    ]);
    const hist = r.historico || [];
    grafico(
      "convergencia-lab",
      [
        {
          pontos: hist.map((h) => [h.iteracao, h.contribuicao_brl]),
          cor: cores[0],
        },
        {
          pontos: hist.map((h) => [h.iteracao, h.melhor_viavel_brl]),
          cor: cores[2],
          tracejado: true,
        },
      ],
      { xNome: "Iteração / tentativa", yNome: "Contribuição (BRL)" },
    );
    const recursos = catalogo
      ? [...catalogo.capacidade].sort((a, b) =>
          a.maquina_id.localeCompare(b.maquina_id),
        )
      : [];
    const cap = recursos
      .map((c, j) => ({
        ...c,
        residual_h: c.capacidade_residual_h,
        carga_carteira_h: r.carga_h[j],
        utilizacao_residual: r.utilizacao_residual[j],
      }))
      .sort((a, b) => a.maquina_id.localeCompare(b.maquina_id));
    tabelaCapacidade("capacidade-os", cap);
    grafico(
      "recursos-lab",
      [
        {
          pontos: cap.map((c, j) => [j + 1, c.utilizacao_residual || 0]),
          cor: cores[1],
        },
      ],
      {
        xNome: "Recurso (ordem da tabela)",
        yNome: "Carga / residual",
        dominioY: [
          0,
          Math.max(1.05, ...cap.map((c) => c.utilizacao_residual || 0)),
        ],
      },
    );
    comparacao("referencia-lab", laboratorio.referencia_pequena.resultados);
    $("origem-os").textContent =
      "Modelo: " +
      laboratorio.protocolo.modelo_sha256 +
      ". Entradas: " +
      laboratorio.protocolo.entradas_sha256 +
      ". Evidências previamente registradas, sem alteração.";
    $("estado-os").textContent =
      "Evidência versionada. Convergência e recursos: primeira repetição; tabela comparativa: 30 repetições. Linha contínua: iterado atual; tracejada: melhor viável.";
  }
  ["cenario-os", "metodo-os"].forEach(
    (id) => ($(id).onchange = renderLaboratorio),
  );
  $("recomendar").onclick = () =>
    acao("recomendar", "estado-os", async () => {
      const d = await fetch("/api/precificacao", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          cenario: $("cenario-os").value,
          metodo: $("metodo-os").value,
          semente: semente("semente-os"),
        }),
      });
      const r = await d.json();
      if (!d.ok) throw Error(r.detail || "Falha na nova execução.");
      if (r.status === "inviavel") throw Error("Nova execução inviável.");
      comparacao("nova-comparacao-lab", r.estrategias);
      $("nova-execucao-lab").hidden = false;
      $("estado-os").textContent =
        "Nova execução concluída nesta sessão. Evidências científicas preservadas.";
    });

  let execucao = null,
    eventos = [],
    indice = 0,
    card = 0,
    fase = 0,
    quadros = [],
    tocando = false,
    timer,
    geracao = 0,
    renderId = 0;
  const cacheQuadros = new Map();
  const pseudocodigos = {
    gradiente: [
      ["inicializar", "Inicializar no markup"],
      ["reparar", "Reparar viabilidade até o teto"],
      ["normalizar", "Normalizar preços e escalas"],
      ["penalidade", "Selecionar coeficiente ρ"],
      ["gradiente", "Avaliar vetor atual"],
      ["probabilidade", "Calcular probabilidades"],
      ["objetivo", "Calcular contribuição"],
      ["capacidade", "Calcular carga e violações"],
      ["derivar", "Derivar F e penalidade"],
      ["armijo", "Buscar passo de Armijo"],
      ["atualizar", "Projetar e atualizar preços"],
      ["parada", "Verificar norma na caixa"],
      ["final", "Retornar melhor viável"],
    ],
    annealing: [
      ["inicializar", "Inicializar no markup"],
      ["reparar", "Reparar viabilidade até o teto"],
      ["normalizar", "Normalizar preços e escalas"],
      ["vizinho", "Perturbar uma coordenada"],
      ["avaliar", "Calcular ΔJ e temperatura"],
      ["aceitar", "Sortear apenas se ΔJ > 0"],
      ["melhor", "Manter melhor viável"],
      ["resfriar", "Resfriar após 30 tentativas"],
      ["final", "Retornar melhor viável"],
    ],
  };
  function abrirAuditoria(pedidoSelecionado, origem) {
    pedidoAuditoria = pedidoSelecionado;
    $("instancia-auditoria").value = pedidoSelecionado
      ? "selecionada"
      : "ativa";
    if (origem) areaAnterior = origem;
    area("auditoria");
    historico();
  }
  $("abrir-auditoria").onclick = () => {
    try {
      abrirAuditoria(pedido([itemAtual()]), "precificacao");
    } catch (e) {
      $("estado-comercial").textContent = e.message;
    }
  };
  $("auditar-carteira").onclick = () => {
    const lista = itens.filter((i) => selecionados.has(i.cotacao_id));
    if (
      !lista.length ||
      lista.length > 2 ||
      new Set(lista.map((i) => i.maquina_id)).size !== 1
    ) {
      $("estado-carteira").textContent =
        "Selecione uma ou duas cotações que compartilhem o mesmo recurso.";
      return;
    }
    abrirAuditoria(pedido(lista), "precificacao");
  };
  $("auditar-laboratorio").onclick = () => abrirAuditoria(null, "laboratorio");
  $("voltar-auditoria").onclick = () => area(areaAnterior);
  async function historico() {
    try {
      const lista = await api("auditorias");
      $("historico-auditoria").replaceChildren(
        ...lista.map(
          (r) =>
            new Option(
              r.criada_em + " · " + nomes[r.metodo] + " · " + r.status,
              r.execucao_id,
            ),
        ),
      );
    } catch (e) {
      $("estado-auditoria").textContent = e.message;
    }
  }
  function pseudocodigo() {
    const linhas = pseudocodigos[execucao.metodo];
    $("pseudocodigo").replaceChildren(
      ...linhas.map(([id, t]) => {
        const li = texto("li", t);
        li.dataset.passo = id;
        return li;
      }),
    );
    const p = execucao.parametros;
    valores("entradas-auditoria", [
      [
        "Cotações",
        execucao.carteira.cotacoes.map((c) => c.cotacao_id).join(", "),
      ],
      ["Semente", execucao.semente],
      ["Recurso", execucao.carteira.cotacoes[0].maquina_id],
      ["Quantidade", p.q.join(" / ")],
      ["Escala monetária", numero(p.escala_F)],
      ["Modelo", execucao.modelo_sha256.slice(0, 12) + "…"],
    ]);
  }
  async function carregarEventos(id, token) {
    let estado;
    do {
      const pagina = await api(
        `auditorias/${id}/eventos?inicio=${eventos.length}&limite=500`,
      );
      if (token !== geracao) return;
      eventos.push(...pagina.eventos);
      estado = pagina.status;
      listarEventos();
      if (!quadros.length && eventos.length) await mostrarEvento(0);
      if (pagina.eventos.length === 500) continue;
      if (estado === "executando") await new Promise((r) => setTimeout(r, 250));
      else break;
    } while (true);
    if (token !== geracao) return;
    execucao = await api("auditorias/" + id);
    atualizarEstadoExecucao();
    await desenharEtapa();
    finalAuditoria();
    historico();
  }
  function listarEventos() {
    const filtro = $("filtro-evento").value;
    const relevantes = eventos.filter(
      (e) =>
        filtro === "todos" ||
        (filtro === "marcos"
          ? [
              "formulacao",
              "gradiente",
              "vizinho",
              "penalidade",
              "resfriamento",
              "reparo_concluido",
              "final",
            ].includes(e.tipo)
          : filtro === "piora"
            ? e.tipo === "vizinho" && e.dados.aceito && e.dados.delta > 0
            : e.tipo === filtro),
    );
    const visiveis =
      filtro === "marcos"
        ? relevantes.filter(
            (e, i) =>
              i < 30 ||
              e.tipo !== "vizinho" ||
              (e.dados.aceito && e.dados.delta > 0) ||
              i % 100 === 0,
          )
        : relevantes;
    $("evento-auditoria").replaceChildren(
      ...visiveis.map(
        (e) =>
          new Option(
            e.sequencia + " · " + e.tipo + " · " + (e.dados.iteracao ?? ""),
            e.sequencia,
          ),
      ),
    );
    $("evento-auditoria").value = String(indice);
  }
  $("filtro-evento").onchange = listarEventos;
  function atualizarEstadoExecucao() {
    if (!execucao) return;
    $("estado-auditoria").textContent =
      execucao.status === "executando"
        ? "Execução computacional em andamento. Eventos reais disponíveis para inspeção."
        : execucao.status === "concluida"
          ? "Execução concluída. Reprodução do histórico real, " +
            eventos.length +
            " eventos. Tempos instrumentados não são benchmarks."
          : execucao.status === "interrompida"
            ? "Execução interrompida pelo reinício do serviço. Histórico parcial disponível."
            : "Execução falhou: " + execucao.erro;
  }
  async function abrirExecucao(d) {
    parar();
    ++geracao;
    execucao = d;
    eventos = [];
    quadros = [];
    cacheQuadros.clear();
    indice = 0;
    card = 0;
    fase = 0;
    $("fim-auditoria").hidden = true;
    pseudocodigo();
    ["json", "csv"].forEach((f) => {
      const a = $("exportar-" + f);
      a.href = "/api/os/auditorias/" + d.execucao_id + "/exportar?formato=" + f;
      a.hidden = false;
    });
    atualizarEstadoExecucao();
    return carregarEventos(d.execucao_id, geracao);
  }
  $("executar-auditoria").onclick = () =>
    acao("executar-auditoria", "estado-auditoria", async () => {
      const instancia = $("instancia-auditoria").value;
      if (instancia === "selecionada" && !pedidoAuditoria)
        throw Error("Selecione cotações na tela de precificação.");
      const d = await api("auditorias", {
        instancia,
        metodo: $("metodo-auditoria").value,
        semente: semente("semente-auditoria"),
        pedido: instancia === "selecionada" ? pedidoAuditoria : null,
      });
      await abrirExecucao(d);
    });
  $("reproduzir-auditoria").onclick = () =>
    acao("reproduzir-auditoria", "estado-auditoria", async () => {
      if (!$("historico-auditoria").value)
        throw Error("Nenhum histórico local.");
      const d = await api("auditorias/" + $("historico-auditoria").value);
      await abrirExecucao(d);
    });
  async function mostrarEvento(i) {
    if (!eventos.length) return;
    indice = Math.max(0, Math.min(i, eventos.length - 1));
    card = 0;
    fase = 0;
    let d = cacheQuadros.get(indice);
    if (!d) {
      d = await api(
        `auditorias/${execucao.execucao_id}/etapas/${eventos[indice].sequencia}`,
      );
      cacheQuadros.set(indice, d);
    }
    quadros = d.quadros;
    $("evento-auditoria").value = String(eventos[indice].sequencia);
    await desenharEtapa();
  }
  async function desenharEtapa() {
    if (!quadros.length) return;
    const atual = ++renderId;
    if (window.MathJax?.typesetClear)
      window.MathJax.typesetClear([$("matematica")]);
    $("matematica").replaceChildren();
    const inicio = Math.max(0, card - 1);
    for (let i = inicio; i <= card; i++) {
      const q = quadros[i],
        d = eventos[indice].dados,
        piora =
          eventos[indice].tipo === "vizinho" &&
          d.aceito &&
          d.delta > 0 &&
          i === 2,
        bloco = texto(
          "div",
          "",
          "folha-equacao" +
            (i < card ? " antiga" : "") +
            (piora ? " piora-aceita" : ""),
        );
      bloco.append(texto("h3", q.titulo));
      [q.formula, q.substituicao, q.resultado]
        .slice(0, i < card ? 3 : fase + 1)
        .filter(Boolean)
        .forEach((t) =>
          bloco.append(texto("div", "\\(" + t + "\\)", "expressao")),
        );
      if (piora && fase === 2)
        bloco.append(
          texto(
            "p",
            "Piora aceita pelo sorteio real. Para o mesmo ΔJ positivo, temperaturas maiores aumentam a chance de aceitação.",
            "fonte muted",
          ),
        );
      $("matematica").append(bloco);
    }
    document
      .querySelectorAll("#pseudocodigo li")
      .forEach((li) =>
        li.classList.toggle("ativo", li.dataset.passo === quadros[card].passo),
      );
    const e = eventos[indice],
      d = e.dados,
      s = d.estado || d.resultado;
    $("posicao-auditoria").textContent =
      `Evento ${indice + 1}/${execucao.eventos || eventos.length} · ${e.tipo} · etapa ${card + 1}/${quadros.length} · desenvolvimento ${fase + 1}/3`;
    const svg = $("rascunho");
    svg.replaceChildren();
    if (window.rough) {
      const rc = rough.svg(svg);
      svg.append(
        rc.line(8, 12, 610, 12, {
          stroke: getComputedStyle(document.documentElement)
            .getPropertyValue("--accent")
            .trim(),
          roughness: 0.7,
          seed: 41,
        }),
        rc.path("M 600 24 L 620 24 L 614 18 M 620 24 L 614 30", {
          stroke: getComputedStyle(document.documentElement)
            .getPropertyValue("--accent")
            .trim(),
          roughness: 0.6,
          seed: 42,
        }),
      );
    }
    if (s) {
      valores("numeros-auditoria", [
        ["Iteração / tentativa", d.iteracao ?? "Final"],
        ["Contribuição atual", dinheiro(s.contribuicao_esperada_brl)],
        ["Melhor viável", dinheiro(d.melhor_F ?? s.contribuicao_esperada_brl)],
        ["Violação máxima", numero(s.violacao_maxima_h, 7) + " h"],
        ["Situação", s.viavel ? "Viável na tolerância" : "Iterado inviável"],
        ["Temperatura / ρ", numero(d.temperatura ?? d.rho ?? 0, 7)],
      ]);
    }
    const trajetoria = eventos
      .slice(0, indice + 1)
      .filter(
        (e) =>
          e.dados.estado &&
          ["gradiente", "vizinho", "resfriamento"].includes(e.tipo),
      );
    grafico(
      "convergencia-auditoria",
      [
        {
          pontos: trajetoria.map((e) => [
            e.sequencia,
            e.dados.estado.contribuicao_esperada_brl,
          ]),
          cor: cores[0],
        },
        {
          pontos: trajetoria
            .filter((e) => e.dados.melhor_F != null)
            .map((e) => [e.sequencia, e.dados.melhor_F]),
          cor: cores[2],
          tracejado: true,
        },
      ],
      { xNome: "Evento", yNome: "Contribuição" },
    );
    if (window.MathJax?.startup?.promise) {
      await MathJax.startup.promise;
      if (atual !== renderId) return;
      await MathJax.typesetPromise([$("matematica")]);
    }
  }
  function parar() {
    tocando = false;
    clearTimeout(timer);
    $("pausar-auditoria").textContent = "▶";
  }
  async function proximo() {
    if (!quadros.length) return;
    if (fase < 2) fase++;
    else if (card < quadros.length - 1) {
      card++;
      fase = 0;
    } else if (indice < eventos.length - 1) {
      await mostrarEvento(indice + 1);
      return;
    } else {
      parar();
      return;
    }
    await desenharEtapa();
  }
  async function pulsar() {
    if (!tocando) return;
    await proximo();
    if (tocando)
      timer = setTimeout(pulsar, Number($("velocidade-auditoria").value));
  }
  $("pausar-auditoria").onclick = () => {
    if (tocando) parar();
    else {
      tocando = true;
      $("pausar-auditoria").textContent = "Ⅱ";
      pulsar().catch((e) => {
        parar();
        $("estado-auditoria").textContent = e.message;
      });
    }
  };
  $("proximo-auditoria").onclick = () => {
    parar();
    proximo();
  };
  $("anterior-auditoria").onclick = async () => {
    parar();
    if (fase > 0) fase--;
    else if (card > 0) {
      card--;
      fase = 2;
    } else if (indice > 0) {
      await mostrarEvento(indice - 1);
      card = Math.max(0, quadros.length - 1);
      fase = 2;
    }
    await desenharEtapa();
  };
  $("reiniciar-auditoria").onclick = () => {
    parar();
    mostrarEvento(0);
  };
  $("evento-auditoria").onchange = () => {
    parar();
    mostrarEvento(Number($("evento-auditoria").value));
  };
  $("ir-iteracao").onclick = () => {
    parar();
    const i = eventos.findIndex(
      (e) =>
        ["gradiente", "vizinho"].includes(e.tipo) &&
        e.dados.iteracao >= Number($("iteracao-desejada").value),
    );
    if (i >= 0) mostrarEvento(i);
  };
  $("final-auditoria").onclick = async () => {
    parar();
    const i = eventos.findIndex((e) => e.tipo === "final");
    if (i >= 0) {
      await mostrarEvento(i);
      fase = 2;
      await desenharEtapa();
      $("fim-auditoria").scrollIntoView({ behavior: "smooth" });
    }
  };
  $("ampliar-quadro").onclick = () =>
    document.fullscreenElement
      ? document.exitFullscreen()
      : $("quadro-auditoria").requestFullscreen();
  function finalAuditoria() {
    if (execucao.status !== "concluida") return;
    const r = execucao.resultado,
      ini = execucao.inicial_algoritmo.contribuicao_esperada_brl;
    valores("resumo-auditoria", [
      ["Preços finais (BRL)", r.precos.map((p) => numero(p, 6)).join(" / ")],
      ["Contribuição inicial (após reparo)", dinheiro(ini)],
      ["Contribuição final", dinheiro(r.contribuicao_esperada_brl)],
      [
        "Melhoria sobre início viável",
        dinheiro(r.contribuicao_esperada_brl - ini),
      ],
      ["Iterações / tentativas", r.iteracoes ?? r.tentativas],
      ["Violação final", numero(r.violacao_maxima_h, 8) + " h"],
      [
        "Recursos ativos",
        execucao.restricoes_ativas.join(", ") || "Nenhum na tolerância",
      ],
      ["Critério atingido", r.status],
      ["Melhor viável", dinheiro(r.contribuicao_esperada_brl)],
    ]);
    comparacao("referencias-auditoria", [r, ...execucao.referencias]);
    $("fim-auditoria").hidden = false;
    desenharEspaco();
  }
  function desenharEspaco() {
    const g = execucao.grade,
      box = $("espaco-solucoes");
    box.replaceChildren();
    if (!g) {
      box.append(
        texto(
          "p",
          "Uma cotação: a curva de preços está disponível na precificação.",
          "muted",
        ),
      );
      return;
    }
    const w = 700,
      h = 450,
      m = { l: 64, r: 24, t: 20, b: 48 },
      xmin = g.x[0],
      xmax = g.x[g.x.length - 1],
      ymin = g.y[0],
      ymax = g.y[g.y.length - 1];
    const X = (x) => m.l + ((x - xmin) / (xmax - xmin)) * (w - m.l - m.r),
      Y = (y) => h - m.b - ((y - ymin) / (ymax - ymin)) * (h - m.b - m.t);
    const svg = svgNo("svg", {
      viewBox: `0 0 ${w} ${h}`,
      role: "img",
      "aria-label":
        "Região viável em verde, inviável em tom neutro e trajetória em terracota",
    });
    g.pontos.forEach((p) =>
      svg.append(
        svgNo("rect", {
          x: X(p.x) - 7,
          y: Y(p.y) - 5,
          width: 15,
          height: 10,
          fill: p.viavel ? "#57917b" : "#b1a9a0",
          opacity: p.viavel ? 0.35 : 0.13,
        }),
      ),
    );
    const traj = eventos
      .filter(
        (e) => ["gradiente", "vizinho"].includes(e.tipo) && e.dados.estado,
      )
      .map((e) => e.dados.estado.precos);
    if (traj.length)
      svg.append(
        svgNo("path", {
          d: traj
            .map((p, i) => (i ? "L" : "M") + X(p[0]) + "," + Y(p[1]))
            .join(" "),
          fill: "none",
          stroke: cores[0],
          "stroke-width": 1.2,
          opacity: 0.7,
        }),
      );
    const p = execucao.resultado.precos;
    svg.append(
      svgNo("circle", {
        cx: X(p[0]),
        cy: Y(p[1]),
        r: 6,
        fill: cores[0],
        stroke: "var(--card)",
        "stroke-width": 2,
      }),
    );
    for (let i = 0; i <= 4; i++) {
      const x = xmin + ((xmax - xmin) * i) / 4,
        y = ymin + ((ymax - ymin) * i) / 4;
      svg.append(
        svgNo(
          "text",
          { x: X(x), y: h - 26, "text-anchor": "middle" },
          numero(x),
        ),
        svgNo(
          "text",
          { x: m.l - 10, y: Y(y) + 4, "text-anchor": "end" },
          numero(y),
        ),
      );
    }
    svg.append(
      svgNo(
        "text",
        { x: w / 2, y: h - 5, "text-anchor": "middle" },
        "Preço da cotação 1 (BRL/un)",
      ),
      svgNo("text", { x: 12, y: 14 }, "Preço 2 (BRL/un)"),
    );
    box.append(
      svg,
      texto(
        "p",
        "Verde: região viável · terracota: iterados atuais · ponto: melhor solução retornada.",
        "fonte muted",
      ),
    );
  }
  renderCarteira();
  carregarComercial();
  const inicial = location.hash.slice(1);
  area(
    ["industria", "precificacao", "laboratorio", "monitoramento"].includes(inicial)
      ? inicial
      : "industria",
  );
})();
