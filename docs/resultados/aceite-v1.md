# Geração comercial e modelo de aceite — execução v1

## Escopo validado

Primeira etapa offline do Checkpoint 2 de SD, executada em 04/12/2026: geração comercial sintética em Parquet, histórico causal, treinamento, seleção e avaliação de regressão logística e persistência do pipeline. Gateway, Kafka, API, forecasting, CPV, otimização e implantação AWS permanecem fora desta etapa. A Fundação de ID e os três SKUs/máquinas originais foram preservados.

Código: [módulo comercial](../../comercial/). Configuração: [comercial-v1.json](../../configs/comercial-v1.json). Métricas completas, inclusive bins de calibração e grupos do baseline: [aceite-v1.json](aceite-v1.json). Pipeline experimental versionado: [modelos/aceite-v1](../../modelos/aceite-v1/).

## Parâmetros e hipóteses

| Grupo | Parâmetro adotado | Justificativa e limite |
| --- | --- | --- |
| Histórico | 5.000 clientes, cinco segmentos, 01/12/2023 a 01/12/2026 exclusivo | Janela civil de 36 meses; clientes cadastrados não precisam cotar todos os meses |
| Reprodutibilidade | Semente 20261204, versão 1.0.0; geradores por cadastro/instância | Mesma configuração reproduz os Parquets; instâncias mantêm histórico isolado |
| Frequência | Pesos por cliente lognormais, desvio 0,9; sazonalidade anual de amplitude 20% | Clientes com atividade heterogênea, sem frequência uniforme obrigatória |
| Quantidade | Mediana-base 80, desvio log por cliente 0,45 e por cotação 0,55; limites 1–5.000; sazonalidade 15% | Ordens heterogêneas; base ajustada ao orçamento sintético de referência da matriz, sem declarar capacidade real |
| Key Account | ACME Corporation; 6% da frequência e quantidade multiplicada por 4 | Heurística inicial: `4 × 0,06 / (0,94 + 4 × 0,06) ≈ 20,3%` antes de preços/mix/aceite; receita observada não é imposta |
| Mercado | Referências SKU-100/200/300 de 22/30/14 BRL; tendência anual 4%, sazonalidade 6%, ruído log 0,04 | Hipóteses comerciais, sem estimar CPV ou buscar preços reais |
| Preço relativo | Normal com média 1,02 e desvio 0,16, limitado a 0,65–1,55 | Domínio experimental de preço/mercado; arredondamento monetário e razão recalculada |
| Desfecho | Bernoulli, atraso uniforme de 1–30 dias | Rótulos posteriores ao fim da janela ficam ausentes, nunca convertidos em recusa |
| Aceite latente | Intercepto 0,45, preço −4,8, log de quantidade −0,15; efeito cliente normal de desvio 0,65 | Heterogeneidade não fornecida como atributo ao estimador |
| Especificação imperfeita | Sensibilidade individual ao preço lognormal de desvio 0,18; ruído normal 0,25 e efeito sazonal 0,15 | O estimador não recebe os efeitos individuais, probabilidades latentes ou sazonalidade |
| Referência industrial | Apenas matriz: produtividade nominal do catálogo, 160 h/mês, eficiência 75%, reserva regular hipotética de 50% | Triagem de plausibilidade, sem forecast, capacidade certificada ou cadastro novo; filiais sem capacidade validada |

Os pesos/efeitos por SKU e segmento também estão na configuração. Os segmentos são Transformadores plasticos (30%), Formuladores quimicos (25%), Fabricantes de revestimentos (20%), Distribuidores industriais (15%) e Fabricantes de engenhocas (10%). A ACME pertence ao último, além de ter indicador de Key Account; não cria sexto segmento. Os nomes são fictícios.

A primeira inspeção de desenvolvimento com mediana 120 detectou seis células mês/SKU acima da referência da matriz. A mediana foi reduzida para 80 por esse critério industrial, sem alterar probabilidades para forçar aprovação, faturamento ou métricas do teste. Os resultados abaixo correspondem à configuração final versionada. A triagem final ainda encontra excedentes em algumas instâncias experimentais, reportados adiante.

