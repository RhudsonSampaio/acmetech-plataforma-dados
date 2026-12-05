# Otimização de Sistemas: implementação e reprodução

Prazo oficial: 06/12/2026. Implementação técnica em cenário sintético; artigo definitivo, revisão autoral e submissão permanecem pendentes. A meta interna de 06/12 para a plataforma completa e os prazos de ID/SD são preservados. Não foi criada tag definitiva de OS.

## Escopo implementado

O módulo [otimizacao](../../otimizacao/) recomenda preços para uma carteira com cliente, SKU, quantidade, fábrica e recurso fixos. Reutiliza os contratos Gold publicados na Entrega 2 e o pipeline de aceite v1, sem retreinamento. CPV determina o piso de margem; custo incremental determina a contribuição. A capacidade é restringida em expectativa por fábrica/máquina, sem compensação entre unidades.

Gradiente com penalidades é o método principal; Simulated Annealing é comparativo. SLSQP e grade bidimensional são referências independentes. O [ADR-005](../adr/005-otimizacao-comercial-com-penalidades.md) registra as decisões. Fórmulas, parâmetros, pseudocódigo e argumentos para o artigo estão no [substrato técnico](../artigo-os/substrato.md).

## Reprodução

```bash
make subir
make subir-id
make subir-os
make testar-os
make integrar-os
make demo-os
make experimentar-os
make interfaces
```

O serviço não publica porta adicional no host. A recomendação é acessada pelo portal em `http://localhost:8083`, na seção de precificação. `make experimentar-os` executa 30 repetições por cenário em um container com um núcleo e salva resultados em `artefatos/otimizacao/experimentos/`. Para uma execução curta, use `make experimentar-os REPETICOES_OS=2`; a evidência de entrega usa 30. Não somar carteiras de cenários ou repetições como demanda de uma mesma operação industrial.

O snapshot versionado em [os-v1](../resultados/os-v1/) permite repetir o experimento retrospectivo sem regenerar bases ou alterar a publicação histórica. Inclui os contratos efetivamente lidos da Gold e o contexto comercial derivado de uma única instância publicada. `entradas.sha256` verifica seus bytes. O modelo e suas dependências são conferidos antes da execução.

Para congelar novamente a fonte local efetivamente publicada:

```bash
make congelar-os
```

Esse comando consulta SeaweedFS, valida hashes e qualidade, e grava `artefatos/otimizacao/v1/`. Não substitui o snapshot científico versionado. O mesmo diretório recusa outra configuração. Uma nova publicação após o corte original deve utilizar novo cenário com corte/horizonte coerentes; não basta copiar a nova Gold sobre as entradas antigas. O portal declara o caráter retrospectivo do snapshot e mostra seu dataset, corte, horizonte e modelo.

Para executar diretamente sobre outro congelamento válido:

```bash
docker compose --profile os run --rm --no-deps otimizacao \
  python -m otimizacao experimentos --entradas /dados/otimizacao/v1 \
  --saida /dados/otimizacao/outro-experimento
```

`make parar` preserva volumes. O serviço usa o perfil `os`, com limite de 768 MiB e um núcleo; o portal e os serviços anteriores mantêm seus perfis. Não há AWS, Kubernetes, streaming industrial definitivo ou observabilidade avançada nesta etapa.

## Arquivos e contratos

| Arquivo | Responsabilidade |
| --- | --- |
| `configs/otimizacao-v1.json` | Fontes congeladas, política de preços, cenários, sementes e parâmetros |
| `otimizacao/preditor.py` | Hash/dependências e representação logística analítica equivalente |
| `otimizacao/modelagem.py` | Carteira, objetivo, capacidades, limites, qualidade e temporalidade |
| `otimizacao/algoritmos.py` | Gradiente, SA, markup, reparo explícito, individual, SLSQP e grade |
| `otimizacao/carteiras.py` | Carteiras dimensionadas à capacidade do horizonte |
| `otimizacao/experimentos.py` | Comparações pareadas e simulação de aceites |
| `otimizacao/figuras.py` | Quatro figuras em PDF/SVG e tabelas a partir dos resultados |
| `otimizacao/integracao.py` | Congelamento S3 e conferência HTTP da inferência |
| `otimizacao/servico.py` | Serviço de recomendação, validações e diagnóstico |
| `otimizacao/validar_integracao.py` | Fluxo real Gold, inferência e portal, com preservação dos objetos |
| `industrial/portal.py`, `industrial/portal.html` | Encaminhamento e apresentação das recomendações |

`POST /v1/recomendacoes` recebe cenário, semente e método (`gradiente` ou `annealing`), com carteira explícita opcional. A carteira identifica dataset, corte e horizonte. Cada cotação acrescenta ao contrato comercial existente a máquina e as datas de disponibilidade do contexto, referência e último desfecho. O histórico informado precisa ter evidência temporal anterior ao corte. Quantidades acima de 5.000 são recusadas para preservar o domínio configurado no modelo comercial.

A resposta contém preços tradicionais/recomendados, CPV, incremental, probabilidade, margem sobre receita, contribuição, uso de cada recurso, estratégias comparadas e versões. Carteiras comprovadamente inviáveis retornam diagnóstico e nenhuma recomendação. Dados incompatíveis retornam 422; falha ou divergência da inferência retorna 503. `venda_executada` permanece falso. Os endpoints e contratos anteriores de SD são preservados.

## Evidências e limites

As evidências novas ficam em [os-v1](../resultados/os-v1/), sem substituir os registros das entregas anteriores. `resultados.csv` contém todas as estratégias e suas violações; `recursos.csv`, cada fábrica/máquina; `resumo.csv`, média, desvio amostral, mínimo, máximo e contagens de viabilidade; `carteiras.json`, as entradas pareadas; `protocolo.json`, sementes, versões, parâmetros e falhas. `resultados.tex` e `figuras/*.pdf` são diretamente utilizáveis em LaTeX.

`integracao.json` registra os três cenários pelo portal, conferência HTTP, entrada inválida, inviabilidade e comparação dos objetos S3. Os arquivos JUnit registram OS e regressões ID/SD. `integracao-sd.json` contém a nova execução dos fluxos síncrono/assíncrono e reentrega, sem modificar a evidência histórica do Checkpoint 2.

Os resultados numéricos consolidados e sua interpretação estão no [substrato técnico](../artigo-os/substrato.md). Tempos são descritivos do host local, com serviços compartilhados e orçamentos diferentes entre algoritmos. Não representam benchmark multinó. Repetições variam carteiras e sementes; não isolam somente a variabilidade do SA em uma única carteira.

A restrição em expectativa não garante atendimento físico. A simulação complementar mede a frequência de qualquer sobrecarga entre sete recursos para aceites integrais independentes; não utiliza um modelo comercial real ou correlações intragrupo. A política para reservas adicionais ou controle de risco permanece pendente. O mecanismo probabilístico da ACME foi preservado por hipótese explícita desta etapa.

Os preços do problema são contínuos. O portal arredonda valores para leitura; restrições e métricas usam a precisão original dos contratos e resultados. Não foi implementada discretização comercial em centavos.

Código validado: `b687704` (núcleo) e `75c98cf99b6e14b716c71cb3205a8faa50311ae6` (integração). Os hashes dos módulos e os limites efetivos do container estão em [ambiente.json](../resultados/os-v1/ambiente.json).
