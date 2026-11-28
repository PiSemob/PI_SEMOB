import csv
import sys
import time
from collections.abc import Callable
from pathlib import Path

from app.agente import intencao, jev, roteador

PERGUNTAS = Path(__file__).resolve().parents[1] / "tests" / "jev" / "perguntas.csv"


def ler_perguntas(caminho: Path = PERGUNTAS) -> list[dict]:
    with caminho.open(encoding="utf-8") as arquivo:
        return list(csv.DictReader(arquivo))


def avaliar(perguntas: list[dict], decidir_jev: Callable[[str], intencao.Decisao] = jev.decidir) -> list[dict]:
    linhas = []
    for item in perguntas:
        inicio = time.perf_counter()
        escolha = decidir_jev(item["pergunta"])
        milissegundos = (time.perf_counter() - inicio) * 1000
        regras = intencao.decidir(item["pergunta"])
        rota = roteador.combinar(escolha, regras)
        linhas.append({
            "pergunta": item["pergunta"],
            "esperada": item["opcao_esperada"],
            "jev": escolha.opcao,
            "confianca": escolha.confianca,
            "regras": regras.opcao,
            "rota": "esclarecer" if rota.esclarecer else rota.decisao.opcao,
            "milissegundos": milissegundos,
        })
    return linhas


def _percentual(parte: int, total: int) -> str:
    return f"{parte}/{total} ({100 * parte / total:.0f}%)" if total else "0/0"


def resumo(linhas: list[dict]) -> list[str]:
    total = len(linhas)
    acertos_jev = sum(linha["jev"] == linha["esperada"] for linha in linhas)
    acertos_regras = sum(linha["regras"] == linha["esperada"] for linha in linhas)
    acertos_rota = sum(linha["rota"] == linha["esperada"] for linha in linhas)
    esclarecimentos = sum(linha["rota"] == "esclarecer" for linha in linhas)
    faixas = (
        ("alta", lambda c: c >= roteador.CONFIANCA_ALTA),
        ("média", lambda c: roteador.CONFIANCA_MEDIA <= c < roteador.CONFIANCA_ALTA),
        ("baixa", lambda c: c < roteador.CONFIANCA_MEDIA),
    )
    saida = [
        f"Perguntas: {total}",
        f"Jev sozinho:         {_percentual(acertos_jev, total)}",
        f"Regras sozinhas:     {_percentual(acertos_regras, total)}",
        f"Rota final do chat:  {_percentual(acertos_rota, total)}, com {esclarecimentos} pedidos de esclarecimento",
        f"Tempo médio do Jev:  {sum(linha['milissegundos'] for linha in linhas) / max(total, 1):.0f} ms",
        "",
        "Acerto do Jev por faixa de confiança:",
    ]
    for nome, na_faixa in faixas:
        grupo = [linha for linha in linhas if na_faixa(linha["confianca"])]
        saida.append(f"  {nome:<6} {_percentual(sum(g['jev'] == g['esperada'] for g in grupo), len(grupo))}")
    erros = [linha for linha in linhas if linha["jev"] != linha["esperada"]]
    if erros:
        saida += ["", "Erros do Jev:"]
        saida += [
            f"  - {e['pergunta']} | esperada: {e['esperada']} | Jev: {e['jev']} ({e['confianca']:.2f}) | "
            f"regras: {e['regras']}"
            for e in erros
        ]
    return saida


def main() -> None:
    if not jev.disponivel():
        sys.exit("Configure JEV_API_KEY no .env antes de avaliar o Jev.")
    try:
        linhas = avaliar(ler_perguntas())
    except jev.JevIndisponivel as erro:
        sys.exit(f"Não consegui falar com o Jev: {erro}")
    print("\n".join(resumo(linhas)))


if __name__ == "__main__":
    main()
