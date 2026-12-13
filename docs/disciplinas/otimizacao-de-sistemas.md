# Otimização de Sistemas

## Objetivo

Recomendar preços para maximizar a contribuição econômica esperada de uma carteira B2B, combinando custo incremental e capacidade residual da Gold com probabilidade de aceite da regressão logística v1. Cliente, quantidade, SKU, fábrica e recurso são parâmetros prévios; apenas preços são decisões.

## Requisitos e entregas

Prazo oficial: **06/12/2026**, trabalho final e artigo científico. Modelagem, implementação, experimentos e integração estão validados em cenário sintético. A redação definitiva do artigo, revisão autoral e submissão permanecem pendentes; não foi criada tag final de OS. A meta interna da plataforma integrada continua em 06/12, preservando os prazos de ID/SD.

O enunciado local exige implementação de um problema prático e artigo em template Abakós, SBC ou IEEE, com introdução, revisão da literatura, metodologia, estudo experimental e conclusão. Exige pelo menos dois trabalhos relacionados de periódicos publicados desde 2023. Não especifica limite de páginas. A localização e os hashes dos materiais consultados constam no substrato técnico.

## Conceitos teóricos

A abordagem Predict-Then-Optimize utiliza probabilidade dependente do preço na função econômica:

$$
\max_{\mathbf p} F(\mathbf p)=\sum_i q_i(p_i-c_i)\widehat P_i(p_i,x_i).
$$

O piso comercial é `CPV / (1 - margem_minima)`, com margem sobre receita de 18%, 20% e 15% para os três SKUs. O custo incremental, distinto do CPV, entra no objetivo. Limites de preço relativo `[0,75; 1,45]` permanecem dentro do domínio configurado do modelo `[0,65; 1,55]`. O markup de referência acrescenta 35% ao CPV. São políticas sintéticas declaradas antes dos experimentos.

Para cada fábrica/recurso, a carga esperada `Σ horas_por_unidade × quantidade × probabilidade` deve respeitar a residual publicada. Não há transferência de capacidade, alteração da fábrica ou seleção de propostas. Capacidade em expectativa não garante atendimento em todas as realizações.

A formulação não linear utiliza gradiente analítico com penalidades quadráticas progressivas e busca linear de Armijo como método principal. Simulated Annealing é comparativo, com vizinhança, resfriamento e sementes registrados. SLSQP com diferenças finitas e grade bidimensional verificam a coerência numérica. Não há garantia de ótimo global. Limitar preços à caixa não substitui a verificação produtiva.

## Implementação existente

- [Modelagem e preditor](../../otimizacao/): derivada efetiva após preprocessing, função econômica, contratos e diagnóstico de inviabilidade.
- [Algoritmos](../../otimizacao/algoritmos.py): gradiente, SA, individual, markup, reparo explícito e referências numéricas.
- [Experimentos](../../otimizacao/experimentos.py): 30 carteiras por cenário, estratégias pareadas, simulação de sobrecarga e resultados completos.
- [Serviço](../../otimizacao/servico.py): container local com conferência final das probabilidades no serviço de inferência.
- [Portal](../../industrial/portal.html): seleção comercial, simulação manual, carteira editável, recomendação individual/conjunta e laboratório de resultados.
- [Auditoria](../../otimizacao/auditoria.py): eventos reais dos métodos, substituições numéricas, reprodução local, região viável bidimensional e exportação, sem mudança dos resultados ou benchmarks.
- [Entradas e resultados congelados](../resultados/os-v1/): Gold efetivamente publicada, contexto comercial anterior ao corte, sementes, modelo e hashes.

ACME Corporation permanece cliente cativo intragrupo, com fornecimento exclusivo e necessidades regulares separadas da carteira. Novas cotações mantêm aceite probabilístico v1. Sua participação de 20% no faturamento é hipótese histórica, não restrição imposta às novas carteiras.

A [evolução do portal](../entregas/portal-e-auditoria.md) registra contratos, testes e limitações da interface e da instrumentação opcional. `make validar-portal` confere os sete recursos e as duas auditorias em serviços reais.

Os comandos `make subir-os`, `make testar-os`, `make integrar-os`, `make demo-os` e `make experimentar-os` centralizam a operação. A [entrega técnica](../entregas/otimizacao-de-sistemas.md), o [ADR-005](../adr/005-otimizacao-comercial-com-penalidades.md) e o [substrato do artigo](../artigo-os/substrato.md) registram fórmulas, evidências e limitações. O artigo definitivo será revisado pelo autor.

## Próximas etapas

1. Revisar a interpretação econômica e o risco de sobrecarga antes de qualquer aplicação operacional.
2. Redigir e revisar o artigo com as tabelas e figuras dos experimentos efetivamente executados.
3. Confirmar template, aprovação da proposta e condições de submissão; publicar a tag definitiva somente após revisão.
4. Preservar os resultados técnicos e acompanhar Kubernetes, streaming e observabilidade nos respectivos marcos de SD/ID.

A implementação é local, sem AWS, e preserva os modelos, volumes, contratos e tags das entregas anteriores.


## Compatibilidade com a entrega final de SD

A [entrega final de SD](../entregas/sd-final.md) preserva o pipeline de aceite v1 e os contratos utilizados pela recomendação e pela auditoria matemática. O portal e o solver continuam em Compose; a implantação kind utiliza dados e credenciais independentes. As suítes de OS, as simulações e as auditorias de gradiente/Annealing foram verificadas novamente. As réplicas do HPA representam capacidade computacional, sem alterar a capacidade produtiva ou a formulação econômica. O artigo e os resultados científicos anteriores não foram modificados.
