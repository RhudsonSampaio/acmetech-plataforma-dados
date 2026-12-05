# Resultados consolidados de OS

Execução em container Python 3.13.5, um núcleo, limite de 768 MiB e uma thread BLAS. Foram concluídas 90 carteiras, 30 por cenário, com 21 cotações e sete recursos cada. As seis estratégias/referências totalizaram 540 registros; não houve exceções no experimento final. Os serviços locais compartilharam o host.

## Comparação comercial e numérica

| Cenário | Estratégia | Contribuição média (BRL) | Desvio amostral (BRL) | Viáveis | Tempo médio (s) | Sobrecarga simulada |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| ociosa | Markup fixo | 11.853,53 | 4,50 | 30/30 | 0,000043 | 0,00% |
| ociosa | Markup viável | 11.853,53 | 4,50 | 30/30 | 0,000040 | 0,00% |
| ociosa | Individual | 14.338,30 | 160,15 | 30/30 | 0,000541 | 0,00% |
| ociosa | Gradiente | 14.338,28 | 160,15 | 30/30 | 0,016020 | 0,00% |
| ociosa | SA | 14.337,60 | 160,18 | 30/30 | 0,330777 | 0,00% |
| ociosa | SLSQP | 14.338,30 | 160,15 | 30/30 | 0,024274 | 0,00% |
| limite | Markup fixo | 25.789,89 | 3,78 | 30/30 | 0,000044 | 99,03% |
| limite | Markup viável | 25.789,89 | 3,78 | 30/30 | 0,000040 | 99,03% |
| limite | Individual | 31.073,69 | 346,16 | 30/30 | 0,000553 | 88,03% |
| limite | Gradiente | 31.073,64 | 346,16 | 30/30 | 0,016064 | 88,07% |
| limite | SA | 31.072,12 | 346,10 | 30/30 | 0,333200 | 88,03% |
| limite | SLSQP | 31.073,69 | 346,16 | 30/30 | 0,024058 | 88,03% |
| gargalo | Markup fixo | 35.520,48 | 4,69 | 0/30 | 0,000042 | 100,00% |
| gargalo | Markup viável | 42.493,34 | 498,86 | 30/30 | 0,000041 | 99,13% |
| gargalo | Individual | 42.729,06 | 472,71 | 0/30 | 0,000540 | 99,44% |
| gargalo | Gradiente | 42.708,57 | 475,77 | 30/30 | 0,015897 | 99,33% |
| gargalo | SA | 42.700,62 | 476,29 | 30/30 | 0,304847 | 99,33% |
| gargalo | SLSQP | 42.708,61 | 475,77 | 30/30 | 0,024840 | 99,33% |

As médias econômicas incluem as estratégias inviáveis, identificadas pela contagem de viabilidade. Seus valores não representam alternativas operacionais admissíveis. SLSQP é referência numérica independente, sem certificação global. Sobrecarga é a frequência de qualquer excesso entre sete recursos, simulada com 5.000 vetores uniformes comuns por carteira e aceites integrais independentes.

## Diferenças pareadas

| Cenário | Comparação | Diferença média (BRL) | Desvio amostral (BRL) | Ganho percentual médio |
| --- | --- | ---: | ---: | ---: |
| ociosa | Gradiente menos Markup viável | 2.484,75 | 160,81 | 20,9622% |
| ociosa | Gradiente menos SA | 0,68 | 0,28 | 0,0048% |
| limite | Gradiente menos Markup viável | 5.283,75 | 345,51 | 20,4876% |
| limite | Gradiente menos SA | 1,51 | 0,53 | 0,0049% |
| gargalo | Gradiente menos Markup viável | 215,23 | 69,62 | 0,5073% |
| gargalo | Gradiente menos SA | 7,94 | 3,50 | 0,0186% |

No gargalo, a comparação economicamente admissível é contra o markup reparado. A otimização individual apresenta contribuição ligeiramente maior, mas viola capacidade em todas as carteiras desse cenário. Nos demais cenários, a solução individual é viável e próxima da conjunta; as restrições não impõem a mesma pressão produtiva.

