import copy
import json

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from comercial.configuracao import carregar_configuracao, limites_temporais, salvar_json
from comercial.gerar import gerar_clientes, gerar_instancia, gerar_base
from comercial.historico import calcular_historico
from comercial.modelo import carregar_pipeline, prever_probabilidade, validar_atributos
from comercial.treinar import avaliar, carregar_dados, separar_temporalmente, treinar
from pipelines.popular_catalogo import CUSTOS_SKU


@pytest.fixture(scope="module")
def config():
    return carregar_configuracao()


@pytest.fixture(scope="module")
def dados(config):
    clientes, latentes = gerar_clientes(config)
    return gerar_instancia(config, clientes, latentes, 0, 4000)


@pytest.fixture(scope="module")
def modelo(config, dados, tmp_path_factory):
    pasta = tmp_path_factory.mktemp("modelo") / "treinado"
    relatorio, metadata = treinar(dados, config, pasta)
    return carregar_pipeline(pasta), pasta, relatorio, metadata


def test_cadastro_e_perfis_preservados(config, dados):
    assert set(dados.sku) == {s["sku"] for s in CUSTOS_SKU}
    assert config["perfis"] == {"desenvolvimento": 10000, "experimental": 500000, "escalabilidade": 5000000}
    assert not dados.capacidade_fabril_validada.any()
    assert dados.cotacao_id.is_unique
    assert dados.quantidade.between(1, 5000).all()
    assert dados.preco_referencia.gt(0).all()
    assert dados.aceite.dropna().isin([0, 1]).all()
    assert np.allclose(dados.preco_relativo, dados.preco_unitario / dados.preco_referencia)
    for unidade, skus in config["elegibilidade"].items():
        assert set(dados.loc[dados.unidade_fabril_id == unidade, "sku"]) <= set(skus)


def test_clientes_e_efeitos_latentes(config, dados):
    clientes, latentes = gerar_clientes(config)
    assert len(clientes) == 5000
    assert clientes.cliente_id.is_unique
    assert clientes.segmento.nunique() == 5
    assert clientes.key_account.sum() == 1
    assert clientes.loc[0, "nome"] == "ACME Corporation"
    assert np.std(latentes["frequencia"]) > 0
    assert np.std(latentes["sensibilidade"]) > 0
    assert not {"efeito", "sensibilidade", "probabilidade_latente", "frequencia"} & set(dados)
    assert len(dados.loc[dados.key_account]) > 10


def test_reprodutibilidade_e_instancias_independentes(config, dados):
    clientes, latentes = gerar_clientes(config)
    repetida = gerar_instancia(config, clientes, latentes, 0, len(dados))
    assert_frame_equal(dados, repetida)
    outra = gerar_instancia(config, clientes, latentes, 1, len(dados))
    assert set(dados.cotacao_id).isdisjoint(outra.cotacao_id)
    assert not dados.quantidade.equals(outra.quantidade)
    alterada = copy.deepcopy(config)
    alterada["semente"] += 1
    novos, efeitos = gerar_clientes(alterada)
    diferente = gerar_instancia(alterada, novos, efeitos, 0, len(dados))
    assert not dados.preco_unitario.equals(diferente.preco_unitario)


def test_parquet_manifesto_e_limite_de_memoria(config, tmp_path):
    pequeno = copy.deepcopy(config)
    pequeno["perfis"]["desenvolvimento"] = 257
    pequeno["cotacoes_por_instancia"] = 100
    a, b = tmp_path / "a", tmp_path / "b"
    ma = gerar_base(pequeno, "desenvolvimento", a)
    mb = gerar_base(pequeno, "desenvolvimento", b)
    assert [f["linhas"] for f in ma["arquivos"]] == [100, 100, 57]
    assert ma["arquivos"] == mb["arquivos"]
    carregados, _ = carregar_dados(a)
    assert len(carregados) == 257
    assert carregados.instancia_id.nunique() == 3
    assert_frame_equal(carregados.reset_index(drop=True), calcular_historico(carregados).reset_index(drop=True))
    with pytest.raises(FileExistsError):
        gerar_base(pequeno, "desenvolvimento", a)
    adulterada = json.loads((a / "configuracao.json").read_text())
    adulterada["semente"] += 1
    salvar_json(a / "configuracao.json", adulterada)
    with pytest.raises(ValueError, match="Configuração"):
        carregar_dados(a)


