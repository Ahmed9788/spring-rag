"""Is our router good, and is it worth choosing?       python evaluation/eval_router.py

1. Router: how often it chooses the strategy that we wrote for 49 questions, against simple rules.
2. Search: every strategy on every question with a known section (120 Spring Boot, 33 Spring Framework),
   against the strategy that the router chooses."""
from collections import Counter

from common import ROOT, difference, np, read_csv, run, save, say

import router
from chunking import read_jsonl
from pipeline import Pipeline

STRATEGIES = ["lookup", "semantic", "hybrid", "multi", "overview", "expand"]


def place(bot, found, gold):
    """1 = the first passage is from a correct section, 0 = no correct one"""
    for n, i in enumerate(found, 1):
        c = bot.chunks[i]
        if c["section_id"] in gold or c["chunk_id"].split("#")[0] in gold:
            return n
    return 0


def main():
    bot = Pipeline()
    engine = bot.search_engine
    rows = read_csv("routing_questions.csv")
    right = {"rules": [], "router": []}
    say(f"=== Router, {len(rows)} questions")
    mistakes = []
    for r in rows:
        r["router"] = router.route(r["question"], [], engine.properties)["strategy"]
        r["rules"] = router.simple_rules(r["question"])
        for k in right:
            right[k].append(r[k] == r["kind"])
        if r["router"] != r["kind"]:
            mistakes.append(f"  {r['question']}: expected {r['kind']}, chose {r['router']}")
    for k in right:
        say(f"{k:8s} correct {sum(right[k])} of {len(rows)}")
    difference(right["router"], right["rules"], "router - rules")
    say("Mistakes of the router:\n" + "\n".join(mistakes))
    save("results_router.jsonl", rows)

    questions = [{"id": q["id"], "set": "boot", "type": q["type"], "question": q["question"], "gold": q["gold"]}
                 for q in read_jsonl(ROOT / "questions/questions.jsonl") if q["gold"]]
    questions += [{"id": q["id"], "set": "framework", "type": q["kind"], "question": q["question"], "gold": [q["section id"]]}
                  for q in read_csv("framework_questions.csv")]
    for n, q in enumerate(questions):
        r = router.route(q["question"], [], engine.properties)
        q["chosen"] = r["strategy"]
        q["place"] = {}
        for s in STRATEGIES:
            # only the router can write searches, so the other strategies get the question itself
            found = engine.run(s, r["question"], r["searches"] if s == r["strategy"] else [])
            q["place"][s] = place(bot, found, q["gold"])
            if s == r["strategy"]:
                chosen = found
        q["place"]["router"] = q["place"].get(r["strategy"], 0)
        q["place"]["router + select"] = q["place"]["router"]
        if r["strategy"] in ("hybrid", "multi", "overview", "expand"):
            kept = bot.select({"found": chosen, "query": r["question"], "strategy": r["strategy"], "corrected": True})["found"]
            q["place"]["router + select"] = place(bot, kept, q["gold"])
        if n % 20 == 0:
            print(f"  search {n + 1}/{len(questions)}", flush=True)
    for name in ("boot", "framework"):
        part = [q for q in questions if q["set"] == name]
        say(f"\n=== Search, {name} ({len(part)} questions)")
        for s in STRATEGIES + ["router", "router + select"]:
            p = np.array([q["place"][s] for q in part])
            say(f"{s:16s} first {np.mean(p == 1):.3f}   in the first 5 {np.mean((p > 0) & (p <= 5)):.3f}   "
                f"found {np.mean(p > 0):.3f}   MRR {np.mean([1 / x if x else 0 for x in p]):.3f}")
        mrr = {s: [1 / q["place"][s] if q["place"][s] else 0 for q in part] for s in ("semantic", "router + select")}
        difference(mrr["router + select"], mrr["semantic"], "MRR, router + select - semantic")
        say(f"The router chose: {dict(Counter(q['chosen'] for q in part))}")
    save("results_search.jsonl", questions)


if __name__ == "__main__":
    run(main, "router_report.txt")