O atendimento é sorteado entre fábricas elegíveis antes da modelagem comercial: matriz atende os três SKUs, Filial 01 apenas SKU-100/200 e Filial 02 apenas SKU-200/300. Isso implementa elegibilidade no gerador, sem cadastrar máquinas ou atribuir capacidade às filiais. Não há escolha otimizada de fábrica.

## Separação de carga e plausibilidade industrial

Cada instância representa até 10 mil cotações em 36 meses, com o mesmo cadastro e parâmetros, mas sorteios independentes e histórico por `(instancia_id, cliente_id)`. O perfil experimental agrega 50 instâncias; o de 5 milhões está configurado como 500 instâncias, **sem execução nesta etapa**. A geração escreve uma instância por vez; o treinamento atual carrega o perfil selecionado em memória.

Instâncias não devem ser somadas como vendas de uma única indústria no mesmo período. Desenvolvimento corresponde à instância zero também contida no experimental; os resultados dos perfis não são replicações estatisticamente independentes. Não se avaliou generalização para um novo cadastro de clientes.

A referência da matriz atribui, apenas para triagem, a quantidade aceita ao mês de emissão da cotação. Não representa sequenciamento, prazo produtivo, reserva regular prevista por modelo ou dimensionamento certificado. O gerador registra `capacidade_fabril_validada=False` para todas as cotações. Nenhuma capacidade nominal foi criada para as filiais.

## Histórico, cortes e treinamento

`calcular_historico` faz uma junção temporal por cliente/instância, permitindo apenas `data_desfecho < data_cotacao`. Mantém contagem, aceites e último desfecho conhecido para auditoria. Não usa o desfecho da própria cotação, eventos simultâneos, outra instância ou rótulos futuros. Clientes sem histórico recebem valor ausente, imputado pela mediana **aprendida no treino**.

A divisão usa os quantis temporais de emissão 70%/85%, preservando aproximadamente 70/15/15 sem embaralhar. Antes de treinar ou selecionar, remove de cada partição rótulos cujo desfecho ainda não estaria disponível em seu limite superior. Assim, os totais após a purga são menores. O modelo permanece congelado; validação/teste usam atualização prequential do histórico, exclusivamente com desfechos já conhecidos antes de cada cotação. Isso não é uma avaliação de carteira inteira com todos os atributos congelados no início do período.

O `Pipeline` contém `ColumnTransformer`, `OneHotEncoder(handle_unknown="ignore")`, log1p e padronização de quantidade, imputação e padronização numérica, e `LogisticRegression` com `lbfgs`, `C=1`, `max_iter=1000`, `tol=1e-7`. Categorias, estatísticas de imputação e escalas são ajustadas apenas no treino. Convergência incompleta interrompe o treinamento. Uma thread numérica limita variabilidade e contenção.

Atributos: SKU, quantidade, preço relativo ao mercado, segmento e histórico anterior de aceite. São comparados candidatos com e sem Key Account. A seleção usa somente a log loss da validação, exige sensibilidade inversa ao preço e prefere o modelo menor se a melhora com o indicador não exceder `0.0001`. Não há ajuste de hiperparâmetros nem calibração pós-hoc sobre o teste; o baseline usa a taxa de aceite do treino (`DummyClassifier(strategy="prior")`). Não há refit após a seleção.

## Resultados observados

Ambiente: Linux, Python 3.13.5, NumPy 2.2.6, pandas 2.2.3, PyArrow 18.1.0, SciPy 1.15.3 e Scikit-learn 1.6.1. Versões completas estão em [requirements-lock.txt](../../comercial/requirements-lock.txt). Foram observados aproximadamente 18 GiB de memória disponível e 49 GiB de disco livre antes da execução experimental; a base experimental ocupa cerca de 24 MiB. Esses valores descrevem o ambiente, não requisitos mínimos ou benchmark de infraestrutura.

| Perfil | Cotações / instâncias | Treino | Validação | Teste | Excluídas por desfecho |
| --- | --- | ---: | ---: | ---: | ---: |
| Desenvolvimento | 10.000 / 1 | 6.870 | 1.324 | 1.394 | 412 |
| Experimental | 500.000 / 50 | 342.835 | 67.448 | 68.639 | 21.078 |

