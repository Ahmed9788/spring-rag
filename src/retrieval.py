"""The search methods and the six retrieval strategies. Every strategy returns chunk numbers, best first."""
import re

import numpy as np
from rank_bm25 import BM25Okapi

from config import EMBEDDER
from embedder import embed_documents, embed_question, prepare_questions

STOP = set("a an the of to in for on and or is are be by with as it this that from at if not no can will do does "
           "how what when which why i my me you your should".split())


def tokenize(text):
    """`spring.jpa.show-sql` -> the full name and also its parts; same for camelCase names."""
    words = []
    for w in re.findall(r"[\w.\-/@]+", text):
        w = w.strip(".-/@_")
        if not w:
            continue
        words.append(w.lower())
        parts = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", w)
        if len(parts) > 1:
            words += [p.lower() for p in parts]
    return [w for w in words if w not in STOP]


def fuse(lists, k):
    """Reciprocal Rank Fusion: a chunk that is high in several lists wins."""
    points = {}
    for result in lists:
        for place, i in enumerate(result):
            points[i] = points.get(i, 0) + 1 / (61 + place)
    return sorted(points, key=lambda i: -points[i])[:k]


class Search:
    def __init__(self, chunks, model=EMBEDDER, vectors=None):
        self.chunks, self.model = chunks, model
        self.bm25 = BM25Okapi([tokenize(c["text"]) for c in chunks])
        self.properties = {c["section_id"][len("property."):].lower(): i for i, c in enumerate(chunks)
                           if c["section_id"].startswith("property.")}
        self.page = [c["chunk_id"].split("#")[0] for c in chunks]
        # the text starts with the title
        self.vectors = embed_documents([c["text"] for c in chunks], model) if vectors is None else vectors

    # ---------- the search methods ----------
    def keyword(self, text, k=10):
        scores = self.bm25.get_scores(tokenize(text))
        return [int(i) for i in np.argsort(-scores, kind="stable")[:k] if scores[i] > 0]

    def semantic(self, text, k=10):
        scores = self.vectors @ embed_question(text, self.model)
        return [int(i) for i in np.argsort(-scores, kind="stable")[:k]]

    def hybrid(self, text, k=10):
        return fuse([self.keyword(text, 50), self.semantic(text, 50)], k)

    # ---------- the strategies ----------
    def run(self, strategy, question, searches):
        prepare_questions([question] + searches, self.model)
        return getattr(self, "run_" + strategy)(question, searches or [question])

    def run_lookup(self, question, searches):
        """Exact property first, then the best keyword and hybrid results."""
        exact = [self.properties[s.lower()] for s in searches if s.lower() in self.properties]
        rest = fuse([self.keyword(searches[0], 20), self.hybrid(question, 20)], 8)
        return exact + [i for i in rest if i not in exact]

    def run_semantic(self, question, searches):
        return self.semantic(question, 6)

    def run_hybrid(self, question, searches):
        return self.hybrid(question, 15)

    def run_multi(self, question, searches):
        """One search for each part; the parts take turns, so no part is lost."""
        lists, out = [self.hybrid(s, 6) for s in searches] + [self.hybrid(question, 6)], []
        for place in range(6):
            out += [r[place] for r in lists if place < len(r) and r[place] not in out]
        return list(dict.fromkeys(out))[:18]

    def run_overview(self, question, searches):
        """Find the page that has the most good results and read its best sections in their order."""
        best = fuse([self.hybrid(question, 25)] + [self.hybrid(s, 25) for s in searches], 25)
        points = {}
        for place, i in enumerate(best):
            if not self.chunks[i]["section_id"].startswith("property."):
                points[self.page[i]] = points.get(self.page[i], 0) + 1 / (3 + place)
        if not points:
            return best[:10]
        page = max(points, key=points.get)
        whole = [i for i, p in enumerate(self.page) if p == page]
        scores = self.vectors[whole] @ self.vectors[[i for i in best if self.page[i] == page]].mean(0)
        inside = sorted(whole[n] for n in np.argsort(-scores)[:9])
        return inside + [i for i in best if i not in inside][:5]

    def run_expand(self, question, searches):
        """The question itself and the technical texts from the LLM, together."""
        return fuse([self.hybrid(question, 20)] + [self.hybrid(s, 20) for s in searches], 18)
