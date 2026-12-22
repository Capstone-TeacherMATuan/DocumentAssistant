"""Local multilingual embedding wrapper (0 VND API cost).

Default model: intfloat/multilingual-e5-small (384-dim, VN/EN).
Automatically applies E5 query/passage prefixes when using an E5 model.
"""
from __future__ import annotations

import os
import time
from typing import Sequence

import numpy as np


class LocalEmbedder:
    def __init__(self, model_name: str = "intfloat/multilingual-e5-small", device: str | None = None):
        self.model_name = model_name
        self.is_e5 = "e5" in model_name.lower()
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

        t0 = time.perf_counter()
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model_name, device=device or "cpu")
        dim_fn = getattr(self.model, "get_embedding_dimension", self.model.get_sentence_embedding_dimension)
        self.dim = int(dim_fn())
        self.load_time_s = round(time.perf_counter() - t0, 3)

    def encode_passages(self, texts: Sequence[str], batch_size: int = 64, show_progress: bool = False) -> np.ndarray:
        if self.is_e5:
            inputs = [f"passage: {t}" for t in texts]
        else:
            inputs = list(texts)
        vecs = self.model.encode(
            inputs,
            batch_size=batch_size,
            normalize_embeddings=True,
            show_progress_bar=show_progress,
            convert_to_numpy=True,
        )
        return np.asarray(vecs, dtype=np.float32)

    def encode_query(self, query: str) -> np.ndarray:
        text = f"query: {query}" if self.is_e5 else query
        vec = self.model.encode(
            [text],
            batch_size=1,
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )[0]
        return np.asarray(vec, dtype=np.float32)
