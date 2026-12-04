# Otimização de Sistemas

## Objetivo

Maximizar a contribuição econômica esperada de uma carteira de cotações B2B, combinando custo incremental e capacidade residual de ID com a probabilidade de aceite de SD, sob restrições produtivas e de preço. A formulação completa e o protocolo experimental estão em [Modelagem e metodologia experimental](../modelagem-e-metodologia.md).

## Requisitos e entregas

Prazo a confirmar. As entregas previstas são modelagem matemática, implementação, experimentos reproduzíveis e artigo científico.

A modelagem deve explicitar variáveis de decisão, unidades, função objetivo, hipóteses de demanda, domínio viável e critérios de parada. O método deve ser escolhido com base nas propriedades do problema e nos resultados experimentais. **Programação não linear e gradiente projetado são alternativas em discussão, sem decisão definitiva.**

## Conceitos teóricos

A formulação preliminar passa de uma cotação isolada para preços simultâneos de uma carteira de quantidades fixas:

$$
\max_{\mathbf p}\sum_{i=1}^{n}q_i(p_i-c_i)\widehat P_i(p_i,x_i),
\qquad
\sum_{i\in I_m}q_i\widehat P_i(p_i,x_i)\leq C_{residual,m},\quad\forall m.
$$

$c_i$ é o custo incremental relevante, distinto do CPV contábil. $I_m$ agrupa as cotações de uma mesma máquina; capacidade e demanda devem usar a mesma unidade e horizonte. A restrição é em expectativa e não garante atendimento em todas as realizações de aceite. Déficits e carteiras inviáveis devem ser reportados explicitamente.

- **CPV e custo relevante:** CIF fixo será apropriado pela capacidade normal para análise contábil; capacidade residual não é denominador do CPV, e custo fixo apropriado não é automaticamente variável evitável.
- **Restrições comerciais:** limites de preço e margem mínima sobre receita devem identificar a base de custo do piso. Para base `b` e margem `m`, a condição é `(p - b) / p >= m`, com `p > 0`; markup sobre custo utiliza outro denominador.
- **Programação não linear:** formulação candidata a representar contribuição e probabilidade dependente do preço, acopladas pelas restrições produtivas; concavidade global não está demonstrada.
- **Métodos de gradiente:** exigem avaliar derivadas, inicialização e tratamento das restrições. Gradiente projetado depende da projeção no conjunto viável completo, que pode ser não convexo; limitar cada preço isoladamente não assegura capacidade.
- **Experimentos:** comparar markup fixo, otimização individual e conjunta em cenários de ociosidade, saturação, câmbio e incerteza da demanda, registrando viabilidade, contribuição, utilização esperada, tempo e sensibilidade.

Programação não linear é uma classe de formulação; gradiente projetado é um possível método de solução. A escolha permanece em aberto, sem garantia de ótimo global ou resultados experimentais declarados.

## Implementação existente

Não há motor de otimização nem experimentos de OS no repositório. O [catálogo de ID](../../pipelines/popular_catalogo.py) disponibiliza custos sintéticos de material e mão de obra por SKU, associação com máquinas e `margem_minima_pct`.

Esses parâmetros ainda não constituem custo unitário consolidado. O cálculo energético de ID e o serviço de probabilidade de SD estão pendentes. A modelagem preliminar interpreta `margem_minima_pct` como margem sobre receita, com base de custo do piso explicitada separadamente; essa hipótese deverá ser validada antes da implementação. Horas, eficiência, demanda regular e capacidade residual ainda não estão implementadas.

## Próximas etapas

1. Confirmar prazo, escopo dos experimentos e estrutura do artigo científico.
2. Validar a formulação preliminar da carteira, unidades, horizonte, custo incremental, base da margem e capacidade em expectativa; definir tratamento operacional da inviabilidade.
3. Acordar contratos com ID e SD, incluindo CPV, custo incremental, capacidade residual, demanda regular externa simulada, exposição cambial, versões e tratamento de entradas indisponíveis.
4. Avaliar a formulação não linear e a aplicabilidade de gradiente projetado; justificar a escolha antes da implementação.
5. Implementar o método selecionado e registrar parâmetros, sementes quando aplicáveis e versões de dados e modelo.
6. Comparar markup fixo, otimização individual e conjunta sob as mesmas carteiras; usar busca em grade em casos pequenos e medir contribuição, viabilidade, utilização esperada, tempo e sensibilidade, incluindo sobrecarga em simulações.
7. Demonstrar uma recomendação rastreável e relatar hipóteses, resultados e limitações no artigo.

Dependências e critérios de validação no [roadmap](../roadmap.md).