def test_historico_respeita_disponibilidade_estrita_e_instancia():
    dados = pd.DataFrame({
        "instancia_id": [0, 0, 0, 0, 1], "cliente_id": ["A"] * 5,
        "data_cotacao": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-05", "2024-01-06"], utc=True),
        "data_desfecho": pd.to_datetime(["2024-01-03", "2024-01-04", "2024-01-10", "2024-01-07", "2024-01-08"], utc=True),
        "aceite": pd.array([1, 0, 1, 1, 0], dtype="Int64"),
    })
    historico = calcular_historico(dados)
    assert historico.historico_observacoes.tolist() == [0, 0, 0, 2, 0]
    assert historico.historico_aceite.iloc[3] == 0.5
    assert historico.historico_aceite.iloc[:3].isna().all()
    dados.loc[2, "aceite"] = 0
    colunas = ["historico_observacoes", "historico_aceites", "historico_aceite", "ultimo_desfecho_historico"]
    assert_frame_equal(historico[colunas], calcular_historico(dados)[colunas])


def test_historico_bate_com_oraculo_e_nao_usa_futuro(dados):
    historico = dados.loc[dados.historico_observacoes > 0].head(50)
    for row in historico.itertuples():
        anteriores = dados.loc[
            (dados.cliente_id == row.cliente_id) & (dados.instancia_id == row.instancia_id)
            & (dados.data_desfecho < row.data_cotacao) & dados.aceite.notna()
        ]
        assert row.historico_observacoes == len(anteriores)
        assert row.historico_aceite == pytest.approx(anteriores.aceite.mean())
        assert row.ultimo_desfecho_historico == anteriores.data_desfecho.max()
    corte = dados.data_cotacao.quantile(0.7)
    alterados = dados.copy()
    mask = alterados.data_desfecho >= corte
    alterados.loc[mask & alterados.aceite.notna(), "aceite"] = 1 - alterados.loc[mask & alterados.aceite.notna(), "aceite"]
    recalculado = calcular_historico(alterados)
    colunas = ["historico_aceite", "historico_observacoes", "ultimo_desfecho_historico"]
    assert_frame_equal(dados.loc[dados.data_cotacao < corte, colunas], recalculado.loc[dados.data_cotacao < corte, colunas])


def test_cortes_temporais_purgam_desfechos(config, dados):
    partes, cortes = separar_temporalmente(dados, config)
    a, b, fim = map(pd.Timestamp, [cortes["corte_treino"], cortes["corte_validacao"], cortes["fim"]])
    assert partes["treino"].data_desfecho.max() < a
    assert partes["treino"].data_cotacao.max() < partes["validacao"].data_cotacao.min()
    assert partes["validacao"].data_desfecho.max() < b
    assert partes["validacao"].data_cotacao.max() < partes["teste"].data_cotacao.min()
    assert partes["teste"].data_desfecho.max() < fim
    ids = [set(parte.cotacao_id) for parte in partes.values()]
    assert not ids[0] & ids[1] and not ids[0] & ids[2] and not ids[1] & ids[2]
    assert cortes["linhas_antes_purga"] == {"treino": 2800, "validacao": 600, "teste": 600}
    assert cortes["excluidas_por_desfecho"] > 0
    assert 0.65 < len(partes["treino"]) / len(dados) < 0.75
    errados = dados.copy()
    idx = errados.index[0]
    errados.loc[idx, "ultimo_desfecho_historico"] = errados.loc[idx, "data_cotacao"]
    with pytest.raises(ValueError, match="Histórico"):
        separar_temporalmente(errados, config)


def test_pipeline_persistencia_baseline_e_monotonia(modelo, config, dados):
    pipeline, pasta, relatorio, metadata = modelo
    prob = prever_probabilidade(pipeline, dados.head(25))
    assert prob.shape == (25,) and np.isfinite(prob).all()
    assert ((prob >= 0) & (prob <= 1)).all()
    assert np.array_equal(prob, prever_probabilidade(carregar_pipeline(pasta), dados.head(25)))
    assert relatorio["monotonicidade_teste"]["relacao_inversa"]
    assert relatorio["monotonicidade_teste"]["violacoes"] == 0
    assert relatorio["avaliacao"]["teste"]["modelo"]["log_loss"] < relatorio["avaliacao"]["teste"]["baseline"]["log_loss"]
    assert set(metadata["atributos"]) <= {"sku", "quantidade", "preco_relativo", "segmento", "historico_aceite", "key_account"}
    assert len(relatorio["avaliacao"]["teste"]["grupos_modelo"]["segmento"]) == 5
    assert set(relatorio["avaliacao"]["teste"]["grupos_modelo"]["key_account"]) == {"False", "True"}
    assert (pasta / "calibracao_teste.csv").exists()


def test_preprocessing_ajustado_somente_no_treino(modelo, config, dados):
    pipeline, _, _, _ = modelo
    partes, _ = separar_temporalmente(dados, config)
    preprocess = pipeline.named_steps["preprocessing"]
    escala = preprocess.named_transformers_["quantidade"].named_steps["escala"]
    assert escala.mean_[0] == pytest.approx(np.log1p(partes["treino"].quantidade).mean())
    imputacao = preprocess.named_transformers_["numericas"].named_steps["imputacao"]
    assert imputacao.statistics_[1] == pytest.approx(partes["treino"].historico_aceite.median())


