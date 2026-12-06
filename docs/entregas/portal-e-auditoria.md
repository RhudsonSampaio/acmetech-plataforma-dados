# Portal comercial e auditoria matemática

O portal local reúne três áreas: Indústria preserva os indicadores Gold; Precificação permite montar uma carteira comercial; Laboratório consulta os experimentos científicos existentes. O modo de auditoria usa eventos dos métodos Python para apresentar a resolução matemática. A formulação, a regressão logística v1 e os experimentos anteriores permanecem preservados.

## Execução e reprodução

Com os dados comerciais publicados e a Gold disponíveis conforme o [runbook](../runbook.md), execute:

```bash
make subir-os
make validar-portal
```

Abra `http://localhost:8083`. Em Precificação, pesquise um cliente por código ou nome, selecione SKU, fábrica elegível, recurso, quantidade e preço. A simulação mostra a base econômica, probabilidade, margem, receita, contribuição e carga esperadas. A curva destaca piso, markup, preço simulado e recomendação. O botão Recomendar preço considera a capacidade da cotação individual.

Adicione as propostas à carteira. Os botões Editar e Remover preservam a identificação das cotações. Otimizar carteira mantém atendimento e quantidades fixos e considera a competição pelo mesmo recurso. A comparação identifica referências inviáveis, inclusive a otimização individual sem restrições compartilhadas. Preços exibidos são arredondados; cálculos e contratos mantêm os valores contínuos originais. Nenhuma venda ou reserva física é executada.

No Laboratório, selecione cenário e método para consultar as 30 repetições registradas, a primeira trajetória de cada método, capacidade, contribuição, tempo e frequência simulada de sobrecarga. SLSQP e grade aparecem como referências numéricas. Executar novamente produz um resultado identificado nesta sessão, sem atualizar arquivos científicos.

Os comandos existentes de teste continuam disponíveis. `make testar-os` mantém seu destino histórico; para reproduzir os testes desta evolução sem sobrescrever o JUnit anterior:

```bash
mkdir -p docs/resultados/portal-v1
docker compose --profile os run --rm --no-deps \
  -v "$PWD/docs/resultados/portal-v1:/validacao" \
  otimizacao python -m pytest -q otimizacao/testes \
  --junitxml=/validacao/junit-os.xml
```

`make validar-portal` usa um container efêmero da mesma imagem, separado do serviço HTTP. Uma execução do validador dentro do container ativo terminou com código 137 após produzir os resultados. A causa não foi confirmada: o serviço permaneceu ativo, sem reinícios, e os contadores de OOM do cgroup estavam zerados. A reprodução em container separado terminou com código 0 e evita compartilhar o orçamento de 768 MiB do serviço HTTP.

`make inspecionar-portal` executa [o roteiro de navegador](../../scripts/inspecionar_portal.cjs). A inspeção registrada utilizou Node 20.19.2, `ws` 8.18.1 e Chrome 158.0.8127.88. O roteiro exige esses recursos no host; o funcionamento do portal não depende deles. `CHROME` permite informar outro caminho para o navegador. Capturas ficam em `artefatos/portal/capturas`; `PASTA_EVIDENCIAS_PORTAL` permite escolher outro diretório. A porta de depuração 9235 deve estar livre. O roteiro usa uma instância própria e descarta seu processo ao terminar.

## Dados e contratos

[comercial_portal.py](../../otimizacao/comercial_portal.py) lê os dois Parquets comerciais cujos hashes constam do snapshot congelado de OS: clientes e cotações da instância 0. A pesquisa abrange os 5.000 clientes existentes; cada consulta retorna até 40 correspondências. Nomes, segmentos e identificação da ACME vêm do cadastro. Clientes sem desfecho anterior permanecem com histórico ausente; a imputação continua a cargo do pipeline preservado.

O histórico de aceite usa somente desfechos conhecidos estritamente antes do corte `2026-12-05T00:00:00Z`. As referências de mercado e os custos/capacidades permanecem os do snapshot. O horizonte é `2026-12-07T08:00:00Z` a `2026-12-08T08:00:00Z`. A data atual de uso do portal não transforma o cenário retrospectivo em uma previsão operacional atual.

