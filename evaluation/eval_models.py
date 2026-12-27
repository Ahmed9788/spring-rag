"""Which embedding model finds the right chunk best?     python evaluation/eval_models.py
Reads the results of eval_chunking.py for each model, so it calls no model itself.
Our chunking (section 350), 142 questions that were not used to choose anything.
Out: results/embedding_models.csv, embedding_models_differences.csv, embedding_models_report.txt"""
import csv

from common import ROOT, difference, run, save_csv, say

FILES = {"nomic (local)": "chunking", "text-embedding-3-small": "chunking_text-embedding-3-small",
         "qwen3-embedding-8b": "chunking_qwen3-embedding-8b"}


def main():
    rows = {m: list(csv.DictReader(open(ROOT / f"results/{f}_questions.csv", encoding="utf-8-sig"))) for m, f in FILES.items()}

    def values(model, how, key, dev=False):
        return [float(r[key]) for r in rows[model] if r["method"] == "section 350" and r["search"] == how
                and (r["set"] == "dev") == dev and r[key] != ""]

    summary, changes = [], []
    for how in ("semantic", "hybrid"):
        for m in FILES:
            for dev in (True, False):
                mrr, cov = values(m, how, "MRR", dev), values(m, how, "coverage", dev)
                summary.append({"model": m, "search": how, "set": "dev" if dev else "all except dev", "questions": len(mrr),
                                "MRR": round(sum(mrr) / len(mrr), 3), "coverage": round(sum(cov) / len(cov), 3)})
                say(str(summary[-1]))
    pairs = [((a, how), (b, how)) for how in ("semantic", "hybrid") for a, b in
             (("text-embedding-3-small", "nomic (local)"), ("qwen3-embedding-8b", "nomic (local)"), ("qwen3-embedding-8b", "text-embedding-3-small"))]
    pairs += [((m, "semantic"), (m, "hybrid")) for m in FILES]
    for a, b in pairs:
        for key in ("MRR", "coverage"):
            d, low, high = difference(values(*a, key), values(*b, key), f"{key}: {' '.join(a)} - {' '.join(b)}")
            changes.append({"first": " ".join(a), "second": " ".join(b), "measure": key, "difference": round(d, 3),
                            "95% low": round(low, 3), "95% high": round(high, 3), "clear": low > 0 or high < 0})
    save_csv("embedding_models.csv", summary)
    save_csv("embedding_models_differences.csv", changes)


if __name__ == "__main__":
    run(main, "embedding_models_report.txt")
