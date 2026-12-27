"""Which router is best, and do we need one?       python evaluation/eval_router.py

0. Setup of Jev: chosen on the dev questions only (41 real and 10 off topic).
1. Choice: how often each router chooses the strategy that we expect (routing_questions.csv).
2. Search: does the right section reach the answer step? Each router runs with the search and the selection of the app.
   "simple": 142 questions about one fact (the dev questions are left out).
   "complex": the questions of routing_questions.csv that have sections: comparisons, broad subjects and problems.
Not measured: the text of the answers, the second search (correct), and questions that need the conversation.
Out: results/router_*.csv and router_report.txt"""
from concurrent.futures import ThreadPoolExecutor

from common import ROOT, difference, np, read_csv, run, save_csv, say

import gemini
import router
from chunking import count_tokens, read_jsonl
from embedder import prepare_questions
from pipeline import PASSAGES, SELECT, Pipeline

THREADS = 6
SITE, FIRST, LLM = "Jev (the site)", "Jev, first setup", "LLM router"


def by_rules(q, properties):
    name = router.rule(q, properties)
    s = "lookup" if name else router.simple_rules(q)
    return s, [name] if name else router.exact_name(q) if s == "lookup" else []


def by_jev(q, properties):
    r = router.rule(q, properties)
    if r:
        return "lookup", [r]
    r = router.route_jev(q, [], properties)
    return r["strategy"], r["searches"]


def by_first_jev(q, properties):
    """Without the context and without the limit for off_topic"""
    name = router.rule(q, properties)
    if name:
        return "lookup", [name]
    s = gemini.choose(q, router.JEV_TASK + router.JEV_EXAMPLES, router.STRATEGIES)["choice"]
    return s, router.exact_name(q) if s == "lookup" else router.write_searches(s, q) if s in ("multi", "overview", "expand") else []


def by_llm(q, properties):
    name = router.rule(q, properties)
    if name:
        return "lookup", [name]
    r = router.route_llm(q, [])
    return r["strategy"], r["searches"]


ROUTERS = {"no router: hybrid": lambda q, p: ("hybrid", []), "no router: semantic": lambda q, p: ("semantic", []),
           "no router: semantic + select": lambda q, p: ("semantic + select", []),
           "simple rules": by_rules, FIRST: by_first_jev, LLM: by_llm, SITE: by_jev}


def setup():
    say("=== 0. Setup of Jev, on the dev questions")
    real = [q["question"] for q in read_jsonl(ROOT / "questions/questions.jsonl") if q["gold"] and q["split"] == "dev"]
    other = [q["question"] for q in read_csv("off_topic_questions.csv") if q["set"] == "dev"]
    for name, text in (("without context", ""), ("with context", router.CONTEXT)):
        with ThreadPoolExecutor(THREADS) as pool:
            a = list(pool.map(lambda q: gemini.choose(q, router.JEV_TASK + text + router.JEV_EXAMPLES, router.STRATEGIES), real + other))
        for limit in (0, 0.6, 0.8, 0.9, 0.95):
            no = [r["choice"] == "off_topic" and r["probabilities"]["off_topic"] >= limit for r in a]
            say(f"{name}, refuse from {limit:.2f}: refuses {sum(no[:len(real)])} of {len(real)} real and {sum(no[len(real):])} of {len(other)} off topic")


def search(bot, strategy, question, searches):
    """The passages that the answer step would get."""
    engine = bot.search_engine
    if strategy in ("chat", "off_topic"):
        return []
    if strategy == "semantic + select":
        found, strategy = engine.semantic(question, 15), "hybrid"
    else:
        found = engine.run(strategy, question, searches)
    if strategy not in SELECT:
        return found[:PASSAGES[strategy]]
    return bot.select({"found": found, "query": question, "strategy": strategy, "corrected": True})["found"]


def score(bot, found, parts):
    """parts: every part of the question needs one of its sections. Returns the share of parts found and 1 / first correct place."""
    def right(i, part):
        c = bot.chunks[i]
        return c["section_id"] in part or c["chunk_id"].split("#")[0] in part
    places = [n for n, i in enumerate(found, 1) if any(right(i, p) for p in parts)]
    return np.mean([any(right(i, p) for i in found) for p in parts]), 1 / places[0] if places else 0


