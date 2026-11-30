import re
import unicodedata
from difflib import get_close_matches
from functools import lru_cache


def normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sem_acento.lower()).strip()


VOCABULARIO = frozenset((
    "janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro",
    "dezembro", "semana", "semanas", "quinzena", "quinzenas", "ultima", "ultimas", "ultimo", "ultimos", "proxima",
    "proximas", "proximo", "proximos", "amanha", "ontem", "hoje", "passada", "passado", "anterior", "feriado",
    "linha", "linhas", "viagem", "viagens", "passageiro", "passageiros", "quilometragem", "veiculo", "veiculos",
    "onibus", "frota", "credito", "creditos", "vendas", "venda", "cumprimento", "horario", "horarios", "partida",
    "partidas", "gratuidade", "pagantes", "realizada", "realizadas", "realizado", "iniciada", "iniciadas",
    "terminada", "terminadas", "utilizacao", "demanda", "catraca", "previsao", "prever", "projecao", "estimativa",
    "compare", "comparar", "comparacao", "cresceram", "aumentou", "aumentaram", "caiu", "cairam", "diminuiu",
    "diminuiram", "melhorou", "piorou", "estranho", "estranha", "estranhos", "estranhas", "atipico", "atipica",
    "atipicos", "atipicas", "padrao", "anomalia", "anomalias", "irregular", "irregularidade", "operacao", "normal",
    "suspeito"
))
PALAVRAS_CERTAS = frozenset((
    "maior", "maiores", "menor", "menores", "melhor", "melhores", "aumentar", "diminuir", "previsto", "prevista",
    "passa", "passam", "passaram", "passou", "comparadas", "comparados", "semanal", "mensal", "anteriores",
    "irregulares", "descumprimento", "manha", "tinha", "sairam", "terminal", "terminais", "previa", "previas",
    "lindas"
))
TAMANHO_MINIMO = 5
SEMELHANCA = 0.8
POR_INICIAL = {inicial: [v for v in VOCABULARIO if v[0] == inicial] for inicial in {v[0] for v in VOCABULARIO}}


@lru_cache(maxsize=4096)
def _corrigir_palavra(palavra: str) -> str:
    if (len(palavra) < TAMANHO_MINIMO or palavra in VOCABULARIO or palavra in PALAVRAS_CERTAS
            or not palavra.isalpha()):
        return palavra
    parecidas = get_close_matches(palavra, POR_INICIAL.get(palavra[0], []), n=1, cutoff=SEMELHANCA)
    return parecidas[0] if parecidas else palavra


def corrigir_digitacao(texto_normalizado: str) -> str:
    return re.sub(r"[a-z]+", lambda achado: _corrigir_palavra(achado.group()), texto_normalizado)