## Verificação das soluções

- Gradiente: maior violação aceita de 0,000097554 h, inferior à tolerância de 0,0001 h; maior norma na caixa de 0,000099974.
- SA: todas as 90 soluções foram viáveis; 7.290 tentativas por execução.
- SLSQP: 90/90 execuções com sucesso numérico e todas viáveis.
- Diferença absoluta média do gradiente para SLSQP: 0,035987 BRL. Essa diferença é referência empírica, não limite certificado de subotimalidade.

| Instância pequena, duas cotações | Contribuição (BRL) | Viável |
| --- | ---: | --- |
| Gradiente | 1.183,31114152 | Sim |
| SA | 1.183,31112062 | Sim |
| SLSQP | 1.183,31116850 | Sim |
| Grade 121 × 121 | 1.183,30135330 | Sim |

A grade verifica 14.641 pontos da caixa e não prova ótimo global contínuo. A referência pequena foi congelada em `referencia-pequena.json`.

## Risco produtivo e concentração

A sobrecarga média sob gradiente foi 0,00% na capacidade ociosa, 88,07% no limite e 99,33% no gargalo. A capacidade em expectativa foi respeitada na tolerância, mas a frequência de excesso realizado permaneceu alta nos cenários pressionados. Isso impede concluir garantia operacional de atendimento.

A participação esperada da nova cotação ACME na receita da carteira sob gradiente variou de 1,90% a 4,30%, com média de 3,17%. Essa medida cobre novas cotações de um horizonte, sem receita regular, e não é comparável diretamente à hipótese de 20% do faturamento histórico. Compromissos regulares continuam separados e nenhum aceite foi forçado.

## Testes e integração

- 31 testes de OS aprovados, incluindo equivalência do pipeline, derivadas, objetivo, limites, inviabilidade, reprodução, simulação e contrato HTTP. Há um aviso de depreciação da dependência AnyIO/Starlette, sem falha.
- 53 testes anteriores de SD/Fundação e 23 de ID/Fundação aprovados, em evidências separadas. As contagens têm cobertura compartilhada da Fundação; não representam 107 testes únicos.
- Fluxos síncrono/assíncrono e reentrega Kafka de SD repetidos com sucesso, incluindo correlação, quarentena e confirmação posterior à persistência.
- Gold, inferência e portal conferidos nos três cenários; os 116 objetos S3 inventariados permaneceram inalterados.
- Interface inspecionada em temas claro/escuro e largura de 390 px, com 21 cotações, sete recursos, cinco estratégias e sem erros JavaScript ou transbordamento da página.

| Cenário | Latência da chamada pelo portal (s) | Maior diferença para inferência |
| --- | ---: | ---: |
| gargalo | 1,700367 | 3.331e-16 |
| limite | 2,094041 | 2.220e-16 |
| ociosa | 1,264208 | 2.220e-16 |

Cada latência corresponde a uma chamada descritiva, sem estimativa de distribuição ou comparação de escalabilidade. O tempo dos algoritmos exclui congelamento, geração de carteira, transporte HTTP e preparação do modelo; a chamada pelo portal inclui geração, comparações e conferência HTTP.

## Ocorrência corrigida e limites

A validação de desenvolvimento detectou que a busca interna de calibração podia testar quantidades acima do domínio de 5.000 unidades. O intervalo foi limitado antes das avaliações; a extremidade final é escolhida de forma determinística. Os testes e as 90 carteiras foram repetidos após a correção. `ocorrencias.json` identifica a ocorrência; os resultados anteriores à correção não compõem as tabelas acima.

Os tempos usam orçamentos distintos por algoritmo e um host com serviços compartilhados. As repetições variam carteiras e sementes. Todos os resultados são sintéticos; não demonstram ganho financeiro real, validade causal, atendimento garantido ou ótimo global. Artigo definitivo e condições de submissão permanecem pendentes.
