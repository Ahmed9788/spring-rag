"""Text -> numbers (embeddings). EMBEDDER in config.py chooses the model:
a small free one on the processor of this computer (downloaded once, about 130 MB, to data/models),
or a bigger one on a server, with the OpenCode Go plan."""
import hashlib
import json
import os
import time
from urllib.request import Request

import numpy as np

from config import DATA, EMBEDDER, UserError

# Every model was trained with its own words in front of the text
PREFIX = {"nomic-ai/nomic-embed-text-v1.5-Q": ("search_document: ", "search_query: "),
          "BAAI/bge-small-en-v1.5": ("", "Represent this sentence for searching relevant passages: "),
          "snowflake/snowflake-arctic-embed-s": ("", "Represent this sentence for searching relevant passages: ")}
# On a server, paid by the OpenCode Go plan
REMOTE = {"qwen3-embedding-8b": ("", "Instruct: Given a question, retrieve documentation passages that answer it\nQuery:"),
          "text-embedding-3-small": ("", ""),
          "gemini-embedding-2": ("title: none | text: ", "task: question answering | query: ")}
PREFIX.update(REMOTE)
KEEP = {"qwen3-embedding-8b": 1024}      # only the first numbers of each vector: as good as all 4096, and a file of 27 MB, not 108
_models = {}
_asked = {}             # (model, question) -> vector
_vectors = {}           # (model, folder) -> {name of the text: vector}


class RemoteModel:
    def __init__(self, name):
        self.name = name

    def embed(self, texts, batch_size):
        import gemini
        for i in range(0, len(texts), 50):
            body = json.dumps({"model": self.name, "input": texts[i:i + 50]}).encode()
            r = gemini.send(Request("https://opencode.ai/inference/go/openai/v1/embeddings", body,
                                    {"Content-Type": "application/json", "User-Agent": "rag-client/1.0",
                                     "Authorization": f"Bearer {os.environ.get('OPENCODE_API_KEY', '')}"}), "OpenCode")
            yield from (d["embedding"] for d in sorted(r["data"], key=lambda d: d["index"]))


def load_model(name):
    if name in REMOTE:
        return RemoteModel(name)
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
    v = np.array(list(load_model(model).embed(texts, batch_size=16)), dtype=np.float32)[:, :KEEP.get(model)]
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def embed_question(text, model=EMBEDDER):
    if (model, text) not in _asked:
        prepare_questions([text], model)
    return _asked[model, text]


def prepare_questions(texts, model=EMBEDDER):
    """All the searches of one question in one call. One by one, a server needs about a second for each."""
    if len(_asked) > 1000:
        _asked.clear()
    new = [t for t in dict.fromkeys(texts) if (model, t) not in _asked]
    if new:
        _asked.update(zip([(model, t) for t in new], embed([PREFIX[model][1] + t for t in new], model)))


def embed_documents(texts, model=EMBEDDER, folder=None):
    """Every 100 vectors are saved in the folder (data/), so a stopped run continues where it was."""
    texts = [PREFIX[model][0] + t for t in texts]
    names = [hashlib.sha256(t.encode()).hexdigest() for t in texts]
    short, folder = model.split("/")[-1], folder or DATA
    file_names, file_vectors = folder / f"vectors_{short}.txt", folder / f"vectors_{short}.f32"
    folder.mkdir(parents=True, exist_ok=True)
    have = _vectors.setdefault((model, folder), {})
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
