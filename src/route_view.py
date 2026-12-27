"""The route map of the page: which path a question took, why, and what happened at every stop. Makes HTML from the trace."""
import re
from html import escape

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
STOPS = {"guard": "Safety check", "route": "Choose the path", "retrieve": "Search the documentation", "select": "Keep the useful passages",
         "generate": "Write the answer", "verify": "Check every sentence", "correct": "Search again with other words",
         "chat": "Reply without a search", "remember": "Remember for follow-ups"}
SEARCHER = "our code" if EMBEDDER == LOCAL_EMBEDDER else "Qwen embeddings and our code"
WORKERS = {"guard": "our code", "retrieve": SEARCHER, "select": "DeepSeek", "generate": "DeepSeek", "verify": "DeepSeek",
           "correct": "DeepSeek", "chat": "DeepSeek", "remember": "our code"}

CSS = """<style>
.rm{--ink:#16243a;--soft:#4d5d73;--track:#c3cddb;--line:#4d5d73;color:var(--ink);font-size:.94rem;line-height:1.5}
.rm *{box-sizing:border-box}
.rm p{margin:.15rem 0 .4rem;max-width:62ch}
.rm code{font-size:.86em;background:#e9eef5;color:var(--ink);padding:.08em .35em;border-radius:3px;overflow-wrap:anywhere}
.rm .total{display:flex;flex-wrap:wrap;gap:.2rem 1.4rem;margin:0 0 .5rem;color:var(--soft)}
.rm .total b{color:var(--ink);font-weight:700}
.rm .strip{display:flex;height:10px;gap:2px;margin:0 0 .3rem}
.rm .strip i{display:block;background:var(--line);min-width:2px}
.rm .strip i.code{background:var(--track)}
.rm .key{color:var(--soft);font-size:.82rem;margin-bottom:1.1rem}
.rm .stop{position:relative;padding:0 0 1.25rem 2.1rem}
.rm .stop:before{content:"";position:absolute;left:8px;top:.7rem;bottom:-.7rem;width:6px;background:var(--line)}
.rm .stop:last-child:before{display:none}
.rm .stop:after{content:"";position:absolute;left:1px;top:.12rem;width:20px;height:20px;border-radius:50%;background:#fff;border:5px solid var(--line)}
.rm .before{--line:#16243a}
.rm .skip:after{width:12px;height:12px;left:5px;top:.35rem;border:3px solid var(--track)}
.rm .skip{color:var(--soft);padding-bottom:1rem}
.rm .bad:after{background:#b5174f;border-color:#b5174f}
.rm .now:after{animation:rm-pulse 1.1s ease-in-out infinite}
.rm .now:before{display:none}
@keyframes rm-pulse{50%{background:var(--line)}}
@media (prefers-reduced-motion:reduce){.rm .now:after{animation:none;background:var(--line)}}
.rm .head{display:flex;align-items:baseline;gap:.6rem}
.rm .head b{font-weight:700;font-size:1.04rem}
.rm .head span{color:var(--soft);font-size:.84rem}
.rm .head .t{margin-left:auto;white-space:nowrap;font-variant-numeric:tabular-nums}
.rm .skip .head b{font-weight:600;font-size:.94rem}
.rm .lines{margin:.6rem 0 .7rem -1.25rem;position:relative}
.rm .row{display:grid;grid-template-columns:2.6rem 5.2rem 1fr 3.4rem;align-items:center;column-gap:.95rem;padding:.3rem 0;color:var(--soft)}
.rm .row .rail{height:6px;background:var(--track);position:relative;margin-left:0}
.rm .row .rail:after{content:"";position:absolute;right:-7px;top:-4px;width:14px;height:14px;border-radius:50%;background:#fff;border:3px solid var(--track)}
.rm .row b{font-weight:600}
.rm .row .for{font-size:.86rem;line-height:1.3}
.rm .row .p{text-align:right;font-variant-numeric:tabular-nums}
.rm .row.on{color:var(--ink)}
.rm .row.on b{color:var(--c);font-weight:800;font-size:1.05rem}
.rm .row.on .p{font-weight:800;color:var(--c)}
.rm .row.on .rail,.rm .legend .rail{background:var(--c)}
.rm .row.on .rail{height:10px}
.rm .row.on .rail:after{border:5px solid var(--c);width:20px;height:20px;top:-5px;right:-10px}
.rm .legend .rail:after{border-color:var(--c)}
.rm .legend b{color:var(--ink)}
.rm .legend .row{grid-template-columns:2.6rem 5.2rem 1fr;padding:.45rem 0}
.rm .why{border-left:4px solid var(--line);padding:.1rem 0 .1rem .8rem;margin:.5rem 0}
.rm details{margin:.35rem 0}
.rm summary{cursor:pointer;color:var(--ink);font-weight:600;text-decoration:underline;text-decoration-color:var(--track);text-underline-offset:4px}
.rm summary:focus-visible{outline:3px solid #0b63b5;outline-offset:2px}
.rm ul{margin:.3rem 0 .4rem;padding-left:1.1rem}
.rm li{margin:.2rem 0}
.rm .wide{overflow-x:auto}
.rm table{min-width:25rem;border-collapse:collapse;width:100%;margin:.4rem 0;font-size:.86rem}
.rm th{text-align:left;font-weight:600;color:var(--soft);padding:.25rem .5rem .25rem 0;border:0;border-bottom:2px solid var(--track)}
.rm td{padding:.35rem .5rem .35rem 0;border:0;border-bottom:1px solid #dfe5ed;vertical-align:top}
.rm td.n{white-space:nowrap;font-variant-numeric:tabular-nums}
.rm td small{display:block;color:var(--soft);font-size:.92em}
.rm tr.out td{color:var(--soft)}
.rm a{color:#0b63b5}
@media (max-width:640px){.rm .row{grid-template-columns:1.5rem 4.8rem 1fr 2.9rem;column-gap:.8rem}}
</style>"""


