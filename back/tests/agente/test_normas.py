import pytest

from app.agente import normas
from app.agente.ferramentas.base import Resultado


def _dias(destaque):
    return Resultado("dias_atipicos", {"quantidade": 1, "anomalias": [{"destaque": destaque}]}, "", {})


@pytest.mark.parametrize(("destaque", "trecho"), [
    ("nr_viagens: 3.1 desvios abaixo do normal", "não realizadas"),
    ("duracao_media: 2.4 desvios acima do normal", "horário"),
    ("km_por_viagem: 2.0 desvios abaixo do normal", "itinerário"),
    ("nr_veiculos: 4.2 desvios abaixo do normal", "frota reserva"),
])
def test_consulta_segue_o_que_destoou(destaque, trecho):
    assert trecho in normas.consulta_da_anomalia(_dias(destaque))


def test_viagens_atipicas_procuram_horario_e_itinerario():
    consulta = normas.consulta_da_anomalia(Resultado("viagens_atipicas", {"quantidade": 2}, "", {}))
    assert "horário" in consulta and "itinerário" in consulta


@pytest.mark.parametrize("dados", [
    {"quantidade": 1},
    {"anomalias": [{"destaque": None}]},
    {"anomalias": [{"destaque": "coluna_nova: 2 desvios acima"}]},
])
def test_sem_destaque_conhecido_usa_a_consulta_geral(dados):
    assert normas.consulta_da_anomalia(Resultado("dias_atipicos", dados, "", {})) == normas.GERAL
