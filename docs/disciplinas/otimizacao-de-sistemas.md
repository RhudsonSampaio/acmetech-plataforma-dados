# Otimização de Sistemas

## Objetivo

Maximizar a margem de contribuição esperada na precificação B2B, combinando a estimativa de custo fornecida por ID com a probabilidade de aceite disponibilizada por SD, sob restrições de preço.

## Requisitos e entregas

Prazo a confirmar. As entregas previstas são modelagem matemática, implementação, experimentos reproduzíveis e artigo científico.

A modelagem deve explicitar variáveis de decisão, unidades, função objetivo, hipóteses de demanda, domínio viável e critérios de parada. O método deve ser escolhido com base nas propriedades do problema e nos resultados experimentais. **Programação não linear e gradiente projetado são alternativas em discussão, sem decisão definitiva.**

## Conceitos teóricos

Como formulação inicial para discussão, considere uma proposta de quantidade fixa `q`, preço unitário `p`, custo unitário estimado `c` e contexto `x`:

```text
maximizar F(p) = q · (p - c) · P(aceite | p, x)
sujeito a p ∈ C
```

`C` representa o conjunto de preços admissíveis, a definir com os requisitos comerciais. A expressão pressupõe custo unitário e quantidade fixos na avaliação e contribuição nula em caso de recusa; outras hipóteses exigem revisão. Para `q = 1`, a função expressa contribuição esperada por unidade ofertada.

- **Margem de contribuição esperada:** pondera a contribuição de uma venda pela probabilidade de aceite; preço maior não implica necessariamente maior valor esperado.
- **Restrições de preço:** podem incluir limites inferior e superior e margem mínima, conforme definição acordada. Se margem mínima `m` for definida sobre receita, a condição é `(p - c) / p >= m`, para `p > 0`; margem sobre custo exige outra expressão.
- **Programação não linear:** candidata a representar o produto entre contribuição e probabilidade dependente do preço. A forma final e suas propriedades dependem dos atributos e restrições escolhidos.
- **Gradiente projetado:** candidato para maximização por atualização `p_(k+1) = Proj_C(p_k + α_k ∇F(p_k))`. Exige avaliar diferenciabilidade, acesso ao gradiente, projeção, tamanho do passo e critério de parada.
- **Validação experimental:** comparação com referências, análise de sensibilidade e verificação de viabilidade. Não há garantia de ótimo global sem análise das propriedades da formulação.

Programação não linear é uma classe de formulação; gradiente projetado é um possível método de solução. A avaliação dessas alternativas deve distinguir adequação do modelo e desempenho do algoritmo.

## Implementação existente

Não há motor de otimização nem experimentos de OS no repositório. O [catálogo de ID](../../pipelines/popular_catalogo.py) disponibiliza custos sintéticos de material e mão de obra por SKU, associação com máquinas e `margem_minima_pct`.

Esses parâmetros ainda não constituem custo unitário consolidado. O cálculo energético de ID e o serviço de probabilidade de SD estão pendentes. A interpretação de `margem_minima_pct` como margem sobre receita ou sobre custo deve ser acordada antes de usá-la como restrição.

## Próximas etapas

1. Confirmar prazo, escopo dos experimentos e estrutura do artigo científico.
2. Formalizar preço, quantidade, custo, contexto, conjunto viável e interpretação da margem mínima.
3. Acordar contratos com ID e SD, incluindo unidades, período, versões e tratamento de entradas indisponíveis.
4. Avaliar a formulação não linear e a aplicabilidade de gradiente projetado; justificar a escolha antes da implementação.
5. Implementar o método selecionado e registrar parâmetros, sementes quando aplicáveis e versões de dados e modelo.
6. Comparar com preços de referência e busca em grade em cenários controlados; medir contribuição esperada, viabilidade, tempo e sensibilidade a custo e probabilidade.
7. Demonstrar uma recomendação rastreável e relatar hipóteses, resultados e limitações no artigo.

Dependências e critérios de validação no [roadmap](../roadmap.md).
