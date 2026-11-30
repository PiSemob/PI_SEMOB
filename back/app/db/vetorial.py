import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
from pypdf.errors import PyPdfError
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app import embedding
from app.config import PASTA_DOCUMENTOS, PASTA_MODELOS

ARQUIVO_INDICE = PASTA_MODELOS / "indice_documentos.joblib"
EXTENSOES = (".txt", ".md", ".pdf")
TAMANHO_TRECHO = 900
PESO_EMBEDDING = 0.7
NOTA_MINIMA = 0.2

Codificador = Callable[[list[str]], np.ndarray]
log = logging.getLogger(__name__)


ARTIGO = re.compile(r"(?im)^[ \t]*(?:art\.?|artigo)[ \t]*(\d+[a-z]?)")


@dataclass
class Trecho:
    documento: str
    texto: str
    titulo: str = ""
    referencia: str = ""

    @property
    def fonte(self) -> str:
        nome = self.titulo or Path(self.documento).stem
        return f"{nome}, {self.referencia}" if self.referencia else nome

    @property
    def para_busca(self) -> str:
        return f"{self.titulo}\n{self.texto}" if self.titulo else self.texto


def dividir(texto: str, tamanho: int = TAMANHO_TRECHO) -> list[str]:
    trechos, atual = [], ""
    for paragrafo in (p.strip() for p in texto.split("\n\n")):
        if not paragrafo:
            continue
        if atual and len(atual) + len(paragrafo) > tamanho:
            trechos.append(atual)
            atual = ""
        while len(paragrafo) > tamanho:
            trechos.append(paragrafo[:tamanho])
            paragrafo = paragrafo[tamanho:]
        atual = f"{atual}\n\n{paragrafo}".strip()
    if atual:
        trechos.append(atual)
    return trechos


def titulo_de(texto: str) -> str:
    primeira = next((linha.strip() for linha in texto.splitlines() if linha.strip()), "")
    if not primeira or ARTIGO.match(primeira):
        return ""
    return primeira.lstrip("#").strip()[:150]


def dividir_por_artigo(texto: str, tamanho: int = TAMANHO_TRECHO) -> list[tuple[str, str]]:
    marcas = list(ARTIGO.finditer(texto))
    if not marcas:
        return [("", t) for t in dividir(texto, tamanho)]
    partes = []
    titulo = titulo_de(texto)
    preambulo = texto[: marcas[0].start()].strip().lstrip("#").strip()
    preambulo = preambulo[len(titulo):].strip() if titulo and preambulo.startswith(titulo) else preambulo
    if len(preambulo) >= 80:
        partes += [("", t) for t in dividir(preambulo, tamanho)]
    for atual, seguinte in zip(marcas, [*marcas[1:], None]):
        bloco = texto[atual.start(): seguinte.start() if seguinte else len(texto)].strip()
        partes += [(f"Art. {atual.group(1)}", t) for t in dividir(bloco, tamanho)]
    return partes


def ler_texto(caminho: Path) -> str:
    if caminho.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        return "\n".join(pagina.extract_text() or "" for pagina in PdfReader(caminho).pages)
    return caminho.read_text(encoding="utf-8", errors="replace")


def ler_documentos(pasta: Path = PASTA_DOCUMENTOS) -> list[Trecho]:
    if not pasta.exists():
        return []
    trechos = []
    for caminho in sorted(pasta.rglob("*")):
        if caminho.is_file() and caminho.suffix.lower() in EXTENSOES:
            nome = caminho.relative_to(pasta).as_posix()
            try:
                texto = ler_texto(caminho)
            except (OSError, ValueError, PyPdfError) as erro:
                log.warning("documento ignorado, não deu para ler %s: %s", nome, erro)
                continue
            titulo = titulo_de(texto)
            trechos += [Trecho(nome, t, titulo, ref) for ref, t in dividir_por_artigo(texto)]
    return trechos


class IndiceDocumentos:
    def __init__(self, trechos: list[Trecho], codificar: Codificador = embedding.codificar):
        self.trechos = trechos
        self.codificar = codificar
        self.letras = TfidfVectorizer(strip_accents="unicode", lowercase=True, analyzer="char_wb", ngram_range=(3, 5))
        textos = [t.para_busca for t in trechos]
        self.matriz_letras = self.letras.fit_transform(textos) if trechos else None
        self.matriz_sentido = codificar(textos) if trechos else None

    def notas(self, consulta: str) -> np.ndarray:
        sentido = self.matriz_sentido @ self.codificar([consulta])[0]
        letras = cosine_similarity(self.letras.transform([consulta]), self.matriz_letras)[0]
        return PESO_EMBEDDING * sentido + (1 - PESO_EMBEDDING) * letras

    def buscar(self, consulta: str, quantos: int = 3, minimo: float = NOTA_MINIMA) -> list[Trecho]:
        if self.matriz_letras is None or not consulta.strip():
            return []
        notas = self.notas(consulta)
        return [self.trechos[i] for i in notas.argsort()[::-1][:quantos] if notas[i] >= minimo]


def construir(pasta: Path = PASTA_DOCUMENTOS, codificar: Codificador = embedding.codificar) -> IndiceDocumentos:
    return IndiceDocumentos(ler_documentos(pasta), codificar)


def salvar(indice: IndiceDocumentos, arquivo: Path = ARQUIVO_INDICE) -> None:
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(indice, arquivo)


def carregar(arquivo: Path = ARQUIVO_INDICE) -> IndiceDocumentos | None:
    if not arquivo.exists():
        return None
    indice = joblib.load(arquivo)
    return indice if hasattr(indice, "matriz_sentido") else None