def name_of(path):
    return NAMES.get(path, path)


def percent(p):
    return "under 1%" if 0 < p < 0.01 else f"{p:.0%}"


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def quoted(texts):
    return "<ul>" + "".join(f"<li>{escape(t)}</li>" for t in texts) + "</ul>"


def sentences(texts):
    """What the check removed. A code example is shown as code."""
    return "<ul>" + "".join(f"<li>Code example: <code>{escape(re.sub(r'^```[a-z]*|```$', '', t.strip()).strip())}</code></li>" if t.startswith("```")
                            else "<li>" + re.sub(r"`([^`]+)`", r"<code>\1</code>", escape(t)) + "</li>" for t in texts) + "</ul>"


def title_parts(title):
    """"Page > Part > `@Bean`" -> ("Page › Part", "@Bean")"""
    *parents, last = title.replace("`", "").split(" > ")
    return " › ".join(parents), last


def working(stop):
    """Next to the question, while the answer is not ready"""
    return f'{CSS}<div class="rm"><div class="stop now"><div class="head"><b>{STOPS[stop]}</b><span>working now</span></div></div></div>'


def legend():
    """Before the first question: the map with all its lines."""
    rows = "".join(f'<div class="row" style="--c:{PATHS[p][0]}"><div class="rail"></div><b>{name_of(p)}</b><div class="for">{PATHS[p][1]}</div></div>'
                   for p in PATHS if p not in NO_SEARCH)
    return f'{CSS}<div class="rm"><div class="legend">{rows}</div></div>'


