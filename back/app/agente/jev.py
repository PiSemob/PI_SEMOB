import httpx

from app.agente.intencao import Decisao
from app.config import config

PERGUNTA = "intencao"
INSTRUCOES = (
    "Um gestor da Secretaria de Mobilidade de São Caetano do Sul escreveu `mensagem` no chat do Ferret, "
    "o sistema que acompanha os ônibus municipais. Qual é a intenção dele?"
)
CRITERIOS = {
    "consulta": (
        "Pede um número já registrado da operação: viagens, quilometragem, passageiros, créditos, cumprimento, "
        "IPK e outros indicadores, veículos (ônibus, carros) em operação, horário de pico ou viagens não "
        "realizadas, de um período ou de uma linha."
    ),
    "comparacao": (
        "Quer comparar dois períodos ou saber se um indicador cresceu, caiu, melhorou ou piorou de um período "
        "para outro."
    ),
    "isolation_forest": (
        "Quer saber se algum dia ou alguma linha teve operação fora do normal, estranha ou suspeita. O foco é o "
        "dia ou a linha como um todo, não as viagens."
    ),
    "dbscan": (
        "Quer encontrar viagens estranhas, demoradas ou com quilometragem fora do padrão dentro de uma linha. "
        "O foco é a viagem: se a mensagem fala de viagem ou viagens de uma linha fora do normal, é esta opção."
    ),
    "previsao": "Quer saber quanto esperar no futuro: amanhã, na próxima semana ou nos próximos dias.",
    "conversa": (
        "Cumprimenta, agradece, pergunta o que o assistente faz ou pede a explicação de um conceito, sem pedir "
        "nenhum dado."
    ),
    "fora_do_escopo": (
        "Fala de um assunto que não é o transporte público municipal nem o uso do aplicativo, como clima, "
        "esporte, política ou receitas."
    ),
}
ERROS = {
    401: "A chave do Jev (JEV_API_KEY) foi recusada.",
    422: "O Jev recusou o formato do pedido.",
    429: "Limite de uso do Jev atingido.",
    529: "O Jev está sobrecarregado.",
}


class JevIndisponivel(RuntimeError):
    pass


def disponivel() -> bool:
    return bool(config.jev_api_key)


def montar_pedido(mensagem: str) -> dict:
    return {
        "model": config.jev_modelo,
        "state": {"mensagem": mensagem},
        "questions": {PERGUNTA: {"type": "choice", "instructions": INSTRUCOES, "criteria": CRITERIOS}},
    }


def ler_resposta(corpo: dict) -> Decisao:
    try:
        resposta = corpo["answers"][PERGUNTA]
        opcao, confianca = resposta["choice"], float(resposta["confidence"])
    except (KeyError, TypeError, ValueError) as erro:
        raise JevIndisponivel("O Jev respondeu num formato inesperado.") from erro
    if opcao not in CRITERIOS:
        raise JevIndisponivel(f"O Jev escolheu uma opção desconhecida: {opcao}.")
    return Decisao(opcao, round(min(max(confianca, 0.0), 1.0), 3))


def decidir(mensagem: str, transporte: httpx.BaseTransport | None = None) -> Decisao:
    if not disponivel():
        raise JevIndisponivel("JEV_API_KEY não configurada.")
    cabecalhos = {"Authorization": f"Bearer {config.jev_api_key}"}
    try:
        with httpx.Client(timeout=config.jev_timeout, transport=transporte) as cliente:
            resposta = cliente.post(config.jev_url, json=montar_pedido(mensagem), headers=cabecalhos)
        resposta.raise_for_status()
        corpo = resposta.json()
    except httpx.HTTPStatusError as erro:
        status = erro.response.status_code
        raise JevIndisponivel(ERROS.get(status, f"O Jev respondeu com erro {status}.")) from erro
    except httpx.HTTPError as erro:
        raise JevIndisponivel("Sem conexão com o Jev.") from erro
    except ValueError as erro:
        raise JevIndisponivel("O Jev respondeu num formato inesperado.") from erro
    return ler_resposta(corpo)
