import re

from app.agente.ferramentas.base import Resultado

ASSUNTOS = {
    ("nr_viagens", "abaixo"): "viagens programadas e não realizadas, desconto na remuneração da operadora",
    ("nr_viagens", "acima"): "viagens além do programado, alteração da programação de horários",
    ("km_total", "abaixo"): "trajeto encurtado, retorno antes do ponto final, alteração de itinerário",
    ("km_total", "acima"): "desvio de itinerário sem autorização",
    ("km_por_viagem", "abaixo"): "trajeto encurtado, retorno antes do ponto final, alteração de itinerário",
    ("km_por_viagem", "acima"): "desvio de itinerário sem autorização",
    ("duracao_media", "acima"): "atraso, descumprimento do horário programado de partida",
    ("duracao_media", "abaixo"): "velocidade excessiva, viagem mais curta que o programado",
    ("nr_veiculos", "abaixo"): "falta de veículos, frota reserva, substituição de veículo avariado",
    ("nr_veiculos", "acima"): "uso da frota reserva, substituição de veículos",
}
VIAGENS_ATIPICAS = (
    "viagem com duração ou quilometragem fora do programado, atraso, descumprimento de horário, "
    "alteração de itinerário"
)
GERAL = "irregularidade na operação, fiscalização e penalidades da operadora"
DESTAQUE = re.compile(r"^(\w+):.*\b(acima|abaixo)\b")


def consulta_da_anomalia(resultado: Resultado) -> str:
    if resultado.ferramenta == "viagens_atipicas":
        return VIAGENS_ATIPICAS
    anomalias = resultado.dados.get("anomalias") or []
    destaque = DESTAQUE.match(str(anomalias[0].get("destaque") or "")) if anomalias else None
    if destaque:
        return ASSUNTOS.get((destaque.group(1), destaque.group(2)), GERAL)
    return GERAL
