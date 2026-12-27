"""Tests of saving the embeddings, with a fake model."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import embedder
from config import LOCAL_EMBEDDER


def test_a_stopped_run_continues(monkeypatch, tmp_path):
    seen = []

    class Fake:
        def embed(self, texts, batch_size):
            seen.extend(texts)
            return [np.array([len(t), 1.0, 2.0]) for t in texts]

    monkeypatch.setattr(embedder, "load_model", lambda name: Fake())
    monkeypatch.setattr(embedder, "DATA", tmp_path)
    monkeypatch.setattr(embedder, "_vectors", {})
    texts = ["one", "three", "one"] + [f"text number {n}" for n in range(150)]
    first = embedder.embed_documents(texts, LOCAL_EMBEDDER)
    assert len(seen) == 152 and all(t.startswith("search_document: ") for t in seen)       # the same text only once
    embedder._vectors.clear()                                   # as after a restart
    with open(next(tmp_path.glob("*.f32")), "ab") as f:         # stopped in the middle of saving
        f.write(b"1234")
    second = embedder.embed_documents(texts + ["new"], LOCAL_EMBEDDER)
    assert np.allclose(first, second[:-1]) and seen[152:] == ["test", "search_document: new"]
    embedder._vectors.clear()
    assert np.allclose(second, embedder.embed_documents(texts + ["new"], LOCAL_EMBEDDER))
