import csv
import sys
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app import embedding
from app.agente import intencao, jev, llm, normas
from app.agente import roteador as roteador_do_chat
from app.agente.ferramentas import documentos
from app.agente.ferramentas.base import Resultado
from app.config import config
from app.db import vetorial

TESTES = Path(__file__).resolve().parents[1] / "tests"
PERGUNTAS_JEV = TESTES / "jev" / "perguntas.csv"
PERGUNTAS_AGENTE = TESTES / "agente" / "perguntas.csv"
COMPARACAO = TESTES / "agente" / "comparacao"
VARIACOES = COMPARACAO / "variacoes.csv"
BUSCAS = COMPARACAO / "buscas.csv"
BUSCAS_VALIDACAO = COMPARACAO / "buscas_validacao.csv"
NORMAS = COMPARACAO / "normas"


def ler_csv(caminho: Path) -> list[dict]:
    with caminho.open(encoding="utf-8") as arquivo:
        return list(csv.DictReader(arquivo))


class RoteadorEmbedding:

    def __init__(self, exemplos: list[dict], codificar=embedding.codificar, vizinhos: int = 2):
        self.codificar = codificar
        self.vizinhos = vizinhos
        self.opcoes = np.array([e["opcao_esperada"] for e in exemplos])
        self.matriz = codificar([e["pergunta"] for e in exemplos])

    def decidir(self, pergunta: str) -> intencao.Decisao:
        notas = self.matriz @ self.codificar([pergunta])[0]
        por_opcao = {}
        for opcao in np.unique(self.opcoes):
            melhores = np.sort(notas[self.opcoes == opcao])[::-1][: self.vizinhos]
            por_opcao[opcao] = float(melhores.mean())
        escolhida = max(por_opcao, key=por_opcao.get)
        return intencao.Decisao(escolhida, round(por_opcao[escolhida], 3))


CORTE_EMBEDDING = 0.6


def embedding_ou_regras(roteador: RoteadorEmbedding, corte: float = CORTE_EMBEDDING):
    def decidir(pergunta: str) -> intencao.Decisao:
        escolha = roteador.decidir(pergunta)
        return escolha if escolha.confianca >= corte else intencao.decidir(pergunta)
    return decidir


def avaliar_rotas(perguntas: list[dict], decidir: Callable[[str], intencao.Decisao]) -> list[dict]:
    return [
        {**p, "obtida": decidir(p["pergunta"]).opcao}
        for p in perguntas
    ]


def acertos(linhas: list[dict], esperado: str = "opcao_esperada", obtido: str = "obtida") -> tuple[int, int]:
    return sum(linha[esperado] == linha[obtido] for linha in linhas), len(linhas)


class IndiceTfidfPalavras:

    def __init__(self, trechos: list[vetorial.Trecho]):
        self.trechos = trechos
        self.vetorizador = TfidfVectorizer(strip_accents="unicode", lowercase=True, ngram_range=(1, 2))
        self.matriz = self.vetorizador.fit_transform([t.texto for t in trechos])

    def notas(self, consulta: str) -> np.ndarray:
        return cosine_similarity(self.vetorizador.transform([consulta]), self.matriz)[0]


class IndiceSoEmbedding:
    def __init__(self, indice: vetorial.IndiceDocumentos):
        self.trechos, self.indice = indice.trechos, indice

    def notas(self, consulta: str) -> np.ndarray:
        return self.indice.matriz_sentido @ self.indice.codificar([consulta])[0]


@dataclass
class ResultadoBusca:
    consulta: str
    categoria: str
    esperado: str
    primeiro: str
    nota: float
    nos_tres: bool

    def mostrado(self, minimo: float) -> str:
        return self.primeiro if self.nota >= minimo else ""


def avaliar_buscas(buscas: list[dict], indice) -> list[ResultadoBusca]:
    resultados = []
    for b in buscas:
        notas = indice.notas(b["consulta"])
        ordem = notas.argsort()[::-1]
        documentos = [indice.trechos[i].documento for i in ordem]
        resultados.append(ResultadoBusca(
            b["consulta"], b["categoria"], b["documento_esperado"], documentos[0], float(notas[ordem[0]]),
            b["documento_esperado"] in documentos[:3],
        ))
    return resultados


