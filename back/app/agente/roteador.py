import logging
from dataclasses import dataclass

from app.agente import intencao, jev

log = logging.getLogger(__name__)

CONFIANCA_ALTA = 0.6
CONFIANCA_MEDIA = 0.3

ESCLARECIMENTOS = {
    "consulta": (
        "Você quer um número da operação? Diga o que medir e o período, por exemplo: "
        "\"Quantas viagens a linha 04 fez em agosto?\""
    ),
    "comparacao": "Você quer comparar dois períodos? Diga quais, por exemplo: \"Compare julho com agosto.\"",
    "isolation_forest": (
        "Você quer saber se algum dia fugiu do padrão? Por exemplo: \"Teve algum dia atípico na última semana?\""
    ),
    "dbscan": (
        "Você quer ver viagens estranhas de uma linha? Diga a linha e o período, por exemplo: "
        "\"Tem viagem estranha na linha 04 em agosto?\""
    ),
    "previsao": "Você quer uma previsão? Diga o que prever, por exemplo: \"Quantos passageiros nos próximos 7 dias?\"",
}


@dataclass(frozen=True)
class Rota:
    decisao: intencao.Decisao
    origem: str
    esclarecer: bool = False
    aviso: str | None = None


def combinar(escolha: intencao.Decisao, regras: intencao.Decisao) -> Rota:
    if escolha.confianca >= CONFIANCA_ALTA or escolha.opcao == regras.opcao:
        return Rota(escolha, "jev")
    if escolha.confianca >= CONFIANCA_MEDIA and escolha.opcao in ESCLARECIMENTOS:
        return Rota(escolha, "jev", esclarecer=True)
    return Rota(regras, "regras", aviso=f"Jev com confiança baixa ({escolha.confianca:.2f}) em {escolha.opcao}.")


def decidir(mensagem: str) -> Rota:
    regras = intencao.decidir(mensagem)
    if not jev.disponivel():
        return Rota(regras, "regras")
    try:
        escolha = jev.decidir(mensagem)
    except jev.JevIndisponivel as erro:
        log.warning("Jev indisponível, decidindo por regras: %s", erro)
        return Rota(regras, "regras", aviso=str(erro))
    return combinar(escolha, regras)
