import logging
from dataclasses import dataclass, field

from sqlalchemy.engine import Connection

from app.agente import (
    ajuda,
    intencao,
    interpretacao,
    llm,
    normas,
    rag,
    roteador,
    seguranca,
    tools,
)
from app.agente.ferramentas.base import Limites, ler_limites
from app.config import config
from app.texto import normalizar

log = logging.getLogger(__name__)

INICIOS_DE_CONTINUACAO = ("e ", "e no", "e na", "e em", "e para", "e pra", "e a ", "e o ", "e os ", "e as ")


@dataclass
class Resposta:
    texto: str
    decisao: dict
    dados: list[dict] = field(default_factory=list)


def _decisao(opcao: str, origem: str, ferramentas: list[str] | None = None, **extra) -> dict:
    return {"opcao": opcao, "origem": origem, "ferramentas": ferramentas or [], **extra}


def responder(mensagem: str, historico: list[dict], conexao: Connection) -> Resposta:
    mensagem = seguranca.limpar_entrada(mensagem)
    if not mensagem:
        return Resposta(ajuda.CAPACIDADES, _decisao("conversa", "regras"))
    resposta_de_ajuda = ajuda.responder(mensagem)
    if resposta_de_ajuda:
        return Resposta(resposta_de_ajuda, _decisao("ajuda", "regras"))
    bloqueio = seguranca.bloqueio(mensagem) or seguranca.pede_alteracao(mensagem)
    if bloqueio:
        log.warning("pedido recusado (%s)", bloqueio.motivo)
        return Resposta(bloqueio.resposta, _decisao("recusado", "seguranca", motivo=bloqueio.motivo))
    limites = ler_limites(conexao)
    if limites is None:
        return Resposta("Ainda não há dados carregados no sistema.", _decisao("consulta", "regras"))
    return _consultar(mensagem, historico, limites, conexao)


def _ultima_pergunta(historico: list[dict]) -> str | None:
    return next((m["texto"] for m in reversed(historico) if m.get("papel") == "usuario"), None)


def _continuacao(mensagem: str, decisao: intencao.Decisao, historico: list[dict], limites: Limites):
    texto = normalizar(mensagem)
    parece = texto.startswith(INICIOS_DE_CONTINUACAO) or decisao.confianca <= 0.5
    anterior = _ultima_pergunta(historico)
    if not (parece or decisao.opcao in ("conversa", "fora_do_escopo")) or not anterior or len(texto.split()) > 8:
        return None
    decisao_anterior = intencao.decidir(anterior)
    if decisao_anterior.opcao in ("conversa", "fora_do_escopo"):
        return None
    pedido = interpretacao.seguimento(mensagem, anterior, decisao_anterior.opcao, limites.primeiro, limites.ultimo)
    return (decisao_anterior, pedido) if pedido else None


def _resposta_direta(rota: roteador.Rota, contexto: dict) -> Resposta | None:
    opcao = rota.decisao.opcao
    if rota.esclarecer:
        return Resposta(roteador.ESCLARECIMENTOS[opcao],
                        _decisao(opcao, rota.origem, esclarecimento=True, **contexto))
    texto = {"fora_do_escopo": ajuda.FORA_DO_ESCOPO, "conversa": ajuda.CAPACIDADES}.get(opcao)
    return Resposta(texto, _decisao(opcao, rota.origem, **contexto)) if texto else None


def _consultar(mensagem: str, historico: list[dict], limites: Limites, conexao: Connection) -> Resposta:
    rota = roteador.decidir(mensagem)
    continuacao = _continuacao(mensagem, rota.decisao, historico, limites)
    if continuacao:
        (decisao, pedido), origem = continuacao, "regras"
    else:
        decisao, origem, pedido = rota.decisao, rota.origem, None
    contexto = {"confianca": decisao.confianca, **({"aviso": rota.aviso} if rota.aviso else {})}
    if rota.mensagem and not continuacao:
        contexto["mensagem_interpretada"] = rota.mensagem
    if pedido is None:
        direta = _resposta_direta(rota, contexto)
        if direta:
            return direta
        pedido = interpretacao.interpretar(decisao.opcao, rota.mensagem or mensagem, limites.primeiro, limites.ultimo)

    if pedido.ferramenta == "viagens_atipicas" and not pedido.argumentos.get("linha"):
        return Resposta(
            "Para procurar viagens atípicas, preciso saber a linha. Exemplo: "
            "\"Tem viagem estranha na linha 04 em agosto?\"",
            _decisao(decisao.opcao, origem, **contexto),
        )
    try:
        resultado = tools.executar(pedido.ferramenta, pedido.argumentos, conexao, limites)
    except ValueError as erro:
        return Resposta(f"Não consegui atender esse pedido: {erro}",
                        _decisao(decisao.opcao, origem, [pedido.ferramenta], **contexto))

    texto = f"{resultado.texto} {pedido.observacao}".strip()
    if not pedido.periodo_explicito:
        texto += " Como a pergunta não citou período, usei os últimos 30 dias com dados."
    dados, trechos, citacao = [resultado.tela], [], ""
    anomalia = resultado.ferramenta in ("dias_atipicos", "viagens_atipicas") and resultado.dados["quantidade"]
    if anomalia and rag.tem_documentos():
        consulta = normas.consulta_da_anomalia(resultado)
        documentos = tools.executar("buscar_documentos", {"consulta": consulta}, conexao, limites)
        trechos = documentos.dados["trechos"]
        if trechos:
            citacao = documentos.texto
            dados.append(documentos.tela)
    texto, redacao = _redigir(mensagem, texto, trechos)
    texto = f"{texto} {citacao}".strip()
    return Resposta(texto, _decisao(decisao.opcao, origem, [pedido.ferramenta], argumentos=pedido.argumentos,
                                    redacao=redacao, **contexto), dados)


def _redigir(mensagem: str, texto: str, trechos: list[dict]) -> tuple[str, str]:
    if not (llm.disponivel() and config.llm_redacao):
        return texto, "codigo"
    try:
        return llm.redigir(mensagem, texto, trechos), "llm"
    except llm.LLMIndisponivel as erro:
        log.warning("redação pela LLM descartada: %s", erro)
        return texto, "codigo"