# ---------- the router ----------
def junction(t):
    """All the paths, with how well each one fits. The chosen one has its colour."""
    rows = ""
    for p, (color, use, _) in PATHS.items():
        on = p == t["strategy"]
        value = percent(t["sure"].get(p, 0)) if t["sure"] else ("chosen" if on else "")
        rows += (f'<div class="row{" on" if on else ""}" style="--c:{color}"><div class="rail"></div><b>{name_of(p)}</b>'
                 f'<div class="for">{use}</div><div class="p">{value}</div></div>')
    return f'<div class="lines">{rows}</div>'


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
    """places: {chunk number: (place in the keyword search, place in the meaning search)} for the question itself"""
    rows = ""
    for n, i in enumerate(ids[:limit], 1):
        c = chunks[i]
        parents, last = title_parts(c["title"])
        words, meaning = places.get(i, (None, None))
        found = [f"keywords #{words}"] * bool(words) + [f"meaning #{meaning}"] * bool(meaning)
        rows += (f'<tr class="{"out" if kept is not None and i not in kept else ""}"><td class="n">{n}</td>'
                 f'<td><a href="{escape(c["url"], quote=True)}" target="_blank" rel="noopener">{escape(last)}</a><small>{escape(parents)}</small></td>'
                 f'<td class="n">{"<br>".join(found) or "extra search"}</td>'
                 + (f'<td class="n">{"kept" if i in kept else "dropped"}</td>' if kept is not None else "") + "</tr>")
    head = "<th></th><th>Passage</th><th>Found by</th>" + ("<th>Result</th>" if kept is not None else "")
    return f'<div class="wide"><table><tr>{head}</tr>{rows}</table></div>'


# ---------- every stop ----------
def body(t, r, chunks, places):
    """Returns the text under the name of the stop, and if something went wrong there."""
    kind = t["name"]
    if kind == "guard":
        if t["blocked"]:
            return "<p>Stopped here: the question is empty, too long, or tries to change the rules of the assistant.</p>", True
        return f"<p>{t['length']} of 500 letters, and no attempt to change the rules of the assistant.</p>", False
    if kind == "route":
        html = ""
        if t["query"] != t["asked"]:
            html += f"<p>This is a follow-up. With the conversation it means: <b>{escape(t['query'])}</b></p>"
        html += junction(t) + f'<div class="why">{why(t)}</div>'
        if t["searches"] and t["by"] != "rule" and t["strategy"] not in NO_SEARCH:
            title = "Name to look for" if t["strategy"] == "lookup" else "Search texts written by DeepSeek"
            html += f"<p>{title}:</p>" + quoted(t["searches"])
        return html, False
    if kind == "retrieve":
        both = sum(all(places.get(i, (None, None))) for i in t["found"])
        extra = sum(not any(places.get(i, (None, None))) for i in t["found"])
        html = f"<p>{PATHS[r['strategy']][2]}</p><p>Found {plural(len(t['found']), 'passage')} of {len(chunks):,}. "
        html += f"{both or 'None'} of them {'is' if both < 2 else 'are'} in the top 50 for both keywords and meaning of the question itself."
        html += (f" A search with only the question would miss {extra} of them." if extra else "") + "</p>"
        return html + f"<details><summary>Show the passages found</summary>{passages(t['found'], chunks, places)}</details>", False
    if kind == "select":
        kept = f"kept {len(t['kept'])}, the most useful first" if t["kept"] else "kept none"
        html = f"<p>Read {plural(len(t['before']), 'passage')} and {kept}.</p>"
        if not t["enough"]:
            html += "<p>They do not contain the answer.</p>"
        return html + f"<details><summary>Show what was kept and dropped</summary>{passages(t['before'], chunks, places, set(t['kept']))}</details>", not t["enough"]
    if kind == "generate":
        if not t["wrote"]:
            return f"<p>Read {plural(len(t['passages']), 'passage')} and did not find the answer in them.</p>", True
        cited = f" The final answer cites {len(r['sources'])} of them." if r["sources"] else ""
        return f"<p>Wrote the answer from {plural(len(t['passages']), 'passage')} only.{cited}</p>", False
    if kind == "verify":
        if t["skipped"]:
            return "<p>There was no answer to check.</p>", False
        gone = t["removed"]
        html = f"<p>Compared {plural(t['checked'], 'sentence')} with the passages. " + ("All are supported.</p>" if not gone else f"Removed {len(gone)} without support:</p>" + sentences(gone))
        return html + ("" if t["supported"] else "<p>Nothing useful was left.</p>"), not t["supported"]
    if kind == "correct":
        words = f"<p>New search texts:</p>{quoted(t['searches'])}" if t["searches"] else "<p>Searched the question again with keywords and meaning.</p>"
        return words + f"<p>Now {plural(len(t['found']), 'passage')} to read.</p>", False
    if kind == "chat":
        return "<p>Answered from the conversation. The documentation is not needed.</p>", False
    if r["status"] == "answered":
        n = len(r["history"])
        return f"<p>{'This answer' if n == 1 else f'The last {n} answers'} can be used to understand your next question. It keeps 3 at most.</p>", False
    return "<p>Nothing to remember, because there was no answer from the documentation.</p>", False


