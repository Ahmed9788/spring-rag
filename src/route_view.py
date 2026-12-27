"""The machine loop of the page: a diagram of the system, lit up along the way that a question took.

Every box can be clicked and shows what went in, what happened and what came out. It is only HTML and CSS: the boxes are
radio buttons, so a click opens a box at once, without a new run of the page. Makes everything from the trace (pipeline.py)."""
import re
from html import escape
from urllib.parse import quote

from config import EMBEDDER, LOCAL_EMBEDDER

# name: (colour of the line, what the path is for, how it searches)
PATHS = {
    "lookup": ("#0b63b5", "One exact name, such as a setting or an annotation", "Opens the passage of the exact name, then adds the best keyword matches."),
    "semantic": ("#1b7f46", "A simple question in everyday words", "Compares the meaning of the question with all the passages and takes the closest."),
    "hybrid": ("#b84a00", "An exact name plus a goal or a problem", "Runs a keyword search and a meaning search. A passage that is high in both lists goes to the top."),
    "multi": ("#7038a8", "A comparison, or several questions in one", "Runs one search for each part. The parts take turns in the list, so none is lost."),
    "overview": ("#00767d", "A broad subject that needs a full explanation", "Finds the page with the most good matches and reads its best sections in order."),
    "expand": ("#b5174f", "A problem, without knowing the Spring name for it", "Searches with the question and with the possible Spring names, and joins the results."),
    "chat": ("#4d5d73", "A greeting, or a question about this conversation", ""),
    "off_topic": ("#4d5d73", "Not about Spring or Java applications", ""),
}
NAMES = {"off_topic": "off topic"}
NO_SEARCH = ("chat", "off_topic")
SKIPS_SELECT = ("lookup", "semantic")
SEARCHER = "our code" if EMBEDDER == LOCAL_EMBEDDER else "Qwen embeddings and our code"
WORKERS = {"guard": "our code", "retrieve": SEARCHER, "select": "DeepSeek", "generate": "DeepSeek", "verify": "DeepSeek",
           "correct": "DeepSeek", "chat": "DeepSeek", "remember": "our code"}
# what the chat says while a step works
WORKING = {"guard": "Checking the question", "route": "Choosing how to search", "retrieve": "Searching the documentation",
           "select": "Picking the useful passages", "generate": "Writing the answer", "verify": "Checking every sentence",
           "correct": "Searching again with other words", "chat": "Writing a reply", "remember": "Finishing"}

# The boxes. name: (title, small text before a question, x, y, width, height, kind, what it does)
BOXES = {
    "question": ("Question", "from you", 4, 112, 92, 80, "start", "The text that you typed."),
    "guard": ("Guard", "stops prompt injection", 114, 112, 92, 80, "code", "Stops a question that is empty, too long, or tries to change the rules of the assistant."),
    "route": ("Route", "Jev picks the search type", 224, 112, 92, 80, "ai", "Decides which of the six search types fits the question, or that no search is needed."),
    "retrieve": ("Search", "keywords and meaning", 334, 112, 92, 80, "code", "Looks for passages in the documentation, in the way that Route chose."),
    "select": ("Select", "keeps the useful passages", 444, 112, 92, 80, "ai", "Reads all the passages found and keeps only the useful ones, the best first."),
    "generate": ("Write", "answer with [1] [2]", 554, 112, 92, 80, "ai", "Writes the answer from the passages only, with the number of the passage after every sentence."),
    "verify": ("Verify", "removes what is not supported", 664, 112, 92, 80, "ai", "Compares every sentence with the passages and removes what they do not support."),
    "answer": ("Answer", "with links", 774, 112, 92, 80, "good", "The checked answer, with links to the documentation."),
    "correct": ("Search again", "once, with new words", 496, 8, 140, 50, "ai", "If the first search was not enough: other search words and one more search."),
    "blocked": ("Blocked", "attack or too long", 114, 282, 92, 70, "bad", "The end for a question that Guard stops. No model reads it."),
    "nosearch": ("No search", "greeting or off topic", 224, 282, 92, 70, "bad", "The end for a greeting, a question about the conversation, or a question that is not about Spring."),
    "refuse": ("Refuse", "not in the docs", 664, 282, 92, 70, "bad", "If the second search also fails, the assistant says so and does not guess."),
    "remember": ("Remember", "for follow-ups", 774, 282, 92, 70, "memory", "Keeps the last 3 answers, so you can ask a follow-up question."),
}
WIDTH, HEIGHT = 870, 358
ARROWS = {
    ("question", "guard"): "M96 152H112", ("guard", "route"): "M206 152H222", ("route", "retrieve"): "M316 152H332",
    ("retrieve", "select"): "M426 152H442", ("select", "generate"): "M536 152H552", ("generate", "verify"): "M646 152H662",
    ("verify", "answer"): "M756 152H772", ("guard", "blocked"): "M160 192V280", ("route", "nosearch"): "M270 192V280",
    ("retrieve", "generate"): "M380 192V226H600V194", ("select", "correct"): "M516 112V60", ("correct", "select"): "M496 33H470V110",
    ("verify", "correct"): "M710 112V33H638", ("select", "refuse"): "M490 192V317H662", ("verify", "refuse"): "M710 192V280",
    ("answer", "remember"): "M820 192V280",
}
LABELS = [("easy: no Select", 385, 230, ("retrieve", "generate")), ("not enough", 522, 78, ("select", "correct")),
          ("nothing supported", 716, 66, ("verify", "correct")), ("2nd time", 496, 296, ("select", "refuse")), ("2nd time", 716, 226, ("verify", "refuse"))]

