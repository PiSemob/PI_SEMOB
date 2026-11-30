from functools import lru_cache

import numpy as np

from app.config import PASTA_MODELOS

MODELO = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
PASTA_CACHE = PASTA_MODELOS / "embeddings"


@lru_cache(maxsize=1)
def _modelo():
    from fastembed import TextEmbedding

    return TextEmbedding(MODELO, cache_dir=str(PASTA_CACHE))


def codificar(textos: list[str]) -> np.ndarray:
    if not textos:
        return np.zeros((0, 0), dtype=np.float32)
    vetores = np.array(list(_modelo().embed(list(textos))), dtype=np.float32)
    return vetores / np.maximum(np.linalg.norm(vetores, axis=1, keepdims=True), 1e-12)
