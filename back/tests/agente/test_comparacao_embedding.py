import pytest

from app import embedding
from app.agente import intencao
from app.db import vetorial
from scripts import comparar_embedding as cmp


@pytest.fixture(scope="module")
def modelo():
    try:
        embedding.codificar(["teste"])
    except (ImportError, OSError, RuntimeError, ValueError) as erro:
        pytest.skip(f"modelo de embedding indisponível: {erro}")


@pytest.fixture(scope="module")
def buscas(modelo):
    consultas = cmp.ler_csv(cmp.BUSCAS)
    hibrido = vetorial.construir(cmp.NORMAS)
    tfidf = cmp.IndiceTfidfPalavras(hibrido.trechos)
    return {
        "tfidf": cmp.taxa_busca(cmp.avaliar_buscas(consultas, tfidf), 0.05),
        "hibrido": cmp.taxa_busca(cmp.avaliar_buscas(consultas, hibrido), vetorial.NOTA_MINIMA),
        "hibrido_resultados": cmp.avaliar_buscas(consultas, hibrido),
    }


def _total(taxas: dict) -> int:
    return sum(certos for certos, _ in taxas.values())


def test_busca_nova_acerta_bem_mais_que_o_tfidf(buscas):
    assert _total(buscas["hibrido"]) >= _total(buscas["tfidf"]) + 8


def test_busca_nova_entende_sinonimos(buscas):
    assert buscas["hibrido"]["sinonimo"][0] >= buscas["tfidf"]["sinonimo"][0] + 5


def test_busca_nova_tolera_erros_de_digitacao(buscas):
    assert buscas["hibrido"]["digitacao"][0] > buscas["tfidf"]["digitacao"][0]


def test_busca_nova_nao_perde_as_buscas_exatas(buscas):
    certos, total = buscas["hibrido"]["exata"]
    assert certos == total


def test_busca_nova_poe_o_documento_certo_entre_os_tres_primeiros(buscas):
    tema = [r for r in buscas["hibrido_resultados"] if r.esperado]
    assert sum(r.nos_tres for r in tema) / len(tema) >= 0.9


def test_roteamento_por_embedding_aguenta_sinonimos_e_digitacao_melhor_que_as_regras(modelo):
    variacoes = cmp.ler_csv(cmp.VARIACOES)
    exemplos = cmp.ler_csv(cmp.PERGUNTAS_JEV) + cmp.ler_csv(cmp.PERGUNTAS_AGENTE)
    roteador = cmp.RoteadorEmbedding(exemplos)
    regras, _ = cmp.acertos(cmp.avaliar_rotas(variacoes, intencao.decidir))
    por_embedding, total = cmp.acertos(cmp.avaliar_rotas(variacoes, roteador.decidir))
    assert por_embedding >= regras + 8
    assert por_embedding / total >= 0.8


def test_relatorio_sai_inteiro(modelo):
    texto = "\n".join(cmp.relatorio())
    assert "ROTEAMENTO" in texto and "BUSCA NOS DOCUMENTOS" in texto