CSS = """<style>
.loop{--ink:#16243a;--soft:#4d5d73;--track:#c3cddb;--lit:#0b63b5;color:var(--ink);font-size:.94rem;line-height:1.5}
.loop *{box-sizing:border-box}
.loop p{margin:0 0 .45rem;max-width:72ch}
.loop a{color:#0b63b5}
.loop code{font-size:.86em;background:#e9eef5;color:var(--ink);padding:.08em .35em;border-radius:3px;overflow-wrap:anywhere}
.loop ul{margin:0 0 .45rem;padding-left:1.1rem}
.loop li{margin:.15rem 0}
.loop .scroll{overflow-x:auto;padding:4px;margin:-4px}
.loop .draw{position:relative;min-width:760px;aspect-ratio:870/358;background-size:100% 100%;container-type:inline-size}
.loop .box{position:absolute;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:.15em;padding:0 .3em;
 border:1.5px solid var(--b);background:var(--f);color:var(--t,var(--ink));border-radius:7px;cursor:pointer;font-size:max(11.5px,1.42cqw);line-height:1.2}
.loop .box b{font-size:1.14em;font-weight:700}
.loop .box small{font-size:1em;color:var(--t,var(--soft))}
.loop .box input{position:absolute;opacity:0;width:100%;height:100%;margin:0;cursor:pointer}
.loop .start{--b:#16243a;--f:#16243a;--t:#fff}
.loop .code{--b:#8a99ad;--f:#fff}
.loop .ai{--b:#b07510;--f:#f7e8c9}
.loop .good{--b:#1f7043;--f:#2a7d4f;--t:#fff}
.loop .memory{--b:#2a7d4f;--f:#d5eadd}
.loop .bad{--b:#b23a3a;--f:#f3d9d6}
.loop .off{--b:#c3cddb;--f:#fff;--t:#66758a;border-style:dashed}
.loop .box:hover{filter:brightness(.96)}
.loop .box:has(input:checked){box-shadow:0 0 0 2px #fff,0 0 0 5px var(--ink)}
.loop .box:has(input:focus-visible){outline:3px solid var(--lit);outline-offset:5px}
.loop .now{animation:loop-now 1.1s ease-in-out infinite}
@keyframes loop-now{50%{box-shadow:0 0 0 6px rgba(11,99,181,.4)}}
@media (prefers-reduced-motion:reduce){.loop .now{animation:none;box-shadow:0 0 0 5px rgba(11,99,181,.4)}}
.loop .times{position:absolute;top:-.7em;right:-.5em;background:var(--ink);color:#fff;border-radius:1em;padding:.12em .5em;font-weight:700}
.loop .label{position:absolute;font-size:max(10.5px,1.26cqw);line-height:1.15;color:#66758a;white-space:nowrap}
.loop .label.lit{color:var(--ink);font-weight:700}
.loop .key{display:flex;flex-wrap:wrap;gap:.2rem 1.2rem;color:var(--soft);font-size:.84rem;margin:.7rem 0 .9rem}
.loop .key i{display:inline-block;width:.85em;height:.85em;border:1.5px solid var(--b);background:var(--f);border-radius:3px;margin-right:.4em;vertical-align:-.08em}
.loop .pane{display:none;border-top:2px solid var(--ink);padding-top:.8rem}
.loop .title{display:flex;align-items:baseline;gap:.7rem;margin-bottom:.5rem}
.loop .title b{font-size:1.25rem;font-weight:800}
.loop .title span{color:var(--soft);font-size:.88rem}
.loop .part{display:grid;grid-template-columns:4.6rem minmax(0,1fr);column-gap:.9rem;padding:.35rem 0}
.loop .part>b{font-weight:700;color:var(--soft)}
.loop .visit{font-weight:700;margin:.9rem 0 .1rem;padding-top:.7rem;border-top:1px solid var(--track)}
.loop .title+.visit{margin-top:0;padding-top:0;border-top:0}
.loop .text{white-space:pre-wrap;background:#fff;border:1px solid #dfe5ed;border-radius:6px;padding:.6rem .8rem;margin-bottom:.45rem;overflow-wrap:anywhere;max-width:76ch}
.loop .row{display:grid;grid-template-columns:5.2rem 6rem minmax(0,1fr) 3.6rem;align-items:center;column-gap:.8rem;padding:.16rem 0;color:var(--soft)}
.loop .row b{font-weight:600}
.loop .row .bar{height:9px;background:#dfe5ed;border-radius:2px;overflow:hidden}
.loop .row .bar i{display:block;height:100%;background:var(--c)}
.loop .row .for{font-size:.86rem;line-height:1.3}
.loop .row .p{text-align:right;font-variant-numeric:tabular-nums;font-size:.9rem}
.loop .row.on{color:var(--ink)}
.loop .row.on b,.loop .row.on .p{color:var(--c);font-weight:800}
.loop .wide{overflow-x:auto}
.loop table{min-width:24rem;border-collapse:collapse;width:100%;margin:.2rem 0;font-size:.86rem}
.loop th{text-align:left;font-weight:600;color:var(--soft);padding:.2rem .5rem .2rem 0;border:0;border-bottom:2px solid var(--track)}
.loop td{padding:.32rem .5rem .32rem 0;border:0;border-bottom:1px solid #dfe5ed;vertical-align:top}
.loop td.n{white-space:nowrap;font-variant-numeric:tabular-nums}
.loop td small{display:block;color:var(--soft);font-size:.92em}
.loop tr.out td{color:var(--soft)}
.loop tr.out td.s{text-decoration:line-through}
@media (max-width:640px){.loop .part{grid-template-columns:1fr}.loop .row{grid-template-columns:2.2rem 4.8rem minmax(0,1fr) 3rem}}
""" + "".join(f".loop:has(.b-{b} input:checked) .p-{b}{{display:block}}\n" for b in BOXES) + "</style>"


