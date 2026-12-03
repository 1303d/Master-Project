"""Local sentence embeddings for the task taxonomy (no API). The same pinned models as the skill pipeline.

bge   = BAAI/bge-small-en-v1.5 @ 5c38ec7c (data/processed/.../canonical_er/embedding_model.json)
minilm = sentence-transformers/all-MiniLM-L6-v2 @ 1110a243 (stability re-run only; reports/stability/2026-11-27)
Vectors are L2-normalised, so a dot product is the cosine similarity. Models load from the local cache only.
"""
from __future__ import annotations

import os

import numpy as np

MODELS = {"bge": ("BAAI/bge-small-en-v1.5", "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"),
          "minilm": ("sentence-transformers/all-MiniLM-L6-v2", "1110a243fdf4706b3f48f1d95db1a4f5529b4d41")}
_cache: dict = {}


def encoder(name: str = "bge"):
    """A function texts -> normalised float32 matrix."""
    if name not in _cache:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        import torch
        from sentence_transformers import SentenceTransformer
        model_id, rev = MODELS[name]
        dev = "cuda" if torch.cuda.is_available() else "cpu"
        m = SentenceTransformer(model_id, revision=rev, device=dev)
        _cache[name] = lambda texts: np.asarray(m.encode(list(texts), batch_size=128, normalize_embeddings=True,
                                                         show_progress_bar=False), dtype=np.float32)
    return _cache[name]