O navegador envia somente identificação da cotação, cliente, SKU, fábrica, máquina, quantidade e preço proposto. O backend recupera contexto, referências, limites e custos, valida elegibilidade e constrói o contrato `Carteira`. Não aceita segmento ou histórico arbitrário do navegador. A simulação e a liberação da recomendação conferem as probabilidades no serviço de SD; indisponibilidade bloqueia a operação correspondente.

Os endpoints anteriores permanecem. As rotas novas são implementadas em [rotas_portal.py](../../otimizacao/rotas_portal.py), no serviço de OS, e encaminhadas pelo portal de `/api/os/` para `/v1/`:

| Método e rota em OS | Finalidade |
| --- | --- |
| `GET /v1/comercial/catalogo?q=...` | Pesquisa e contexto industrial/comercial congelado |
| `POST /v1/comercial/simular` | Curvas e avaliação dos preços selecionados |
| `POST /v1/comercial/recomendar` | Recomendação pelo serviço existente, com carteira construída no backend |
| `GET /v1/laboratorio` | Leitura das evidências científicas versionadas |
| `POST /v1/auditorias` | Início de execução instrumentada, HTTP 202 |
| `GET /v1/auditorias` | Histórico local das últimas 50 execuções |
| `GET /v1/auditorias/{id}` | Parâmetros, estado, resultados e referências |
| `GET /v1/auditorias/{id}/eventos` | Eventos reais, paginados por `inicio` e `limite`, até 500 por página |
| `GET /v1/auditorias/{id}/etapas/{sequencia}` | Expressões e substituições numéricas elaboradas no backend |
| `GET /v1/auditorias/{id}/exportar?formato=json` | Parâmetros, resultados e histórico integral; também aceita `csv` |

## Instrumentação e apresentação matemática

[algoritmos.py](../../otimizacao/algoritmos.py) recebe um callback opcional `observar`. A instrumentação não altera objetivo, limites, parâmetros, sementes, vizinhança ou decisões de aceitação. O Annealing consome o sorteio somente quando o incremento da função penalizada é positivo, preservando a sequência original.

No gradiente, os eventos registram coeficientes de penalidade, iterados, gradientes, norma projetada, cada tentativa real de Armijo, passo aceito, projeção e critério atingido. O reparo mantém as 45 bisseções originais no segmento entre o candidato e o teto, com registro de cada teste e do vetor efetivamente retornado. A apresentação mantém as normalizações de preços, contribuição e restrições produtivas.

No Annealing, cada tentativa registra solução atual, vizinha, temperatura, funções penalizadas, incremento, probabilidade de aceitação, sorteio quando necessário e decisão. Movimentos de piora aceitos recebem destaque. A melhor solução viável anterior ao movimento é identificada separadamente; o resultado final apresenta a melhor solução retornada após o reparo previsto pelo método. A trajetória de iterados não é confundida com a melhor solução viável.

[auditoria.py](../../otimizacao/auditoria.py) registra esses eventos e deriva os quadros matemáticos a partir dos valores calculados. O JavaScript apresenta as expressões, gráficos e controles; não implementa os algoritmos ou regras econômicas. A formulação antecede os eventos do método. Cada quadro desenvolve fórmula, substituição e resultado em etapas.

Os controles executam, pausam, avançam, retrocedem e reiniciam a apresentação, alteram sua velocidade, mostram o resultado e ampliam o quadro. A computação no backend continua independentemente da reprodução visual. O estado informa quando o cálculo está em andamento e quando o usuário está reproduzindo uma execução concluída. Filtros permitem localizar Armijo, projeções, bisseções e pioras aceitas; a pesquisa de iteração permite inspeção direta.

A auditoria aceita uma cotação ou duas no mesmo recurso. As instâncias prontas são:

- **Grade:** cópia da carteira pequena já registrada em `os-v1/referencia-pequena.json`.
- **Ativa:** preserva clientes, referências, fábrica, recurso e Gold daquela carteira e ajusta apenas suas quantidades para que a carga individual represente aproximadamente 112% da residual. Resultaram 410 e 273 unidades em M-01. É uma instância interativa adicional, sem substituir ou ampliar o experimento científico anterior.

