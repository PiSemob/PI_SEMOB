from sqlalchemy.engine import Connection

from app.agente import rag
from app.agente.ferramentas.base import Limites, Resultado, indicador, tela

TAMANHO_DA_CITACAO = 400


def citar(trecho: dict, tamanho: int = TAMANHO_DA_CITACAO) -> str:
    texto = " ".join(trecho["texto"].split())
    if len(texto) > tamanho:
        texto = texto[:tamanho].rsplit(" ", 1)[0] + " (...)"
    return f"{trecho['fonte']}: “{texto}”"


def buscar_documentos(conexao: Connection, limites: Limites, consulta) -> Resultado:
    trechos = rag.buscar(str(consulta)[:300])
    if trechos:
        texto = f"O que dizem as normas da SEMOB: {citar(trechos[0])}"
        outros = sorted({t["fonte"] for t in trechos[1:]} - {trechos[0]["fonte"]})
        if outros:
            texto += f" Veja também: {'; '.join(outros)}."
    else:
        texto = "Não encontrei nos documentos da SEMOB nada sobre isso."
    return Resultado(
        "buscar_documentos",
        {"consulta": consulta, "trechos": trechos},
        texto,
        tela("Normas consultadas", [indicador("Trechos encontrados", len(trechos))],
             ["Fonte", "Trecho"], [[t["fonte"], t["texto"][:240]] for t in trechos]),
    )