def name_of(path):
    return NAMES.get(path, path)


def percent(p):
    return "under 1%" if 0 < p < 0.01 else f"{p:.0%}"


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def quoted(texts):
    return "<ul>" + "".join(f"<li>{escape(t)}</li>" for t in texts) + "</ul>"


def with_code(text):
    """`name` in a sentence, or a complete code example, is shown as code"""
    if text.startswith("```"):
        return f"<code>{escape(re.sub(r'^```[a-z]*|```$', '', text.strip()).strip())}</code>"
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", escape(text))


def title_parts(title):
    """"Page > Part > `@Bean`" -> ("Page › Part", "@Bean")"""
    *parents, last = title.replace("`", "").split(" > ")
    return " › ".join(parents), last


# ---------- the router ----------
def junction(t):
    """All the paths, with how well each one fits. The chosen one has its colour."""
    rows = ""
    for p, (color, use, _) in PATHS.items():
        on = p == t["strategy"]
        value = percent(t["sure"].get(p, 0)) if t["sure"] else ("chosen" if on else "")
        size = 100 * t["sure"].get(p, 0) if t["sure"] else 100 * on
        rows += (f'<div class="row{" on" if on else ""}" style="--c:{color}"><div class="bar"><i style="width:{size:.0f}%"></i></div><b>{name_of(p)}</b>'
                 f'<div class="for">{use}</div><div class="p">{value}</div></div>')
    return rows


