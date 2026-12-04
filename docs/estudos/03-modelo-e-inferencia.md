# 3. Regressão logística, FastAPI e API Gateway

## Regressão logística

### Fundamentação

Regressão logística estima uma probabilidade binária por `P(aceite|x) = sigmoid(β₀ + βᵀx)`. Apesar do nome, é um modelo de classificação probabilística. Discriminação e calibração medem propriedades distintas. Referências oficiais: [regressão logística](https://scikit-learn.org/1.6/modules/linear_model.html#logistic-regression), [Pipeline](https://scikit-learn.org/1.6/modules/generated/sklearn.pipeline.Pipeline.html) e [persistência](https://scikit-learn.org/1.6/model_persistence.html).

### Aplicação e arquivos

[modelo.py](../../comercial/modelo.py) define os cinco atributos: SKU, quantidade, preço relativo, segmento e histórico anterior de aceite. `construir_pipeline` combina `ColumnTransformer`, categorias com `OneHotEncoder`, log1p da quantidade, imputação/padronização e `LogisticRegression`. `validar_atributos` rejeita valores incompatíveis; `prever_probabilidade` preserva a ordem das linhas e retorna a probabilidade da classe 1.

[treinar.py](../../comercial/treinar.py) ajustou preprocessing/estimador somente no treino e comparou candidatos na validação temporal. O [artefato experimental](../../modelos/aceite-v1/) foi selecionado sem indicador Key Account; o campo pode constar do contexto HTTP, mas não entra nesse estimador. Histórico é causal apenas se fornecido com desfechos anteriores à cotação: a API não consulta nem reconstrói o histórico do cliente.

O [relatório offline](../resultados/aceite-v1.md) documenta log loss, Brier, ROC-AUC, calibração e limitações dos dados sintéticos. Servir o pipeline não altera essas métricas nem produz nova evidência comercial real. Joblib deve vir de origem confiável; o hash verifica integridade, não a segurança de um artefato desconhecido.

### Roteiro

1. Compare `atributos` em `metadados.json` com `pipeline.feature_names_in_` pelo código dos testes.
2. Abra Swagger e envie a cotação da [entrega](../entregas/checkpoint-2.md). Registre modelo, hash e probabilidade.
3. Repita mantendo contexto e elevando `preco_candidato` de 22 para 25. A referência continua 22; explique a queda da probabilidade sem concluir que há elasticidade causal comprovada.
4. Execute `make testar-sd` e leia os testes de integridade, preço, contrato e prevenção de vazamento.
5. Não execute `make treinar-comercial` para subir o serviço: a imagem carrega o artefato já validado.

### Perguntas

- Por que não fornecer a probabilidade latente do gerador ao estimador?
- Por que o preprocessing precisa aprender apenas com o treino?
- Como a API transforma preço candidato e preço de referência no atributo treinado?
- Uma probabilidade de 0,6 garante aceite? O preço de maior probabilidade maximiza margem?
- Por que log loss e ROC-AUC não substituem uma análise de calibração?

## FastAPI

### Fundamentação

FastAPI constrói APIs ASGI a partir de operações HTTP e modelos tipados, gerando schema OpenAPI e documentação interativa. Pydantic valida os dados; `lifespan` gerencia inicialização e encerramento. Referências oficiais: [tipos e validação](https://fastapi.tiangolo.com/tutorial/body/), [lifespan](https://fastapi.tiangolo.com/advanced/events/) e [assets locais da documentação](https://fastapi.tiangolo.com/how-to/custom-docs-ui-assets/).

### Aplicação e arquivos

[contratos.py](../../sd/contratos.py) define `Cotacao`, `SolicitacaoInferencia`, `Lote`, `EventoLote`, `Predicao` e `ResultadoLote`. Campos extras são recusados; quantidade deve ser inteira positiva, preços positivos/finitos e histórico `[0,1]` ou nulo. `validar_contexto` confere a elegibilidade da fábrica já atribuída. `atributos` calcula a razão preço/mercado sem mudar a unidade de atendimento.

[inferencia.py](../../sd/inferencia.py) verifica dependências e hash na inicialização, carrega uma vez o pipeline e disponibiliza predição individual ou vetorizada para o lote. `/health/live` indica processo vivo; `/health/ready` indica modelo carregado. O serviço interno não escolhe fábrica, estima CPV ou otimiza preços.

### Roteiro

1. Abra `http://localhost:8080/docs`. Expanda os schemas e identifique campos obrigatórios e limites.
2. Envie `quantidade=0`, fábrica inelegível e histórico maior que um: cada entrada deve retornar 422.
3. Envie `historico_aceite=null` para representar cliente sem desfechos anteriores; explique imputação e sua origem no treino.
4. Compare os resultados síncrono e em lote com `make integrar-sd`.

### Perguntas

- Qual diferença entre erro 422 e probabilidade baixa de aceite?
- Por que health de processo e readiness não têm o mesmo significado?
- O que acontece se o modelo for modificado sem atualizar seu hash?
- Como uma alteração incompatível de Scikit-learn pode afetar Joblib?

## API Gateway

### Fundamentação

Nesta arquitetura, o gateway é a entrada HTTP e delega inferência a outro processo; o cliente não precisa conhecer seu endereço interno. Timeout limita a espera de rede, mas não garante cancelamento remoto. Referências oficiais utilizadas na implementação: [organização de aplicações FastAPI](https://fastapi.tiangolo.com/tutorial/bigger-applications/) e [timeouts HTTPX](https://www.python-httpx.org/advanced/timeouts/).

### Aplicação e arquivos

[gateway.py](../../sd/gateway.py) expõe inferência e gestão de lotes. [http.py](../../sd/http.py) encapsula chamadas e valida correlação da resposta. Erros de conexão retornam 503; timeout retorna 504; resposta incompatível retorna 502; entrada inválida retorna 422. Um problema de disponibilidade não é convertido em recusa comercial ou probabilidade zero.

A documentação OpenAPI e o Swagger UI 5.18.2 são servidos pelo próprio gateway. [swagger.py](../../sd/swagger.py) baixa a distribuição fixa durante a construção e verifica SHA-256; os assets locais dispensam CDN no uso. Não há autenticação de produção nesta entrega: a nova entrada HTTP é publicada apenas em localhost. Controles adicionais de segurança continuam no escopo da entrega final de SD.

### Roteiro

1. Execute `make demo-sd` e consulte o UUID da requisição/modelo na resposta.
2. Em `make logs SERVICO_LOG=gateway` e `make logs SERVICO_LOG=inferencia`, identifique duas fronteiras HTTP.
3. Execute `make validar-falhas-sd PYTHON_SD=.venv-sd/bin/python` somente no ambiente preparado e sem outra demonstração. Observe 503 na interrupção da inferência e recuperação do lote após retomada.
4. Relacione o teste unitário de timeout com o mapeamento para 504; o roteiro de falhas mede parada real, não injeta atraso artificial para medir timeout.

### Perguntas

- Por que gateway e inferência são serviços distintos mesmo usando FastAPI e a mesma imagem?
- Se Kafka parar, a inferência síncrona precisa parar também?
- Por que um lote pode ser aceito em MongoDB enquanto aguarda o Kafka?
- Que controles faltariam para expor essas APIs fora do ambiente acadêmico local?