def main():
    bot = Pipeline()
    properties = bot.search_engine.properties
    labelled = read_csv("routing_questions.csv")
    questions = [{"id": q["id"], "set": "simple", "kind": q["type"], "question": q["question"], "parts": [q["gold"]]}
                 for q in read_jsonl(ROOT / "questions/questions.jsonl") if q["gold"] and q["split"] != "dev"]
    for name in ("framework", "new"):
        questions += [{"id": q["id"], "set": "simple", "kind": q["kind"], "question": q["question"], "parts": [[q["section id"]]]}
                      for q in read_csv(f"{name}_questions.csv") if q["section id"]]
    questions += [{"id": q["id"], "set": "complex", "kind": q["kind"], "question": q["question"],
                   "parts": [p.split("|") for p in q["section ids"].split(";")]} for q in labelled if q["section ids"]]
    gemini.load_cache()                 # before the threads start
    setup()
    prepare_questions([q["question"] for q in questions])

    # ---------- 1. the choice ----------
    def choose(job):
        name, q = job
        strategy, _ = ROUTERS[name](q["question"], properties)
        return strategy
    names = ["simple rules", FIRST, LLM, SITE]
    jobs = [(n, q) for n in names for q in labelled]
    with ThreadPoolExecutor(THREADS) as pool:
        chosen = list(pool.map(choose, jobs))
    for (n, q), s in zip(jobs, chosen):
        q[n] = s
    say(f"\n=== 1. Choice, {len(labelled)} questions")
    right = {n: [q[n] == q["kind"] for q in labelled] for n in names}
    for n in names:
        say(f"{n:20s} correct {sum(right[n])} of {len(labelled)}")
        for q in labelled:
            if q[n] != q["kind"] and n != "simple rules":
                say(f"      {q['id']} {q['question']}: expected {q['kind']}, chose {q[n]}")
    changes = []

    def compare(a, b, values, group, measure):
        d, low, high = difference(values[a], values[b], f"{group:8s} {measure}: {a} - {b}")
        changes.append({"questions": group, "measure": measure, "first": a, "second": b, "difference": round(d, 3),
                        "95% low": round(low, 3), "95% high": round(high, 3), "clear": bool(low > 0 or high < 0)})
    for n in names[:3]:
        compare(SITE, n, right, "labelled", "right choice")
    refuse = [q["question"] for q in read_csv("off_topic_questions.csv") if q["set"] == "test"]
    for n in names[1:]:
        with ThreadPoolExecutor(THREADS) as pool:
            no = list(pool.map(lambda q: ROUTERS[n](q, properties)[0] == "off_topic", refuse))
        say(f"{n}: refuses {sum(no)} of {len(refuse)} off-topic questions")
    save_csv("router_choices.csv", [{k: q[k] for k in ("id", "kind", "question", *names)} for q in labelled])

    # ---------- 2. the search ----------
    def work(job):
        name, q = job
        calls = []
        gemini.log.set(calls)
        strategy, searches = ROUTERS[name](q["question"], properties)
        routing = sum(c[0] for c in calls)
        found = search(bot, strategy, q["question"], searches)
        share, mrr = score(bot, found, q["parts"])
        return {"id": q["id"], "set": q["set"], "kind": q["kind"], "question": q["question"], "router": name, "strategy": strategy,
                "right sections found": round(float(share), 3), "MRR": round(mrr, 3), "passages": len(found),
                "tokens": sum(count_tokens(t) for t in bot.texts(found)), "model calls": len(calls),
                "seconds routing": round(routing, 2), "seconds with selection": round(sum(c[0] for c in calls), 2),
                "dollars": round(sum(c[1] for c in calls), 7)}
    jobs = [(n, q) for q in questions for n in ROUTERS]
    rows = []
    with ThreadPoolExecutor(THREADS) as pool:
        for r in pool.map(work, jobs):
            rows.append(r)
            if len(rows) % 150 == 0:
                print(f"  {len(rows)}/{len(jobs)}", flush=True)
    save_csv("router_questions.csv", rows)
    summary = []
    groups = {"simple": lambda r: r["set"] == "simple", "complex": lambda r: r["set"] == "complex"}
    groups |= {k: (lambda r, k=k: r["set"] == "complex" and r["kind"] == k) for k in ("multi", "overview", "expand")}
    keys = ["right sections found", "MRR", "passages", "tokens", "model calls", "seconds routing", "seconds with selection", "dollars"]
    for g, inside in groups.items():
        part = [r for r in rows if inside(r)]
        say(f"\n=== 2. Search, {g} ({len(part) // len(ROUTERS)} questions)")
        refused = {n: sum(r["strategy"] == "off_topic" for r in part if r["router"] == n) for n in ROUTERS}
        for n in ROUTERS:
            mine = [r for r in part if r["router"] == n]
            m = {k: float(np.mean([r[k] for r in mine])) for k in keys}
            say(f"{n:29s} right sections {m[keys[0]]:.3f}   MRR {m['MRR']:.3f}   tokens {m['tokens']:5.0f}   calls {m['model calls']:.1f}   "
                f"routing {m['seconds routing']:.2f} s, with selection {m['seconds with selection']:.2f} s   ${1000 * m['dollars']:.2f} for 1000   refused {refused[n]}")
            summary.append({"questions": g, "router": n, "count": len(mine), "refused": refused[n], **{k: round(v, 3) for k, v in m.items() if k != "dollars"},
                            "dollars for 1000": round(1000 * m["dollars"], 3)})
        if g in ("simple", "complex"):
            for k in keys[:2]:
                values = {n: [r[k] for r in part if r["router"] == n] for n in ROUTERS}
                for n in ROUTERS:
                    if n != SITE:
                        compare(SITE, n, values, g, k)
                compare("no router: semantic + select", "no router: hybrid", values, g, k)
    save_csv("router_summary.csv", summary)
    save_csv("router_differences.csv", changes)


if __name__ == "__main__":
    run(main, "router_report.txt")