def why(t):
    chosen, use = name_of(t["strategy"]), PATHS[t["strategy"]][1]
    use = use[0].lower() + use[1:]
    if t["by"] == "rule":
        return (f"<p>The question is only the name of a setting that exists: <code>{escape(t['searches'][0])}</code>. A simple rule sees this, "
                "so no model had to choose.</p><p>The other paths were not compared: they search for the right passage, and here its name is already known.</p>")
    if t["by"] == "llm":
        return f"<p>Jev was not used, so DeepSeek chose <b>{chosen}</b>. Its reason: {escape(t['reason'])}</p>"
    sure = t["sure"]
    others = sorted((p for p in sure if p != t["strategy"]), key=lambda p: -sure[p])
    best = others[0]
    if sure[best] > sure[t["strategy"]]:
        return (f"<p>Jev leaned to <b>{name_of(best)}</b> ({percent(sure[best])}), but it must be at least 90% sure to refuse a question. "
                f"So the question took the best search path, <b>{chosen}</b>.</p>")
    text = f"<p>Jev gives <b>{chosen}</b> {percent(sure[t['strategy']])}" + (
        ", so the documentation is not searched.</p>" if t["strategy"] in NO_SEARCH else f". That path is for: {use}.</p>")
    if sure[best] >= 0.01:
        other = PATHS[best][1]
        text += f"<p>The closest other path was <b>{name_of(best)}</b> with {percent(sure[best])}. It is for: {other[0].lower() + other[1:]}.</p>"
    else:
        text += "<p>No other path reached 1%.</p>"
    return text


# ---------- the passages ----------
def passages(ids, chunks, places, kept=None, limit=20):
    """places: {chunk number: (place in the keyword search, place in the meaning search)} for the question itself.
    Empty while the question is running"""
    rows = ""
    for n, i in enumerate(ids[:limit], 1):
        c = chunks[i]
        parents, last = title_parts(c["title"])
        words, meaning = places.get(i, (None, None))
        found = [f"keywords #{words}"] * bool(words) + [f"meaning #{meaning}"] * bool(meaning)
        rows += (f'<tr class="{"out" if kept is not None and i not in kept else ""}"><td class="n">{n}</td>'
                 f'<td><a href="{escape(c["url"], quote=True)}" target="_blank" rel="noopener">{escape(last)}</a><small>{escape(parents)}</small></td>'
                 + (f'<td class="n">{"<br>".join(found) or "extra search"}</td>' if places else "")
                 + (f'<td class="n">{"kept" if i in kept else "dropped"}</td>' if kept is not None else "") + "</tr>")
    head = "<th></th><th>Passage</th>" + ("<th>Found by</th>" if places else "") + ("<th>Result</th>" if kept is not None else "")
    return f'<div class="wide"><table><tr>{head}</tr>{rows}</table></div>'


# ---------- what a click on a box shows ----------
def as_text(text):
    return f'<div class="text">{escape(text)}</div>'


def parts(went_in, did, came_out):
    return "".join(f'<div class="part"><b>{name}</b><div>{html}</div></div>' for name, html in (("In", went_in), ("Did", did), ("Out", came_out)) if html)


