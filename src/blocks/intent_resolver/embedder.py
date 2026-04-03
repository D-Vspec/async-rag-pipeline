from sentence_transformers import SentenceTransformer
from typing import List
import numpy as np

_model_cache: dict[str, SentenceTransformer] = {}


def get_model(model_name: str) -> SentenceTransformer:
    if model_name not in _model_cache:
        _model_cache[model_name] = SentenceTransformer(model_name)
    return _model_cache[model_name]


def embed(text: str, model_name: str) -> List[float]:
    model = get_model(model_name)
    vector = model.encode(text, normalize_embeddings=True)
    return vector.tolist()


def embed_batch(texts: List[str], model_name: str) -> List[List[float]]:
    model = get_model(model_name)
    vectors = model.encode(texts, normalize_embeddings=True, batch_size=32)
    return vectors.tolist()


def embedding_dim(model_name: str) -> int:
    model = get_model(model_name)
    return model.get_sentence_embedding_dimension()
