# Pipeline de aceite v1

Artefato pequeno treinado no perfil experimental (500 mil cotações, 50 instâncias sintéticas independentes), sem API ou implantação de serviço. Pipeline Scikit-learn persistido com Joblib; versões, atributos, hashes das bases e do código estão em `metadados.json`. Os dados e as predições por linha permanecem em `artefatos/`, fora do Git.

A seleção do indicador Key Account utiliza somente validação temporal. Este artefato foi selecionado **sem o indicador**, pois a redução da log loss com ele não superou o limiar configurado de `0.0001`. O histórico anterior do cliente continua sendo um atributo.

Carregue apenas artefatos Joblib de origem confiável e utilize o ambiente versionado em `comercial/requirements-lock.txt`.

```python
from comercial.modelo import carregar_pipeline, prever_probabilidade

pipeline = carregar_pipeline("modelos/aceite-v1")
probabilidades = prever_probabilidade(pipeline, cotacoes)
```

Contrato e reprodução: [execução e resultados](../../docs/resultados/aceite-v1.md).