def visit(t, r, chunks, places):
    """One step of the trace: in, did, out"""
    kind = t["name"]
    if kind == "guard":
        return parts(as_text(r["question"]), f"<p>Counted the letters ({t['length']} of 500 allowed) and looked for phrases that try to change the rules.</p>",
                     "<p>Stopped. No model reads this question.</p>" if t["blocked"] else "<p>Passed. The question goes to Route.</p>")
    if kind == "route":
        went_in = as_text(t["asked"])
        if t["query"] != t["asked"]:
            went_in += f"<p>This is a follow-up. With the conversation it means: <b>{escape(t['query'])}</b></p>"
        out = f"<p>Search type: <b>{name_of(t['strategy'])}</b>.</p>" if t["strategy"] not in NO_SEARCH else f"<p><b>{name_of(t['strategy'])}</b>: no search.</p>"
        if t["searches"] and t["strategy"] not in NO_SEARCH:
            title = "Name to look for" if t["strategy"] == "lookup" else "Search texts written by DeepSeek"
            out += f"<p>{title}:</p>" + quoted(t["searches"])
        return parts(went_in, why(t) + junction(t), out)
    if kind == "retrieve":
        route = next(x for x in r["trace"] if x["name"] == "route")
        both = sum(all(places.get(i, (None, None))) for i in t["found"])
        extra = sum(not any(places.get(i, (None, None))) for i in t["found"])
        out = f"<p>{plural(len(t['found']), 'passage')} of {len(chunks):,}."
        if places:
            out += f" {both or 'None'} of them {'is' if both < 2 else 'are'} in the top 50 for both keywords and meaning of the question itself."
            out += f" A search with only the question would miss {extra} of them." if extra else ""
        return parts(quoted(dict.fromkeys([route["query"]] + route["searches"])), f"<p><b>{name_of(r['strategy'])}</b>: {PATHS[r['strategy']][2]}</p>",
                     out + "</p>" + passages(t["found"], chunks, places))
    if kind == "select":
        out = f"<p>Kept {len(t['kept'])} of {len(t['before'])}.</p>" if t["kept"] else "<p>Kept none.</p>"
        if not t["enough"]:
            out += "<p>The passages do not contain the answer.</p>"
        return parts(f"<p>{plural(len(t['before']), 'passage')} from the search.</p>", "<p>Read all of them once and compared them with the question.</p>",
                     out + passages(t["before"], chunks, places, set(t["kept"])))
    if kind == "generate":
        return parts(passages(t["passages"], chunks, places), "<p>Wrote an answer from these passages only.</p>" if t["wrote"] else "<p>Looked for the answer in these passages.</p>",
                     "<p>The first version, before the check:</p>" + as_text(t["draft"]) if t["wrote"] else "<p>The answer is not in the passages.</p>")
    if kind == "verify":
        if t["skipped"]:
            return parts("", "<p>Write gave no answer, so there was nothing to check.</p>", "")
        gone = t["removed"]
        rows = "".join(f'<tr class="{"out" if s in gone else ""}"><td class="s">{with_code(s)}</td><td class="n">{"removed" if s in gone else "supported"}</td></tr>' for s in t["sentences"])
        end = "All of them are supported." if not gone else f"{len(gone)} removed, because the passages do not say this."
        return parts(f"<p>{plural(len(t['sentences']), 'sentence')} from Write.</p>", "<p>Compared every sentence with the passages.</p>",
                     f'<p>{end}{"" if t["supported"] else " Nothing useful was left."}</p><div class="wide"><table><tr><th>Sentence</th><th>Result</th></tr>{rows}</table></div>')
    # correct
    did = f"<p>DeepSeek wrote new search texts:</p>{quoted(t['searches'])}" if t["searches"] else "<p>Searched the question again with keywords and meaning.</p>"
    return parts(as_text(r["query"]), did, f"<p>{plural(len(t['found']), 'passage')}, which go back to Select. This happens only once.</p>")


def ending(box, r):
    """The boxes that are not steps of the pipeline"""
    if box == "question":
        return parts("", "", as_text(r["question"]))
    if box == "answer":
        links = "".join(f'<li>[{s["n"]}] <a href="{escape(s["url"], quote=True)}" target="_blank" rel="noopener">{escape(title_parts(s["title"])[1])}</a></li>' for s in r["sources"])
        return parts("", "", as_text(r["answer"]) + (f"<p>Links:</p><ul>{links}</ul>" if links else ""))
    if box == "remember":
        return parts("", "<p>Keeps the last 3 answers. Route reads them, to understand a follow-up question.</p>", "<p>In memory now:</p>" + quoted(q for q, _ in r.get("history", [])))
    return parts("", "", as_text(r["answer"]))