def not_taken(r):
    """The stops that this question did not need: {after this stop: (name, reason)}"""
    names = [t["name"] for t in r["trace"]]
    if r["status"] == "blocked":
        return {"guard": ("Everything else", "A blocked question reaches no model.")}
    if r["strategy"] in NO_SEARCH:
        reason = "This is not a question for the documentation." if r["strategy"] == "chat" else "The question is not about Spring, so there is nothing to look for."
        return {"route": ("Search, write and check", reason)}
    out = {}
    if "select" not in names:
        out["retrieve"] = (STOPS["select"], f"Not needed: {r['strategy']} finds few passages, so all of them go to the answer.")
    if "correct" not in names:
        out["verify"] = (STOPS["correct"], "Not needed: the first search gave a supported answer.")
    return out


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


def worker(t):
    if t["name"] != "route":
        return "our code" if t.get("skipped") else WORKERS[t["name"]]
    if t["by"] == "rule":
        return "our code" + (" and DeepSeek" if t["calls"] else "")
    return "DeepSeek" if t["by"] == "llm" else "Jev" + (" and DeepSeek" if t["calls"] > 1 else "")


def route_map(r, chunks, places, running=False):
    trace, color = r["trace"], PATHS.get(r["strategy"], PATHS["chat"])[0]
    total = sum(t["seconds"] for t in trace)
    calls, dollars = sum(t["calls"] for t in trace), sum(t["dollars"] for t in trace)
    html = (f'<div class="total"><span><b>{total:.1f}</b> seconds</span><span><b>{calls}</b> model call{"" if calls == 1 else "s"}</span>'
            f'<span><b>${dollars:.4f}</b> at list price</span></div>')
    html += '<div class="strip">' + "".join(
        f'<i class="{"code" if worker(t) == "our code" else ""}" style="flex:{max(t["seconds"], 0.01) * 100:.0f}" title="{STOPS[t["name"]]}: {t["seconds"]} s"></i>' for t in trace) + "</div>"
    html += '<div class="key">Where the time went. Coloured parts are models, grey parts are our own code.</div>'
    skipped = {} if running else not_taken(r)
    for n, t in enumerate(trace):
        text, bad = body(t, r, chunks, places)
        before = n < 1 or (n == 1 and t["name"] == "remember")
        html += (f'<div class="stop{" before" if before else ""}{" bad" if bad else ""}"><div class="head"><b>{STOPS[t["name"]]}</b><span>{worker(t)}</span>'
                 f'<span class="t">{t["seconds"]:.1f} s</span></div>{text}</div>')
        last_time = all(x["name"] != t["name"] for x in trace[n + 1:])
        if t["name"] in skipped and last_time:
            name, reason = skipped[t["name"]]
            html += f'<div class="stop skip"><div class="head"><b>{name}</b><span>skipped</span></div>{reason}</div>'
    now = next_stop(r) if running else None
    if now:
        html += f'<div class="stop now"><div class="head"><b>{STOPS[now]}</b><span>working</span></div></div>'
    return f'{CSS}<div class="rm" style="--line:{color}">{html}</div>'


def find_places(engine, r):
    """Where the passages are in the two basic searches of the question itself. Shows why a passage was found."""
    ids = {i for t in r["trace"] for i in t.get("found", [])}
    if not ids:
        return {}
    words = {i: n for n, i in enumerate(engine.keyword(r["query"], 50), 1)}
    meaning = {i: n for n, i in enumerate(engine.semantic(r["query"], 50), 1)}
    return {i: (words.get(i), meaning.get(i)) for i in ids}
