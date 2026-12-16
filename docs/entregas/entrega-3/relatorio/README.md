# Relatório técnico de Integração de Dados II — Entrega 3

Fonte editável do [relatório em PDF](../relatorio-tecnico-id.pdf), revisado a partir de `relatorio-tecnico-id-previa.pdf`. Mantém a organização em dez seções, a identificação acadêmica e a apresentação da prévia. Os resultados novos vêm das evidências da [Entrega 3](../resumo.md); os indicadores industriais históricos permanecem identificados como Entrega 2.

## Regeneração

Com [Tectonic](https://tectonic-typesetting.github.io/book/latest/installation/) instalado, execute a partir da raiz do repositório:

```bash
cd docs/entregas/entrega-3/relatorio
tectonic -X compile relatorio-tecnico-id.tex --outdir .. --untrusted
```

O PDF foi gerado com Tectonic 0.17.0. A primeira compilação obtém os pacotes LaTeX necessários. Para escolher um cache temporário, defina `TECTONIC_CACHE_DIR=/tmp/acmetech-tex-cache`. O compilador, seu cache e os arquivos auxiliares não integram a plataforma.

Os diagramas do relatório são vetoriais e editáveis em TikZ. `imagens/portal-gold.png` é uma cópia da captura histórica `docs/entregas/entrega-2/portal-claro.png`; `imagens/alerta-ao-vivo.png` repete a captura homônima da Entrega 3. O LaTeX aplica somente recortes de enquadramento, sem modificar os arquivos originais.

## Proveniência dos números

| Resultado | Evidência na pasta da Entrega 3 |
| --- | --- |
| 44 testes aprovados em cada ambiente | `junit-id3.xml`, `reproducao-limpa/junit-id3.xml` |
| Alertas, precisão, sensibilidade e latência | `avaliacao-alertas.json`, `reproducao-limpa/avaliacao-alertas.json` |
| Reconciliação da qualidade | `qualidade.json`, `reproducao-limpa/qualidade.json` |
| DAG inicial, repetição e inventário | `reproducao-limpa/batch-idempotencia.json` |
| Reprodução isolada | `reproducao-limpa/reproducao.json` |
| Checkpoints, reinício, janelas e atraso | `retomada.json`, `janelas-conferidas.json`, `watermark.json` |
| Consulta externa e efeito no custo | `ptax-real.json`, `ptax-falha.json`, `ptax-sem-cache.json` |
| Correlação do alerta e captura | `evento-alerta.json`, `capturas.json` |
| Preservação e incidente de armazenamento | `preservacao.json`, `incidente-disco.json`, `reserva-disco.json` |

A revisão `9e71c0d` citada na base anterior deu origem ao histórico consolidado da Entrega 3; o Apêndice A atualizado instrui a clonagem pela branch `main` ou pela tag `entrega-3`. O relatório final foi revisado e recompilado para a tag `entrega-3`, restando apresentação ao vivo, vídeo de contingência e submissão acadêmica no Canvas.
