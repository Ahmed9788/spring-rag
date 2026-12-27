"""Which way of cutting the documentation finds the answers best?     python evaluation/eval_chunking.py
Does not use an LLM. With the name of a model it uses that one:     python evaluation/eval_chunking.py qwen3-embedding-8b
The method is chosen on the dev questions; the other questions only confirm it.

section  our method: whole paragraphs and code examples, never two sections in one chunk, title on top
fixed    a cut after every N tokens of the page, wherever that is
overlap  the same, but every chunk repeats the last 50 tokens of the one before

The properties stay one record each in all the methods, so only the cutting of the text is different.

A chunk is correct if at least half of it comes from a correct section, or if it has at least half of that section.
coverage = how much of the correct section is in the best results, when every method may give the LLM the
same amount of text (2100 tokens). This is fair between small and big chunks.
Out: results/chunking_summary.csv, chunking_questions.csv, chunking_differences.csv, chunking_report.txt"""
import re
import sys
import time
from collections import Counter

from common import ROOT, difference, np, read_csv, run, save_csv, say

from chunking import chunk_section, count_tokens, read_jsonl
from config import LOCAL_EMBEDDER, PROPERTIES_FILE, SECTIONS_FILE
from embedder import embed_documents, embed_question
from retrieval import Search, fuse

MODEL = sys.argv[1] if len(sys.argv) > 1 else LOCAL_EMBEDDER
NAME = "chunking" if MODEL == LOCAL_EMBEDDER else f"chunking_{MODEL}"     # start of the names of the results
BUDGET = 2100           # tokens, = 6 chunks of 350
OVERLAP = 50
CURRENT = "section 350"
METHODS = {CURRENT: ("section", 350, 0), "section 200": ("section", 200, 0), "section 500": ("section", 500, 0),
           "fixed 350": ("fixed", 350, 0), "overlap 350": ("fixed", 350, OVERLAP)}
CACHE = ROOT / "data/eval_cache"        # not in git: the vectors of all the methods


def words(text):
    return re.findall(r"\w+", text)


def section_chunks(sections, size):
    """Our chunks, and for each one which words of its section it has: {section: set of word numbers}"""
    out = []
    for s in sections:
        whole, place = words(s["text"]), 0
        for c in chunk_section(s, size):
            has = set()
            for w in words(c["text"][len(s["title"]):]):
                if place < len(whole) and whole[place] == w:        # a cut code example repeats its first line
                    has.add(place)
                    place += 1
            out.append({**c, "has": {s["id"]: has}})
        assert place == len(whole), s["id"]
    return out


def fixed_chunks(sections, size, overlap):
    pages = {}
    for s in sections:
        pages.setdefault(s["page"], []).append(s)
    out = []
    for page, parts in pages.items():
        text, tokens = "", []           # token = (start, end, section, word number or None)
        for s in parts:
            text += s["title"] + "\n\n"
            begin = len(text) - len(s["title"]) - 2
            tokens += [(begin + m.start(), begin + m.end(), s["id"], None) for m in re.finditer(r"\w+|[^\w\s]", s["title"])]
            number, begin = 0, len(text)
            for m in re.finditer(r"\w+|[^\w\s]", s["text"]):
                is_word = m[0][0].isalnum() or m[0][0] == "_"
                tokens.append((begin + m.start(), begin + m.end(), s["id"], number if is_word else None))
                number += is_word
            text += s["text"] + "\n\n"
        for n, i in enumerate(range(0, max(len(tokens) - overlap, 1), size - overlap)):
            part, has = tokens[i:i + size], {}
            for _, _, section, number in part:
                if number is not None:
                    has.setdefault(section, set()).add(number)
            out.append({"chunk_id": f"{page}#fixed/{n}", "section_id": part[0][2], "url": "", "title": "",
                        "text": text[part[0][0]:part[-1][1]], "has": has})
    return out


def build(name, sections, properties):
    kind, size, overlap = METHODS[name]
    chunks = section_chunks(sections, size) if kind == "section" else fixed_chunks(sections, size, overlap)
    return chunks + section_chunks(properties, size)


def vectors(chunks, saved):
    """All of them are made again here. The small model gives slightly different numbers for the same text when it is computed
    together with other texts (similarity about 0.98), so the saved ones in data/ would not be a fair comparison."""
    new = [c["text"] for c in chunks if c["text"] not in saved]
    if new:
        saved.update(zip(new, embed_documents(new, MODEL, CACHE)))
    return np.array([saved[c["text"]] for c in chunks])


def correct(chunk, gold, length):
    if chunk["chunk_id"].split("#")[0] in gold:             # some answers are a whole page
        return True
    size = sum(len(x) for x in chunk["has"].values())
    return any(g in chunk["has"] and len(chunk["has"][g]) >= 0.5 * min(size, length[g]) for g in gold)


