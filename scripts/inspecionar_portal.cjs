const fs = require("node:fs");
const { spawn } = require("node:child_process");
const WebSocket = require("ws");
const path = require("node:path");
const pastaSaida =
  process.env.PASTA_EVIDENCIAS_PORTAL || "artefatos/portal/capturas";
fs.mkdirSync(pastaSaida, { recursive: true });
const browser = spawn(
  process.env.CHROME || "/opt/google/chrome/chrome",
  [
    "--headless=new",
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--no-first-run",
    "--disable-background-networking",
    "--disable-extensions",
    "--remote-debugging-port=9235",
    "--user-data-dir=/tmp/acmetech-portal-visual-" + process.pid,
    "about:blank",
  ],
  { stdio: "ignore" },
);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  let pages;
  for (let i = 0; i < 80; i++) {
    try {
      pages = await (await fetch("http://127.0.0.1:9235/json")).json();
      break;
    } catch {
      await sleep(250);
    }
  }
  if (!pages) throw Error("Chrome não iniciou");
  const ws = new WebSocket(
    pages.find((p) => p.type === "page").webSocketDebuggerUrl,
  );
  await new Promise((r) => ws.on("open", r));
  let id = 0;
  const pending = new Map();
  const errors = [];
  ws.on("message", (raw) => {
    const m = JSON.parse(raw);
    if (m.id) {
      const p = pending.get(m.id);
      pending.delete(m.id);
      m.error ? p.reject(m.error) : p.resolve(m.result);
    }
    if (m.method === "Runtime.exceptionThrown")
      errors.push(m.params.exceptionDetails.text);
    if (m.method === "Log.entryAdded" && m.params.entry.level === "error")
      errors.push(m.params.entry.text);
  });
  const cmd = (method, params = {}) =>
    new Promise((resolve, reject) => {
      pending.set(++id, { resolve, reject });
      ws.send(JSON.stringify({ id, method, params }));
    });
  const evaluate = async (expression) => {
    const r = await cmd("Runtime.evaluate", {
      expression,
      awaitPromise: true,
      userGesture: true,
      returnByValue: true,
    });
    if (r.exceptionDetails) throw Error(JSON.stringify(r.exceptionDetails));
    return r.result.value;
  };
  const waitFor = async (expression) => {
    for (let i = 0; i < 100; i++) {
      if (await evaluate(expression)) return;
      await sleep(100);
    }
    throw Error("Tempo esgotado: " + expression);
  };
  const screenshot = async (name) => {
    await sleep(400);
    const { data } = await cmd("Page.captureScreenshot", {
      format: "png",
      captureBeyondViewport: false,
    });
    fs.writeFileSync(
      path.join(pastaSaida, name + ".png"),
      Buffer.from(data, "base64"),
    );
  };
  await cmd("Page.enable");
  await cmd("Emulation.setFocusEmulationEnabled", { enabled: true });
  await cmd("Runtime.enable");
  await cmd("Log.enable");
  await cmd("Network.enable");
  const requests = [];
  ws.on("message", (raw) => {
    const m = JSON.parse(raw);
    if (m.method === "Network.requestWillBeSent")
      requests.push(m.params.request.url);
  });
  await cmd("Fetch.enable", { patterns: [{ urlPattern: "*" }] });
  ws.on("message", (raw) => {
    const m = JSON.parse(raw);
    if (m.method === "Fetch.requestPaused") {
      const u = m.params.request.url;
      cmd(
        /^https?:/.test(u) && !u.startsWith("http://127.0.0.1:8083/")
          ? "Fetch.failRequest"
          : "Fetch.continueRequest",
        {
          requestId: m.params.requestId,
          ...(/^https?:/.test(u) && !u.startsWith("http://127.0.0.1:8083/")
            ? { errorReason: "InternetDisconnected" }
            : {}),
        },
      );
    }
  });
  await cmd("Emulation.setDeviceMetricsOverride", {
    width: 1600,
    height: 1100,
    deviceScaleFactor: 1,
    mobile: false,
  });
  await cmd("Emulation.setEmulatedMedia", {
    features: [{ name: "prefers-color-scheme", value: "light" }],
  });
  await cmd("Page.navigate", { url: "http://127.0.0.1:8083/#precificacao" });
  await waitFor('document.querySelectorAll("#economia tbody tr").length === 7');
  await waitFor(
    'document.querySelectorAll("#base-economica .valor").length===9',
  );
  await screenshot("precificacao-claro");
  console.log(
    "Catálogo:",
    await evaluate(
      '({produtos:document.querySelectorAll("#produto option").length,clientes:document.getElementById("contexto-comercial").innerText,probabilidade:document.getElementById("indicadores-preco").innerText})',
    ),
  );
  await evaluate(
    'document.getElementById("produto").value="SKU-300";document.getElementById("produto").dispatchEvent(new Event("change"))',
  );
  await waitFor('document.querySelectorAll("#unidade option").length===2');
  await evaluate(
    'document.getElementById("produto").value="SKU-100";document.getElementById("produto").dispatchEvent(new Event("change"));document.getElementById("preco-proposto").value=1;document.getElementById("simular-preco").click()',
  );
  await waitFor(
    'document.getElementById("estado-comercial").innerText.includes("fora das restrições")',
  );
  await evaluate(
    'document.getElementById("preco-proposto").value=23;document.getElementById("simular-preco").click()',
  );
  await waitFor(
    'document.getElementById("estado-comercial").innerText.includes("Preço viável")',
  );
  await evaluate(
    'document.getElementById("adicionar-cotacao").click();document.getElementById("busca-cliente").value="CLI-04725";document.getElementById("busca-cliente").dispatchEvent(new Event("input"))',
  );
  await waitFor('document.getElementById("cliente").value==="CLI-04725"');
  await evaluate(
    'document.getElementById("adicionar-cotacao").click();document.getElementById("otimizar-carteira").click()',
  );
  await waitFor('!document.getElementById("recomendacao-carteira").hidden');
  console.log(
    "Carteira:",
    await evaluate(
      '({cotacoes:document.querySelectorAll("#precos-carteira tbody tr").length,estado:document.getElementById("estado-carteira").innerText})',
    ),
  );
  await evaluate(
    'document.querySelector("#carteira-comercial tbody tr button").click();document.getElementById("quantidade").value=120;document.getElementById("adicionar-cotacao").click()',
  );
  await waitFor(
    'document.querySelector("#carteira-comercial tbody tr").innerText.includes("120")',
  );
  await cmd("Emulation.setEmulatedMedia", {
    features: [{ name: "prefers-color-scheme", value: "dark" }],
  });
  await evaluate("window.scrollTo(0,0)");
  await screenshot("precificacao-escuro");
  await evaluate('document.querySelector("[data-area=laboratorio]").click()');
  await waitFor(
    'document.querySelectorAll("#estrategias-os tbody tr").length===6',
  );
  await screenshot("laboratorio-escuro");
  await cmd("Emulation.setEmulatedMedia", {
    features: [{ name: "prefers-color-scheme", value: "light" }],
  });
  await screenshot("laboratorio-claro");
  for (const c of ["ociosa", "limite", "gargalo"])
    await evaluate(
      'document.getElementById("cenario-os").value="' +
        c +
        '";document.getElementById("cenario-os").dispatchEvent(new Event("change"))',
    );
  await evaluate(
    'document.getElementById("auditar-laboratorio").click();document.getElementById("executar-auditoria").click()',
  );
  await waitFor(
    'document.getElementById("estado-auditoria").innerText.includes("Reprodução do histórico real")',
  );
  await waitFor('document.querySelectorAll("mjx-container").length>0');
  await evaluate(
    'document.getElementById("iteracao-desejada").value=10;document.getElementById("ir-iteracao").click()',
  );
  await sleep(500);
  for (let i = 0; i < 20; i++) {
    await evaluate('document.getElementById("proximo-auditoria").click()');
    await sleep(90);
  }
  await evaluate(
    'document.getElementById("quadro-auditoria").scrollIntoView()',
  );
  await screenshot("auditoria-gradiente-claro");
  const anterior = await evaluate(
    'document.getElementById("posicao-auditoria").innerText',
  );
  await evaluate('document.getElementById("anterior-auditoria").click()');
  await sleep(200);
  const depois = await evaluate(
    'document.getElementById("posicao-auditoria").innerText',
  );
  if (anterior === depois) throw Error("Controle anterior não alterou etapa");
  await evaluate('document.getElementById("pausar-auditoria").click()');
  await sleep(1300);
  await evaluate('document.getElementById("pausar-auditoria").click()');
  await evaluate('document.getElementById("final-auditoria").click()');
  await sleep(500);
  await screenshot("auditoria-gradiente-resultado");
  console.log(
    "Gradiente:",
    await evaluate('document.getElementById("resumo-auditoria").innerText'),
  );
  await evaluate(
    'document.getElementById("metodo-auditoria").value="annealing";document.getElementById("executar-auditoria").click()',
  );
  await waitFor('!document.getElementById("executar-auditoria").disabled');
  await waitFor(
    'document.getElementById("entradas-auditoria").innerText.includes("M-01")',
  );
  await evaluate(
    'document.getElementById("filtro-evento").value="piora";document.getElementById("filtro-evento").dispatchEvent(new Event("change"));const opc=[...document.getElementById("evento-auditoria").options].find(o=>o.textContent.includes("vizinho"));document.getElementById("evento-auditoria").value=opc.value;document.getElementById("evento-auditoria").dispatchEvent(new Event("change"))',
  );
  await sleep(500);
  for (let i = 0; i < 8; i++) {
    await evaluate('document.getElementById("proximo-auditoria").click()');
    await sleep(100);
  }
  await cmd("Emulation.setEmulatedMedia", {
    features: [{ name: "prefers-color-scheme", value: "dark" }],
  });
  await evaluate(
    'document.getElementById("quadro-auditoria").scrollIntoView()',
  );
  await screenshot("auditoria-annealing-escuro");
  console.log(
    "Annealing:",
    await evaluate('document.getElementById("resumo-auditoria").innerText'),
  );
  await evaluate('document.getElementById("reiniciar-auditoria").click()');
  await sleep(300);
  await evaluate('document.getElementById("reproduzir-auditoria").click()');
  await waitFor('!document.getElementById("reproduzir-auditoria").disabled');
  console.log(
    "Replay:",
    await evaluate('document.getElementById("posicao-auditoria").innerText'),
  );
  await cmd("Emulation.setDeviceMetricsOverride", {
    width: 390,
    height: 844,
    deviceScaleFactor: 1,
    mobile: true,
  });
  for (const nome of ["precificacao", "laboratorio", "auditoria"]) {
    await evaluate(
      nome === "auditoria"
        ? 'document.getElementById("auditar-laboratorio").click()'
        : 'document.querySelector("[data-area=' + nome + ']").click()',
    );
    await evaluate("window.scrollTo(0,0)");
    await sleep(250);
    await screenshot(nome + "-movel");
    const overflow = await evaluate(
      "({largura:innerWidth,conteudo:document.documentElement.scrollWidth})",
    );
    console.log("Móvel " + nome, overflow);
    if (overflow.largura !== 390 || overflow.conteudo !== 390)
      throw Error("Overflow " + nome);
  }
  await cmd("Emulation.setDeviceMetricsOverride", {
    width: 1600,
    height: 1100,
    deviceScaleFactor: 1,
    mobile: false,
  });
  await evaluate(
    'document.querySelector("[data-area=precificacao]").click();document.querySelector("#carteira-comercial tbody tr button:last-child").click()',
  );
  const restantes = await evaluate(
    'document.querySelectorAll("#carteira-comercial tbody tr").length',
  );
  if (restantes !== 1) throw Error("Remoção da cotação falhou");
  await evaluate(
    'document.querySelector("[data-area=laboratorio]").click();document.getElementById("auditar-laboratorio").click();document.getElementById("ampliar-quadro").scrollIntoView()',
  );
  const pos = await evaluate(
    '(()=>{const r=document.getElementById("ampliar-quadro").getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()',
  );
  await cmd("Input.dispatchMouseEvent", {
    type: "mousePressed",
    button: "left",
    clickCount: 1,
    ...pos,
  });
  await cmd("Input.dispatchMouseEvent", {
    type: "mouseReleased",
    button: "left",
    clickCount: 1,
    ...pos,
  });
  await waitFor("document.fullscreenElement!==null");
  await evaluate("document.exitFullscreen()");
  await evaluate(
    'document.getElementById("filtro-evento").value="piora";document.getElementById("filtro-evento").dispatchEvent(new Event("change"))',
  );
  if (
    !(await evaluate(
      'document.getElementById("evento-auditoria").options.length>0',
    ))
  )
    throw Error("Filtro de pioras aceitas vazio");
  const falhasMatematicas = await evaluate(
    'document.querySelectorAll("[data-mml-node=merror]").length',
  );
  if (falhasMatematicas) throw Error("Falha de renderização matemática");
  const externos = requests.filter(
    (u) => /^https?:/.test(u) && !u.startsWith("http://127.0.0.1:8083/"),
  );
  console.log("Rede externa:", externos);
  console.log("Erros:", errors);
  if (externos.length || errors.length)
    throw Error("Falha de rede ou JavaScript");
  for (const nome of ["arquitetura", "implantacao"]) {
    await cmd("Emulation.setEmulatedMedia", {
      features: [{ name: "prefers-color-scheme", value: "light" }],
    });
    await cmd("Emulation.setDeviceMetricsOverride", {
      width: 1250,
      height: 1200,
      deviceScaleFactor: 1,
      mobile: false,
    });
    await cmd("Page.navigate", {
      url: "file://" + path.resolve("docs/diagramas/" + nome + ".svg"),
    });
    await screenshot("diagrama-" + nome);
  }
  ws.close();
  browser.kill();
})().catch((e) => {
  console.error(e);
  browser.kill();
  process.exitCode = 1;
});