def taxa_busca(resultados: list[ResultadoBusca], minimo: float) -> dict[str, tuple[int, int]]:
    por_categoria = defaultdict(lambda: [0, 0])
    for r in resultados:
        por_categoria[r.categoria][0] += r.mostrado(minimo) == r.esperado
        por_categoria[r.categoria][1] += 1
    return {c: tuple(v) for c, v in por_categoria.items()}


TENTATIVAS_LLM = 6
TEMPOS_LLM: list[float] = []


def _cronometrar(funcao, *args, **kwargs):
    inicio = time.perf_counter()
    try:
        return funcao(*args, **kwargs)
    finally:
        TEMPOS_LLM.append(time.perf_counter() - inicio)


def rota_pela_llm(pergunta: str) -> intencao.Decisao:
    try:
        return _cronometrar(llm.rotear, pergunta, tentativas=TENTATIVAS_LLM)
    except llm.LLMIndisponivel as erro:
        return intencao.Decisao(f"(falhou: {str(erro)[:60]})", 0.0)


ANOMALIAS = [
    ("Teve algum dia atípico na linha 04 em agosto?", "dias_atipicos",
     "nr_viagens: 3.1 desvios abaixo do normal", ("O Isolation Forest apontou 2 dias fora do padrão na linha 04 "
     "de 01/08/2026 a 31/08/2026. A mais atípica foi a linha 04 em 12/08/2026 (nr_viagens: 3.1 desvios abaixo "
     "do normal)."), {"viagens_nao_realizadas.md"}),
    ("Tem algo estranho na operação essa semana?", "dias_atipicos",
     "duracao_media: 2.6 desvios acima do normal", ("O Isolation Forest apontou 3 combinações de dia e linha fora "
     "do padrão de 08/09/2026 a 14/09/2026. A mais atípica foi a linha 07 em 10/09/2026 (duracao_media: 2.6 "
     "desvios acima do normal)."), {"horario.md"}),
    ("Alguma linha saiu do padrão em julho?", "dias_atipicos",
     "km_por_viagem: 2.2 desvios abaixo do normal", ("O Isolation Forest apontou 1 combinação de dia e linha fora "
     "do padrão de 01/07/2026 a 31/07/2026. A mais atípica foi a linha 03 em 19/07/2026 (km_por_viagem: 2.2 "
     "desvios abaixo do normal)."), {"itinerario.md"}),
    ("Quais dias fugiram do normal na linha 08?", "dias_atipicos",
     "nr_veiculos: 3.4 desvios abaixo do normal", ("O Isolation Forest apontou 1 dia fora do padrão na linha 08 "
     "de 01/08/2026 a 31/08/2026. A mais atípica foi a linha 08 em 05/08/2026 (nr_veiculos: 3.4 desvios abaixo "
     "do normal)."), {"frota.md"}),
    ("A linha 02 rodou demais em agosto?", "dias_atipicos",
     "km_total: 2.9 desvios acima do normal", ("O Isolation Forest apontou 1 dia fora do padrão na linha 02 de "
     "01/08/2026 a 31/08/2026. A mais atípica foi a linha 02 em 22/08/2026 (km_total: 2.9 desvios acima do "
     "normal)."), {"itinerario.md"}),
    ("Tem viagem estranha na linha 04 em agosto?", "viagens_atipicas", None,
     ("O DBSCAN encontrou 4 viagens da linha 04 que não se parecem com nenhuma outra de 01/08/2026 a 31/08/2026 "
     "(duração, quilometragem e horário)."), {"horario.md", "itinerario.md"}),
]
SEM_NORMAS = [
    ("Quantas viagens a linha 04 fez em agosto?", ("A linha 04 fez 5.848 viagens de 01/08/2026 a 31/08/2026, "
     "com 41.233,5 km rodados.")),
    ("Compare julho com agosto", "Viagens: 61.204 em julho e 63.118 em agosto (alta de 3,1%)."),
]


def _resultado_de_anomalia(ferramenta: str, destaque: str | None) -> Resultado:
    anomalias = [{"destaque": destaque}] if destaque else []
    return Resultado(ferramenta, {"quantidade": 1, "anomalias": anomalias}, "", {})