def reason_unused(box, r):
    """Why did this question not come here?"""
    if r["status"] == "blocked":
        return "Guard stopped the question."
    if box == "blocked":
        return "Guard found no problem in the question."
    if r["strategy"] in NO_SEARCH:
        return ("Route saw a greeting or a question about the conversation" if r["strategy"] == "chat" else "Route saw that the question is not about Spring") + ", so nothing is searched."
    if box == "nosearch":
        return "The question is about Spring, so the documentation was searched."
    if box == "select":
        return f"{r['strategy']} finds only a few passages, so all of them go directly to Write."
    if box == "correct":
        return "The first search gave a supported answer."
    if box == "refuse":
        return "The answer was found in the documentation."
    return "The documentation does not contain the answer, even after the second search."


def worker(t):
    if t["name"] != "route":
        return "our code" if t.get("skipped") else WORKERS[t["name"]]
    if t["by"] == "rule":
        return "our code" + (" and DeepSeek" if t["calls"] else "")
    return "DeepSeek" if t["by"] == "llm" else "Jev" + (" and DeepSeek" if t["calls"] > 1 else "")


# ---------- the way through the diagram ----------
def next_stop(state):
    """Which stop is working now? The same decisions as in the graph (pipeline.py)."""
    last = state["trace"][-1]["name"]
    if last == "guard":
        return "remember" if state["status"] else "route"
    if last == "route":
        return {"off_topic": "remember", "chat": "chat"}.get(state["strategy"], "retrieve")
    if last == "retrieve":
        return "generate" if state["strategy"] in SKIPS_SELECT else "select"
    if last == "select":
        return "generate" if not state["status"] else "remember" if state["corrected"] else "correct"
    if last == "verify":
        return "remember" if state["status"] == "answered" or state["corrected"] else "correct"
    return {"generate": "verify", "correct": "select", "chat": "remember"}.get(last)


def ends(r):
    """The boxes after the last step"""
    return {"answered": ["answer", "remember"], "blocked": ["blocked"], "no_evidence": ["refuse"]}.get(r["status"], ["nosearch"])


def way(r, running=False):
    """All the boxes in the order of the question; the last one is working if running"""
    boxes = ["question"] + ["nosearch" if t["name"] == "chat" else t["name"] for t in r["trace"] if t["name"] != "remember"]
    if running:
        now = next_stop(r)
        boxes += ends(r)[:1] if now == "remember" else ["nosearch" if now == "chat" else now] if now else []
    else:
        boxes += ends(r)
    return [b for n, b in enumerate(boxes) if n == 0 or b != boxes[n - 1]]


def small_text(box, t, r):
    """The result of a step in two or three words"""
    if box == "question":
        return plural(len(r["question"].split()), "word")
    if box == "nosearch":
        return name_of(r["strategy"])
    if box == "answer":
        return plural(len(r["sources"]), "link")
    if box == "remember":
        return f"{len(r.get('history', []))} of 3"
    if not t:
        return BOXES[box][1]
    return {"guard": lambda: "stopped" if t["blocked"] else "passed", "route": lambda: name_of(t["strategy"]) + (f" {percent(t['sure'][t['strategy']])}" if t["sure"] else ""),
            "retrieve": lambda: f"{len(t['found'])} found", "select": lambda: f"kept {len(t['kept'])} of {len(t['before'])}",
            "generate": lambda: "draft ready" if t["wrote"] else "no answer",
            "verify": lambda: "nothing to check" if t["skipped"] else f"{len(t['removed'])} removed" if t["removed"] else "all supported",
            "correct": lambda: f"{len(t['found'])} found, {t['seconds']:.1f} s"}[box]()


