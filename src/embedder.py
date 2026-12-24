"""Text -> numbers (embeddings), with a small free model that runs on the processor of this computer.
No Ollama, no GPU and no daily limit. The model is downloaded once (about 130 MB) to data/models."""
import hashlib
import os
import time

import numpy as np

from config import DATA, EMBEDDER, UserError

# Every model was trained with its own words in front of the text
PREFIX = {"nomic-ai/nomic-embed-text-v1.5-Q": ("search_document: ", "search_query: "),
          "BAAI/bge-small-en-v1.5": ("", "Represent this sentence for searching relevant passages: "),
          "snowflake/snowflake-arctic-embed-s": ("", "Represent this sentence for searching relevant passages: ")}
_models = {}
_vectors = {}           # model -> {name of the text: vector}


def load_model(name):
    if name not in _models:
        os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
        try:
            from fastembed import TextEmbedding
            _models[name] = TextEmbedding(name, cache_dir=str(DATA / "models"))
        except Exception as e:
            raise UserError(f"The embedding model {name} did not start. The first time it needs the internet. "
                            f"({type(e).__name__}: {str(e)[:300]})") from e
    return _models[name]


def embed(texts, model=EMBEDDER):
    v = np.array(list(load_model(model).embed(texts, batch_size=16)), dtype=np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def embed_question(text, model=EMBEDDER):
    return embed([PREFIX[model][1] + text], model)[0]


def embed_documents(texts, model=EMBEDDER):
    """Every 100 vectors are saved in data/, so a stopped run continues where it was."""
    texts = [PREFIX[model][0] + t for t in texts]
    names = [hashlib.sha256(t.encode()).hexdigest() for t in texts]
    short = model.split("/")[-1]
    file_names, file_vectors = DATA / f"vectors_{short}.txt", DATA / f"vectors_{short}.f32"
    have = _vectors.setdefault(model, {})
    if not have and file_names.exists() and file_vectors.exists() and file_vectors.stat().st_size:
        old = file_names.read_text().split()
        size = embed(["test"], model).shape[1]
        vectors = np.fromfile(file_vectors, dtype=np.float32)
        n = min(len(old), len(vectors) // size)             # if it stopped in the middle of saving
        vectors = vectors[:n * size].reshape(n, size)
        have.update(zip(old[:n], vectors))
        if n < len(old) or vectors.nbytes != file_vectors.stat().st_size:
            file_names.write_text("".join(x + "\n" for x in old[:n]))
            vectors.tofile(file_vectors)
    # texts of the same length together: less empty space, so it is faster
    todo = sorted({n: t for n, t in zip(names, texts) if n not in have}.items(), key=lambda x: len(x[1]))
    letters, done, start = sum(len(t) for _, t in todo), 0, time.perf_counter()
    for i in range(0, len(todo), 100):
        part = todo[i:i + 100]
        new = embed([t for _, t in part], model)
        with open(file_vectors, "ab") as f:
            f.write(new.tobytes())
        with open(file_names, "a", newline="\n") as f:
            f.write("".join(n + "\n" for n, _ in part))
        have.update(zip([n for n, _ in part], new))
        done += sum(len(t) for _, t in part)
        left = (time.perf_counter() - start) * (letters / done - 1) / 60
        print(f"  embeddings {min(i + 100, len(todo))}/{len(todo)}, about {left:.0f} minutes left", flush=True)
    return np.array([have[n] for n in names])