def relatorio_anomalias(detalhes: bool = False) -> list[str]:
    saida = ["", "=" * 78, "3. NORMA CERTA DEPOIS DE UMA ANOMALIA (busca nova nas normas fictícias)", "=" * 78]
    indice = vetorial.construir(NORMAS)
    antiga = nova = 0
    casos = []
    for mensagem, ferramenta, destaque, texto, esperados in ANOMALIAS:
        consulta_nova = normas.consulta_da_anomalia(_resultado_de_anomalia(ferramenta, destaque))
        achados_antigos = indice.buscar(f"{mensagem} irregularidade")
        achados_novos = indice.buscar(consulta_nova)
        acerto_antigo = bool(achados_antigos) and achados_antigos[0].documento in esperados
        acerto_novo = bool(achados_novos) and achados_novos[0].documento in esperados
        antiga, nova = antiga + acerto_antigo, nova + acerto_novo
        casos.append((mensagem, texto, achados_novos, esperados))
        if detalhes:
            saida.append(f"  {mensagem!r}: antes {achados_antigos[0].fonte if achados_antigos else '(nada)'} "
                         f"| agora {achados_novos[0].fonte if achados_novos else '(nada)'}")
    saida += [f"  consulta antiga (pergunta + 'irregularidade'):  {_pct(antiga, len(ANOMALIAS))}",
              f"  consulta pelo que destoou (normas.py):          {_pct(nova, len(ANOMALIAS))}"]
    if llm.disponivel():
        saida += relatorio_redacao(casos, detalhes)
    return saida


def relatorio_redacao(casos, detalhes: bool) -> list[str]:
    saida = ["", "=" * 78, f"4. REDAÇÃO PELA LLM ({config.llm_modelo})", "=" * 78]
    aprovadas = citou = com_normas = 0
    exemplos = []
    cenarios = [(m, t, [_dict(x) for x in a], e) for m, t, a, e in casos]
    cenarios += [(m, t, [], set()) for m, t in SEM_NORMAS]
    for mensagem, texto, trechos, esperados in cenarios:
        citacao = f" O que dizem as normas da SEMOB: {documentos.citar(trechos[0])}" if trechos else ""
        try:
            resposta = _cronometrar(llm.redigir, mensagem, texto, trechos, tentativas=TENTATIVAS_LLM)
            aprovadas += 1
        except llm.LLMIndisponivel as erro:
            resposta = f"[DESCARTADA → chat usa o texto do código] {erro}"
        if trechos:
            com_normas += 1
            fontes_certas = [t["fonte"] for t in trechos if t["documento"] in esperados]
            citou += any(fonte.split(",")[-1].strip() in resposta for fonte in fontes_certas)
        exemplos.append((mensagem, texto + citacao, resposta + citacao))
    saida += [f"  passou na conferência (sem número nem artigo inventado): {_pct(aprovadas, len(cenarios))}",
              f"  citou o artigo da norma certa, quando havia norma:      {_pct(citou, com_normas)}"]
    if TEMPOS_LLM:
        saida.append(f"  tempo por chamada à LLM: mediana {np.median(TEMPOS_LLM):.1f} s, máximo {max(TEMPOS_LLM):.1f} s "
                     f"(inclui esperas por limite de uso)")
    saida.append("")
    for mensagem, texto, resposta in exemplos if detalhes else exemplos[:3]:
        saida += [f"  PERGUNTA: {mensagem}", f"  CÓDIGO:   {texto}", f"  LLM:      {resposta}", ""]
    return saida


def _dict(trecho: vetorial.Trecho) -> dict:
    return {"documento": trecho.documento, "fonte": trecho.fonte, "texto": trecho.texto}


def _pct(certos: int, total: int) -> str:
    return f"{certos}/{total} ({100 * certos / total:.0f}%)" if total else "-"


def _por_categoria(linhas: list[dict]) -> str:
    grupos = defaultdict(list)
    for linha in linhas:
        grupos[linha.get("categoria", "original")].append(linha)
    return "  ".join(f"{c}: {_pct(*acertos(g))}" for c, g in sorted(grupos.items()))