def arrows(lit, idle):
    """The lines, as a picture behind the boxes"""
    def color(a):
        if idle:
            return "#66758a"
        return "#c3cddb" if a not in lit else "#b23a3a" if BOXES[a[1]][6] == "bad" else "#0b63b5"
    order = sorted(ARROWS, key=lambda a: a in lit)          # the lit lines are on top
    heads = "".join(f'<marker id="m{c[1:]}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="8" markerHeight="8" markerUnits="userSpaceOnUse" orient="auto">'
                    f'<path d="M0 0L8 4L0 8z" fill="{c}"/></marker>' for c in {color(a) for a in ARROWS})
    lines = "".join(f'<path d="{ARROWS[a]}" fill="none" stroke="{color(a)}" stroke-width="{3 if a in lit else 1.5}" marker-end="url(#m{color(a)[1:]})"/>' for a in order)
    return "data:image/svg+xml," + quote(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" preserveAspectRatio="none"><defs>{heads}</defs>{lines}</svg>')


def route_map(r=None, chunks=(), places=None, running=False):
    """The diagram and the text of every box. r=None: before the first question."""
    boxes = way(r, running) if r else []
    now = boxes[-1] if running else None
    lit = set(zip(boxes, boxes[1:]))
    trace = {}
    for t in r["trace"] if r else []:
        trace.setdefault("nosearch" if t["name"] == "chat" else t["name"], []).append(t)
    # open first: the decision of the router. While it works: the last finished step
    first = "route" if not running and (not r or "route" in boxes) else boxes[-2] if len(boxes) > 1 else "question"
    if r and not running and "route" not in boxes:
        first = "guard"
    drawn = panes = ""
    for box, (title, idle_text, x, y, w, h, kind, does) in BOXES.items():
        visits = trace.get(box, []) if box != "remember" else []
        used = not r or box in boxes
        done = used and r and box != now
        small = small_text(box, visits[-1] if visits else None, r) if done else "working" if box == now else idle_text if not r else "not used" if not running else idle_text
        seconds = f"<small>{sum(t['seconds'] for t in visits):.1f} s</small>" if done and visits and box != "correct" else ""
        times = f'<span class="times">{len(visits)}x</span>' if len(visits) > 1 else ""
        drawn += (f'<label class="box b-{box} {kind}{"" if used else " off"}{" now" if box == now else ""}" style="left:{100 * x / WIDTH:.2f}%;top:{100 * y / HEIGHT:.2f}%;'
                  f'width:{100 * w / WIDTH:.2f}%;height:{100 * h / HEIGHT:.2f}%"><input type="radio" name="loopbox"{" checked" if box == first else ""}>'
                  f'<b>{title}</b><small>{escape(small)}</small>{seconds}{times}</label>')
        who = f"<span>{worker(visits[0])}</span>" if visits and box != "nosearch" else ""
        text = f"<p>{does}</p>"
        if box == now:
            text += "<p>Working now.</p>"
        if done and visits and box != "nosearch":
            text = "".join((f'<div class="visit">{"First" if n == 0 else "Second"} time, {t["seconds"]:.1f} s</div>' if len(visits) > 1 else "") + visit(t, r, chunks, places or {})
                           for n, t in enumerate(visits))
        elif done:
            text += ending(box, r)
        elif r and not running:
            text += f"<p><b>Not used for this question.</b> {reason_unused(box, r)}</p>"
        elif not r and box == "route":
            text += junction({"strategy": "", "sure": {}}).replace('<div class="bar"><i style="width:0%">', '<div class="bar"><i style="width:100%">')
        panes += f'<div class="pane p-{box}"><div class="title"><b>{title}</b>{who}</div>{text}</div>'
    for text, x, y, arrow in LABELS:
        drawn += f'<span class="label{" lit" if arrow in lit else ""}" style="left:{100 * x / WIDTH:.2f}%;top:{100 * y / HEIGHT:.2f}%">{text}</span>'
    key = ('<div class="key"><span><i class="ai"></i>an AI model works here</span><span><i class="code"></i>search and our own code</span>'
           + ('<span><i class="off" style="border-style:dashed"></i>not used</span>' if r and not running else "") + "<span>Click a box to look inside.</span></div>")
    return f'{CSS}<div class="loop"><div class="scroll"><div class="draw" style="background-image:url(\'{arrows(lit, not r)}\')">{drawn}</div></div>{key}{panes}</div>'


def totals(r):
    """The line under the title"""
    trace = r["trace"]
    return (f"{sum(t['seconds'] for t in trace):.1f} seconds, {plural(sum(t['calls'] for t in trace), 'model call')}, "
            f"${sum(t['dollars'] for t in trace):.4f} at list price")


def find_places(engine, r):
    """Where the passages are in the two basic searches of the question itself. Shows why a passage was found."""
    ids = {i for t in r["trace"] for i in t.get("found", [])}
    if not ids:
        return {}
    words = {i: n for n, i in enumerate(engine.keyword(r["query"], 50), 1)}
    meaning = {i: n for n, i in enumerate(engine.semantic(r["query"], 50), 1)}
    return {i: (words.get(i), meaning.get(i)) for i in ids}
