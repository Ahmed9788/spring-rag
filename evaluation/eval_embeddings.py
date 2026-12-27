"""Which embedding model finds our sections best?     python evaluation/eval_embeddings.py
Does not use Gemini. The model is chosen on the dev questions; the other questions only confirm it."""
import time

from common import ROOT, difference, np, read_csv, run, save_csv, say

from chunking import MAX_TOKENS, chunk_section, read_jsonl
from config import EMBEDDER, PROPERTIES_FILE, SECTIONS_FILE
from embedder import PREFIX, embed_question
from retrieval import Search


def main():
    questions = [(q["split"], q["question"], q["gold"]) for q in read_jsonl(ROOT / "questions/questions.jsonl") if q["gold"]]
    questions += [("framework", q["question"], [q["section id"]]) for q in read_csv("framework_questions.csv")]
    chunks = [c for s in read_jsonl(SECTIONS_FILE) + read_jsonl(PROPERTIES_FILE) for c in chunk_section(s, MAX_TOKENS)]
    points, rows = {}, []
    for model in PREFIX:
        say(f"\n=== {model}")
        t = time.perf_counter()
        search = Search(chunks, model)
        say(f"documents: {(time.perf_counter() - t) / 60:.1f} minutes (0 if they were already saved)")
        t = time.perf_counter()
        for _, q, _ in questions[:20]:
            embed_question(q, model)
        say(f"one question: {(time.perf_counter() - t) * 50:.0f} ms")
        points[model] = {}
        for method in ("semantic", "hybrid"):
            for part in ("dev", "test", "framework"):
                p = []
                for _, q, gold in [x for x in questions if x[0] == part]:
                    ok = [chunks[i]["section_id"] in gold or chunks[i]["chunk_id"].split("#")[0] in gold for i in getattr(search, method)(q, 10)]
                    p.append(1 / (ok.index(True) + 1) if any(ok) else 0)
                points[model][method, part] = p
                say(f"{method:9s} {part:10s} MRR {np.mean(p):.3f}   in the first 5 {np.mean(np.array(p) >= 0.2):.3f}   ({len(p)} questions)")
                rows.append({"model": model, "search": method, "set": part, "questions": len(p), "MRR": round(np.mean(p), 3),
                             "in the first 5": round(np.mean(np.array(p) >= 0.2), 3)})
        save_csv("embeddings_summary.csv", rows)
    score = {m: np.mean(points[m]["semantic", "dev"] + points[m]["hybrid", "dev"]) for m in points}
    best = max(score, key=score.get)
    say(f"\nBest on the dev questions: {best}. Used now: {EMBEDDER}")
    for m in points:
        if m != EMBEDDER:
            difference(points[m]["semantic", "test"], points[EMBEDDER]["semantic", "test"], f"semantic, test, {m} - {EMBEDDER}")


if __name__ == "__main__":
    run(main, "embeddings_report.txt")
