"""Compares the complete system with a standard RAG.     python evaluation/eval_final.py

Standard RAG = the 6 most similar chunks and the same LLM with the same instructions: no router,
no selection, no check, no second search.

Default: 49 routing questions (all strategies), 33 Spring Framework and 40 Spring Boot questions.
With --all also the 150 development questions."""
import sys
import time

from common import ROOT, np, read_csv, run, save, say

import gemini
from chunking import read_jsonl
from pipeline import Pipeline


def measure(function):
    before, t = dict(gemini.usage), time.perf_counter()
    r = function()
    return {**r, "seconds": round(time.perf_counter() - t, 2), "calls": gemini.usage["calls"] - before["calls"],
            "dollars": round(gemini.usage["dollars"] - before["dollars"], 6)}


def standard_rag(bot, question):
    found = bot.search_engine.semantic(question, 6)
    r = bot.generate({"found": found, "query": question, "strategy": "semantic"})
    return {"status": r.get("status", "answered"), "answer": r["answer"], "found": found}


def show(name, rows, key):
    good = [r for r in rows if r["has_answer"]]
    bad = [r for r in rows if not r["has_answer"]]
    say(f"{name}: tried to answer {sum(r[key]['status'] == 'answered' for r in good)} of {len(good)}, "
        + (f"did not answer {sum(r[key]['status'] != 'answered' for r in bad)} of {len(bad)} without an answer, " if bad else "")
        + f"{np.mean([r[key]['calls'] for r in rows]):.1f} calls and ${np.mean([r[key]['dollars'] for r in rows]):.5f} per question")


def main():
    sets = [("routing", [{**r, "has_answer": r["kind"] not in ("chat", "off_topic")} for r in read_csv("routing_questions.csv")])]
    for name, file in (("framework", "framework_questions.csv"), ("new", "new_questions.csv")):
        sets.append((name, [{**r, "has_answer": "not in the docs" not in r["kind"]} for r in read_csv(file)]))
    if "--all" in sys.argv:
        sets.append(("old", [{**q, "has_answer": bool(q["gold"])} for q in read_jsonl(ROOT / "questions/questions.jsonl")]))
    bot = Pipeline()
    say(f"{gemini.LLM}, {len(bot.chunks)} chunks")
    for name, questions in sets:
        rows = []
        for n, q in enumerate(questions):
            text = q["question"].strip()
            row = {**q, "standard": measure(lambda: standard_rag(bot, text)), "adaptive": measure(lambda: bot.ask(text, f"{name} {q['id']}"))}
            for k in ("standard", "adaptive"):
                row[k]["found_ids"] = [bot.chunks[i]["section_id"] for i in row[k]["found"]]
            rows.append(row)
            if n % 10 == 0:
                print(f"  {name} {n + 1}/{len(questions)}", flush=True)
        save(f"results_{name}.jsonl", rows)
        say(f"\n=== {name} ({len(rows)})")
        show("Standard RAG", rows, "standard")
        show("Adaptive", rows, "adaptive")
        say(f"A second search was needed for {sum(r['adaptive']['corrected'] for r in rows)}")

    # Time: only questions with real calls, because saved answers return at once
    say("\n=== Time, 12 questions without saved answers")
    gemini.CACHE = None
    questions = [q["question"] for q in sets[0][1] if q["has_answer"]][::4][:12]
    for name, f in (("Standard RAG", lambda q: standard_rag(bot, q)), ("Adaptive", lambda q: bot.ask(q, "time " + q))):
        times = [measure(lambda: f(q))["seconds"] for q in questions]
        say(f"{name}: median {np.median(times):.1f} s, slowest {max(times):.1f} s")


if __name__ == "__main__":
    run(main, "final_report.txt")