O resultado apresenta preços, contribuição inicial após o reparo e final, melhoria, iterações/tentativas, violações, limites e recursos ativos no JSON, critério de parada e referências. A região viável bidimensional usa 41 × 41 pontos para visualização; a referência em grade mantém 121 × 121. SLSQP continua com diferenças finitas. Valores dentro da tolerância de capacidade de `10⁻⁴ h` podem superar ligeiramente a contribuição da referência com restrição numericamente mais estrita; isso não certifica um ótimo global.

## Persistência e funcionamento local

Cada execução recebe um UUID e cria apenas:

```text
artefatos/otimizacao/auditorias/<id>/
├── execucao.json
└── eventos.jsonl
```

O registro inclui carteira, parâmetros, configuração, hashes de entradas/Gold/modelo/código, estado, resultado, referências e hash do histórico concluído. JSON exporta todos os eventos; CSV inclui linhas de parâmetros e resultados e uma linha por evento, preservando estruturas vetoriais em JSON na coluna de dados. Os arquivos ficam fora do Git e são preservados pelo volume existente na parada normal.

Há uma vaga de execução instrumentada por processo. Solicitações concorrentes recebem 429; a interface aguarda o término antes de iniciar outra execução. O serviço atual utiliza um único processo Uvicorn. Um reinício durante o cálculo conserva o histórico parcial e o identifica como interrompido, sem retomada automática. Não há política automática de retenção; a limpeza dos históricos cabe ao operador.

MathJax 3.2.2, com saída SVG, e Rough.js 4.6.6 estão em [static/vendor](../../industrial/static/vendor/), com versões, origens, hashes e licenças. São servidos pelo portal, sem CDN, fontes remotas ou internet durante o uso. Os assets não alteram a arquitetura de frontend. A [documentação oficial de hospedagem do MathJax](https://docs.mathjax.org/en/v3.2/web/hosting.html), os [componentes combinados](https://docs.mathjax.org/en/v3.2/web/components/combined.html) e o [projeto Rough.js](https://github.com/rough-stuff/rough) fundamentam essa integração.

## Validação registrada

Evidências em [portal-v1](../resultados/portal-v1/). As suítes compartilham testes da Fundação; suas contagens não representam testes únicos somados.

| Verificação | Resultado |
| --- | --- |
| OS, portal e auditoria | 51 testes aprovados |
| SD e Fundação | 53 testes aprovados |
| ID e Fundação | 23 testes aprovados |
| Seleção industrial por HTTP | Sete recursos, três SKUs e fábricas compatíveis |
| Pesquisa real | 5.000 clientes; ACME e pesquisa por código conferidas |
| Carteira comercial | Duas cotações, recomendação conjunta viável e inferência conferida |
| Gradiente na instância ativa | 5.110 eventos; contribuição 4.371,206964 BRL; violação 0,0000897394 h |
| Annealing na instância ativa | 7.582 eventos; contribuição 4.371,194349 BRL; violação 0,0000462974 h |
| Correspondência dos eventos | Erro máximo de contribuição igual a zero na conferência pelo backend |
| Equivalência com/sem auditoria | Igualdade de resultados e histórico, exceto tempo, em duas instâncias pequenas e carteira de 21 cotações |
| Navegador | Temas claro/escuro, edição/remoção, controles, reprodução e 390 pixels nas três áreas |
| Rede externa e JavaScript | Nenhuma solicitação externa da página e nenhum erro na inspeção com bloqueio de rede |

Os avisos dos testes de OS/SD são a depreciação já existente do alias de `BlockingPortal` em Starlette/AnyIO. A integração revelou e corrigiu a perda do status HTTP 202 no proxy novo do portal; o teste de regressão cobre esse encaminhamento.

Os tempos instrumentados servem apenas para rastreabilidade da execução interativa. Os benchmarks anteriores permanecem intocados. Continuam válidas as limitações científicas: dados sintéticos, preços contínuos, aceites independentes na simulação, risco de sobrecarga realizada e ausência de garantia global. A revisão do artigo, Kubernetes, streaming e observabilidade mantêm seu planejamento e status anteriores. Nenhuma tag definitiva de OS foi criada.