| Perfil / modelo | Log loss no teste | Brier | ROC-AUC | ECE (10 bins) |
| --- | ---: | ---: | ---: | ---: |
| Desenvolvimento — regressão com Key Account | 0,651738 | 0,230607 | 0,656193 | 0,046829 |
| Desenvolvimento — baseline | 0,690638 | 0,248745 | 0,500000 | 0,013799 |
| Experimental — regressão sem Key Account | 0,633460 | 0,221715 | 0,689341 | 0,017028 |
| Experimental — baseline | 0,691176 | 0,249013 | 0,500000 | 0,017527 |

Na validação de desenvolvimento, log loss sem/com Key Account: 0,624642/0,623978. No experimental: 0,628153/0,628053; a melhora de aproximadamente 0,00009956 fica abaixo do limiar, portanto o artefato experimental é persistido sem o indicador. Esse critério não demonstra significância estatística.

A regressão superou o baseline em log loss, Brier e ROC-AUC nos dois perfis. A ECE de desenvolvimento foi maior que a do baseline: melhor discriminação não implica melhor calibração em todos os recortes. Os JSONs incluem frequência observada, probabilidade média e contagem dos bins, sem ocultar grupos pequenos. Grupos com uma classe recebem ROC-AUC nula; grupos vazios recebem métricas nulas.

### Recortes do teste experimental — modelo selecionado

| Grupo | n | Log loss | Brier | ROC-AUC | ECE |
| --- | ---: | ---: | ---: | ---: | ---: |
| Transformadores plasticos | 18.397 | 0,629303 | 0,219865 | 0,691031 | 0,016632 |
| Formuladores quimicos | 16.380 | 0,634690 | 0,222240 | 0,687026 | 0,021559 |
| Fabricantes de revestimentos | 12.596 | 0,634713 | 0,222283 | 0,690485 | 0,020549 |
| Distribuidores industriais | 10.221 | 0,634059 | 0,221852 | 0,692522 | 0,010497 |
| Fabricantes de engenhocas | 11.045 | 0,636578 | 0,223246 | 0,678694 | 0,026895 |
| Demais clientes | 64.577 | 0,634133 | 0,221996 | 0,689243 | 0,018344 |
| ACME / Key Account | 4.062 | 0,622764 | 0,217249 | 0,685803 | 0,018223 |

A verificação de monotonicidade avaliou 1.000 contextos e 11 preços relativos entre 0,65 e 1,55, mantendo os demais atributos constantes: **zero violações nos dois modelos selecionados**. Os coeficientes padronizados de preço são −0,751318 no desenvolvimento e −0,702279 no experimental. A especificação linear sem interações do preço também permite verificar analiticamente o sinal em todo o domínio, sem alegar elasticidade causal real.

A participação da ACME foi 20,0322% na instância de desenvolvimento. No experimental, a média das participações por instância foi 18,9706%, com intervalo observado de 16,6140% a 22,2547%; trata-se de média simples de instâncias, não participação agregada de uma única operação. Não houve ajuste de rótulos para atingir exatamente 20%.

Na matriz, o maior uso mensal da referência sintética foi 92,8056% no desenvolvimento, sem célula mês/SKU acima do limite. No experimental, ocorreram 23 excedentes entre as instâncias, com máximo de 139,7778%. Essas instâncias não comprovam viabilidade industrial; devem ser tratadas como cenários de pressão/saturação. A plausibilidade das filiais permanece não validada.

Tempos internos observados: geração 0,09 s / 3,66 s; treinamento, avaliação e persistência 0,28 s / 2,12 s, para desenvolvimento/experimental. Não incluem instalação das dependências nem constituem SLA, tempo de serviço ou avaliação de AWS. O perfil de 5 milhões não foi executado.

## Reprodução e estrutura dos arquivos

Execute na raiz do repositório, em Python 3.11 ou superior compatível com as dependências fixadas:

```bash
python3 -m venv .venv-sd
.venv-sd/bin/python -m pip install -r comercial/requirements-lock.txt
make testar-comercial PYTHON_COMERCIAL=.venv-sd/bin/python
make gerar-comercial PYTHON_COMERCIAL=.venv-sd/bin/python
make treinar-comercial PYTHON_COMERCIAL=.venv-sd/bin/python
make gerar-comercial PYTHON_COMERCIAL=.venv-sd/bin/python PERFIL_COMERCIAL=experimental
make treinar-comercial PYTHON_COMERCIAL=.venv-sd/bin/python PERFIL_COMERCIAL=experimental
```

Nesta execução foi usado `/tmp/acmetech-sd-venv/bin/python`, sem modificar a `.venv` existente. Os scripts recusam diretórios de saída existentes; para outra execução, use `DADOS_COMERCIAIS` e `MODELO_COMERCIAL` apontando para diretórios novos, ou as CLIs abaixo. A configuração pode ser alterada em um novo arquivo versionado; não são necessários MongoDB, S3, Docker ou serviços remotos para esta etapa.

```bash
.venv-sd/bin/python -m comercial.gerar --config configs/comercial-v1.json --perfil desenvolvimento --saida artefatos/outra-execucao/dados
.venv-sd/bin/python -m comercial.treinar --dados artefatos/outra-execucao/dados --saida artefatos/outra-execucao/modelo
```

| Caminho | Conteúdo |
| --- | --- |
| `configs/comercial-v1.json` | Hipóteses e parâmetros versionados, incluindo os três perfis |
| `comercial/gerar.py`, `historico.py`, `configuracao.py` | Geração, histórico temporal e validação da configuração |
| `comercial/modelo.py`, `treinar.py` | Pipeline, contrato de predição, seleção, avaliação e persistência |
| `artefatos/comercial/<perfil>/` | Clientes e cotações Parquet, cópia da configuração e manifesto com hashes/resumos |
| `artefatos/modelos/<perfil>/` | Pipeline Joblib, metadados, métricas, calibração CSV e predições de teste Parquet |
| `modelos/aceite-v1/` | Pipeline experimental pequeno e metadados versionados; nenhum grande dataset |
| `docs/resultados/aceite-v1.json` | Evidência resumida versionada dos dois perfis, incluindo calibração e grupos |
| `tests/test_comercial.py` | Testes comerciais; o teste original da Fundação também é executado |

O contrato Python `prever_probabilidade(pipeline, dataframe)` recebe os cinco atributos iniciais; o indicador booleano `key_account` só é obrigatório para um pipeline que tenha sido treinado com ele. Quantidade deve ser inteira positiva, preço relativo positivo e finito, e histórico em `[0,1]` ou ausente. SKUs desconhecidos são rejeitados; segmentos novos são tratados pelo encoder. Campos extras, incluindo rótulos ou probabilidades latentes, não entram no modelo. A saída é um vetor de probabilidades de aceite entre zero e um, na ordem das entradas.

Os metadados guardam versão de implementação, ID/hash do modelo, hashes do código e dos Parquets, configuração, cortes e dependências. Carregue apenas Joblib confiável, com versões compatíveis. Grandes bases, predições por linha e execuções locais ficam em `artefatos/`, ignorado pelo Git; a nova `.venv-sd` também deve permanecer local.

## Testes e limitações

**27 testes passaram**, incluindo o teste original da Fundação: reprodução de dados e Parquet, elegibilidade, instâncias independentes, histórico estritamente anterior e auditado contra consulta direta, purga de desfechos, ajuste de preprocessing somente no treino, invariância do treinamento/seleção a mudanças nos rótulos de teste, persistência/hash, monotonicidade, baseline, recortes e contrato de predição inválida/nova categoria.

Não há validação comercial real, CPV calculado, capacidade certificada nas filiais, seleção de fábrica, forecasting, inferência servida por rede ou infraestrutura distribuída implementada. Há rótulos censurados e dependência longitudinal de clientes; os indicadores por grupo não têm intervalos de confiança. O esquema de cenários, o modelo gerador parcialmente misspecificado e a avaliação prequential delimitam as conclusões. O artefato experimental é um candidato offline, não um modelo de produção aprovado.
