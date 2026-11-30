from datetime import date

import pytest

from app.agente import intencao, interpretacao
from app.texto import corrigir_digitacao, normalizar


@pytest.mark.parametrize(("errada", "certa"), [
    ("agoso", "agosto"), ("agsto", "agosto"), ("julio", "julho"), ("pasageiros", "passageiros"),
    ("quilometragen", "quilometragem"), ("viajens", "viagens"), ("estranio", "estranho"), ("linah", "linha"),
])
def test_corrige_palavras_do_dominio(errada, certa):
    assert corrigir_digitacao(errada) == certa


@pytest.mark.parametrize("certa", [
    "maior", "melhor", "previsto", "manha", "tinha", "terminal", "descumprimento", "sairam", "maio", "dia",
    "quantas", "rodaram",
])
def test_nao_mexe_em_palavras_certas(certa):
    assert corrigir_digitacao(certa) == certa


def test_mantem_numeros_e_pontuacao():
    assert corrigir_digitacao(normalizar("Linha 04 em agoso, 12/08?")) == "linha 04 em agosto, 12/08?"


def test_periodo_com_erro_de_digitacao_e_reconhecido():
    pedido = interpretacao.interpretar("consulta", "Quilometragen da frota em julio", date(2026, 7, 1),
                                       date(2026, 9, 14))
    assert (pedido.argumentos["inicio"], pedido.argumentos["fim"]) == ("2026-07-01", "2026-07-31")
    assert pedido.periodo_explicito


def test_metrica_com_erro_de_digitacao_e_reconhecida():
    pedido = interpretacao.interpretar("previsao", "Quantos pasageiros vamos ter amanha?", date(2026, 7, 1),
                                       date(2026, 9, 14))
    assert pedido.argumentos["alvo"] == "passageiros"


def test_regras_tambem_usam_a_correcao():
    assert intencao.decidir("Os passageros cresseram em setembro?").opcao == "comparacao"