def test_rotulos_teste_nao_afetam_treino_ou_selecao(modelo, config, dados, tmp_path):
    original, _, relatorio, _ = modelo
    partes, _ = separar_temporalmente(dados, config)
    alterados = dados.copy()
    idx = partes["teste"].index
    alterados.loc[idx, "aceite"] = 1 - alterados.loc[idx, "aceite"]
    pasta = tmp_path / "novo"
    novo, _ = treinar(alterados, config, pasta)
    assert novo["selecionado"] == relatorio["selecionado"]
    assert novo["candidatos"] == relatorio["candidatos"]
    assert np.array_equal(prever_probabilidade(original, dados), prever_probabilidade(carregar_pipeline(pasta), dados))


@pytest.mark.parametrize("coluna,valor", [("quantidade", 0), ("quantidade", 1.5), ("quantidade", np.inf), ("preco_relativo", -1), ("preco_relativo", np.nan), ("historico_aceite", 1.1), ("historico_aceite", np.inf), ("sku", "SKU-999"), ("segmento", "")])
def test_contrato_rejeita_entrada_invalida(dados, coluna, valor):
    entrada = dados.head(1).copy().astype({coluna: object})
    entrada[coluna] = valor
    with pytest.raises((ValueError, TypeError)):
        validar_atributos(entrada)


def test_contrato_cliente_novo_categoria_desconhecida_e_latentes(modelo, dados):
    pipeline, _, _, _ = modelo
    x = dados.head(2).copy()
    x["historico_aceite"] = np.nan
    x["segmento"] = "Segmento novo"
    assert np.isfinite(prever_probabilidade(pipeline, x)).all()
    original = prever_probabilidade(pipeline, x)
    x["probabilidade_latente"] = [0.0, 1.0]
    x["aceite"] = [1, 0]
    assert np.array_equal(original, prever_probabilidade(pipeline, x))
    with pytest.raises(ValueError, match="ausentes"):
        prever_probabilidade(pipeline, x.drop(columns="sku"))
    with pytest.raises(ValueError):
        validar_atributos(x.assign(key_account="sim"), incluir_key_account=True)


def test_metricas_classe_unica_e_grupo_vazio():
    assert avaliar([1, 1], [0.9, 0.8])["roc_auc"] is None
    assert avaliar([], [])["n"] == 0
    m = avaliar([0, 1], [0.1, 0.9])
    assert m["brier"] == pytest.approx(0.01)
    assert sum(b["n"] for b in m["calibracao"]) == 2


def test_config_rejeita_elegibilidade_incompativel(config, tmp_path):
    errada = copy.deepcopy(config)
    errada["elegibilidade"]["FILIAL-01"].append("SKU-300")
    arquivo = tmp_path / "config.json"
    salvar_json(arquivo, errada)
    with pytest.raises(ValueError, match="Elegibilidade"):
        carregar_configuracao(arquivo)


def test_hash_do_pipeline_adulterado(modelo, tmp_path):
    _, pasta, _, _ = modelo
    destino = tmp_path / "adulterado"
    destino.mkdir()
    (destino / "metadados.json").write_bytes((pasta / "metadados.json").read_bytes())
    (destino / "pipeline.joblib").write_bytes(b"conteudo alterado")
    with pytest.raises(ValueError, match="Hash"):
        carregar_pipeline(destino)


def test_hash_dos_dados_adulterados(config, tmp_path):
    pequeno = copy.deepcopy(config)
    pequeno["perfis"]["desenvolvimento"] = 100
    pasta = tmp_path / "dados"
    gerar_base(pequeno, "desenvolvimento", pasta)
    arquivo = pasta / "cotacoes-0000.parquet"
    arquivo.write_bytes(arquivo.read_bytes() + b"alteracao")
    with pytest.raises(ValueError, match="Dados alterados"):
        carregar_dados(pasta)


def test_historico_com_desfechos_totalmente_censurados(dados):
    censurados = dados.head(10).copy()
    censurados["aceite"] = pd.array([pd.NA] * len(censurados), dtype="Int64")
    historico = calcular_historico(censurados)
    assert historico.historico_observacoes.eq(0).all()
    assert historico.historico_aceite.isna().all()
    assert historico.ultimo_desfecho_historico.isna().all()


def test_artefato_versionado_atende_contrato(dados):
    from pathlib import Path

    pasta = Path(__file__).resolve().parents[1] / "modelos/aceite-v1"
    pipeline = carregar_pipeline(pasta)
    assert len(prever_probabilidade(pipeline, dados.head(3))) == 3
    metadata = json.loads((pasta / "metadados.json").read_text())
    assert metadata["versao_implementacao"] == "1.0.0"
    assert metadata["perfil"] == "experimental"
    assert len(metadata["dados_sha256"]) == 50