def coverage(chunks, found, gold, length):
    """Part of the best covered correct section, in the first BUDGET tokens. None if the answer is a whole page."""
    seen, left = {g: set() for g in gold if g in length}, BUDGET
    if not seen:
        return None
    for i in found:
        left -= chunks[i]["size"]
        if left < 0:
            break
        for g in seen:
            seen[g] |= chunks[i]["has"].get(g, set())
    return max(len(x) / max(length[g], 1) for g, x in seen.items())


def main():
    questions = [{"id": q["id"], "set": q["split"], "question": q["question"], "gold": q["gold"]}
                 for q in read_jsonl(ROOT / "questions/questions.jsonl") if q["gold"]]
    for name in ("framework", "new"):
        questions += [{"id": q["id"], "set": name, "question": q["question"], "gold": [q["section id"]]}
                      for q in read_csv(f"{name}_questions.csv") if q["section id"]]
    say(f"Embedding model: {MODEL}")
    say("Questions: " + str(dict(Counter(q["set"] for q in questions))))
    sections, properties = read_jsonl(SECTIONS_FILE), read_jsonl(PROPERTIES_FILE)
    length = {s["id"]: len(words(s["text"])) for s in sections + properties}
    assert len(length) == len(sections) + len(properties)
    asked = [embed_question(q["question"], MODEL) for q in questions]

    saved, rows, summary, chunks_of = {}, [], [], {name: build(name, sections, properties) for name in METHODS}
    for name, chunks in chunks_of.items():
        t = time.perf_counter()
        for c in chunks:
            c["size"] = count_tokens(c["text"])
        search = Search(chunks, vectors=vectors(chunks, saved))
        sizes = sorted(c["size"] for c in chunks if not c["section_id"].startswith("property."))
        say(f"\n=== {name}: {len(sizes)} chunks of text, median {sizes[len(sizes) // 2]} tokens "
            f"({(time.perf_counter() - t) / 60:.1f} minutes)")
        for q, v in zip(questions, asked):
            semantic = [int(i) for i in np.argsort(-(search.vectors @ v), kind="stable")[:50]]
            keyword = search.keyword(q["question"], 50)
            for how, found in (("keyword", keyword), ("semantic", semantic), ("hybrid", fuse([keyword, semantic], 50))):
                place = next((n for n, i in enumerate(found[:10], 1) if correct(chunks[i], q["gold"], length)), 0)
                rows.append({"method": name, "search": how, "set": q["set"], "id": q["id"], "question": q["question"],
                             "gold": q["gold"], "first correct place": place, "MRR": round(1 / place, 4) if place else 0,
                             "coverage": coverage(chunks, found, q["gold"], length)})
        for how in ("keyword", "semantic", "hybrid"):
            for part in ("dev", "test", "framework", "new", "all except dev"):
                p = [r for r in rows if r["method"] == name and r["search"] == how
                     and (r["set"] == part or part == "all except dev" and r["set"] != "dev")]
                covered = [r["coverage"] for r in p if r["coverage"] is not None]
                summary.append({"method": name, "search": how, "set": part, "questions": len(p), "text chunks": len(sizes),
                                "median tokens": sizes[len(sizes) // 2], "MRR": round(np.mean([r["MRR"] for r in p]), 3),
                                "in the first 5": round(np.mean([0 < r["first correct place"] <= 5 for r in p]), 3),
                                "coverage": round(np.mean(covered), 3)})
                s = summary[-1]
                say(f"{how:9s} {part:15s} MRR {s['MRR']:.3f}   in the first 5 {s['in the first 5']:.3f}   coverage {s['coverage']:.3f}   ({len(p)} questions)")
        save_csv(f"{NAME}_summary.csv", summary)           # after every method, so a stopped run keeps its results
        save_csv(f"{NAME}_questions.csv", rows)

    def values(name, key, dev, how=("semantic", "hybrid")):
        return [r[key] for r in rows if r["method"] == name and r["search"] in how and (r["set"] == "dev") == dev and r[key] is not None]

    say("\n=== Choice on the dev questions (semantic and hybrid together)")
    for name in METHODS:
        say(f"{name:12s} MRR {np.mean(values(name, 'MRR', True)):.3f}   coverage {np.mean(values(name, 'coverage', True)):.3f}")
    say(f"\n=== The other questions: {CURRENT} minus each method (above 0: ours is better)")
    changes = []
    for name in METHODS:
        for how in ("semantic", "hybrid"):
            for key in ("MRR", "coverage"):
                if name != CURRENT:
                    d, low, high = difference(values(CURRENT, key, False, [how]), values(name, key, False, [how]),
                                              f"{how:8s} {key:8s} {CURRENT} - {name}")
                    changes.append({"compared with": name, "search": how, "measure": key, "difference": round(d, 3),
                                    "95% low": round(low, 3), "95% high": round(high, 3), "clear": low > 0 or high < 0})
    save_csv(f"{NAME}_differences.csv", changes)


if __name__ == "__main__":
    run(main, f"{NAME}_report.txt")