def relatorio(detalhes: bool = False) -> list[str]:
    saida = ["=" * 78, "1. ROTEAMENTO (para qual opção do cardápio a pergunta vai)", "=" * 78]
    jev_set, agente_set, variacoes = ler_csv(PERGUNTAS_JEV), ler_csv(PERGUNTAS_AGENTE), ler_csv(VARIACOES)
    conjuntos = [
        ("tests/jev/perguntas.csv", jev_set, agente_set),
        ("tests/agente/perguntas.csv", agente_set, jev_set),
        ("comparacao/variacoes.csv", variacoes, jev_set + agente_set),
    ]
    for nome, perguntas, exemplos in conjuntos:
        roteador = RoteadorEmbedding(exemplos)
        metodos = [("regras (atual, sem chave do Jev)", intencao.decidir)]
        if jev.disponivel():
            metodos.append(("Jev", jev.decidir))
        metodos += [("embedding", roteador.decidir),
                    (f"embedding (nota >= {CORTE_EMBEDDING}) senão regras", embedding_ou_regras(roteador))]
        if llm.disponivel():
            metodos.append((f"LLM ({config.llm_modelo})", rota_pela_llm))
        if jev.disponivel() or llm.disponivel():
            metodos.append(("rota final do chat (Jev → LLM → regras)", lambda p: roteador_do_chat.decidir(p).decisao))
        saida += ["", f"{nome}  ({len(perguntas)} perguntas; exemplos do embedding: {len(exemplos)})"]
        for rotulo, decidir in metodos:
            linhas = avaliar_rotas(perguntas, decidir)
            saida.append(f"  {rotulo:<34} {_pct(*acertos(linhas)):<13} {_por_categoria(linhas)}")
            if detalhes:
                saida += [f"      x {e['pergunta']} | esperada {e['opcao_esperada']} | obtida {e['obtida']}"
                          for e in linhas if e["opcao_esperada"] != e["obtida"]]

    saida += ["", "=" * 78, "2. BUSCA NOS DOCUMENTOS (o que o chat mostraria, já com o corte de nota)", "=" * 78]
    hibrido = vetorial.construir(NORMAS)
    trechos = hibrido.trechos
    indices = [
        ("TF-IDF de palavras (anterior)", IndiceTfidfPalavras(trechos), 0.05),
        ("só embedding", IndiceSoEmbedding(hibrido), vetorial.NOTA_MINIMA),
        ("embedding + letras (novo)", hibrido, vetorial.NOTA_MINIMA),
    ]
    saida.append(f"{len(trechos)} trechos (um por artigo) de {len({t.documento for t in trechos})} normas "
                 f"fictícias. 'fora' = deve não mostrar nada.")
    for conjunto, caminho in (("ajuste (peso e corte escolhidos aqui)", BUSCAS),
                              ("validação (nunca usado para escolher)", BUSCAS_VALIDACAO)):
        buscas = ler_csv(caminho)
        saida += ["", f"Consultas de {conjunto}: {len(buscas)}"]
        saida += _linhas_busca(buscas, indices, detalhes)
    return saida


def _linhas_busca(buscas, indices, detalhes) -> list[str]:
    saida = []
    for rotulo, indice, minimo in indices:
        resultados = avaliar_buscas(buscas, indice)
        taxas = taxa_busca(resultados, minimo)
        total = (sum(c for c, _ in taxas.values()), sum(t for _, t in taxas.values()))
        tema = [r for r in resultados if r.esperado]
        nos_tres = sum(r.nos_tres for r in tema)
        partes = "  ".join(f"{c}: {_pct(*v)}" for c, v in sorted(taxas.items()))
        saida.append(f"  {rotulo:<30} corte {minimo:.2f}  total {_pct(*total):<13} {partes}  "
                     f"| certo entre os 3: {_pct(nos_tres, len(tema))}")
        if detalhes:
            saida += [f"      x {r.consulta!r} | esperado {r.esperado or '(nada)'} | mostrou "
                      f"{r.mostrado(minimo) or '(nada)'} (nota {r.nota:.2f}, 1º {r.primeiro})"
                      for r in resultados if r.mostrado(minimo) != r.esperado]
    return saida


def main() -> None:
    detalhes = "--detalhes" in sys.argv
    saida = relatorio(detalhes) + relatorio_anomalias(detalhes)
    if not llm.disponivel():
        saida += ["", "LLM: sem LLM_API_KEY no .env, partes da LLM puladas."]
    print("\n".join(saida))


if __name__ == "__main__":
    main()
