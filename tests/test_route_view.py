"""Tests of the route map: does every kind of question give a correct and safe page?"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import route_view as v

CHUNKS = [{"title": "Page > <b>Part</b> " + str(n), "url": "https://docs.spring.io/x"} for n in range(4)]


def step(name, **detail):
    return {"name": name, "seconds": 0.5, "calls": 1, "dollars": 0.0001, **detail}


def result(strategy="hybrid", status="answered", by="jev", sure=None, searches=(), query="q", **more):
    sure = {**dict.fromkeys(v.PATHS, 0), strategy: 0.93, **(sure or {})} if by == "jev" else {}
    route = step("route", strategy=strategy, searches=list(searches), reason="because", by=by, sure=sure, query=query, asked="q")
    trace = [step("guard", length=1, blocked=False), route]
    if strategy not in v.NO_SEARCH:
        trace += [step("retrieve", found=[0, 1, 2])]
        if strategy not in v.SKIPS_SELECT:
            trace += [step("select", before=[0, 1, 2], kept=[1], enough=True)]
        trace += [step("generate", passages=[1], wrote=True, draft="<script>x</script>"), step("verify", skipped=False, sentences=["<script>x</script>", "y"], removed=["<script>x</script>"], supported=True)]
    trace.append(step("remember"))
    return {"strategy": strategy, "status": status, "question": "<script>q</script>", "query": query, "answer": "a", "trace": trace, "sources": [{"n": 1, "title": "T", "url": "u"}], "history": [["q", "a"]], "corrected": False, **more}


def test_every_path_has_a_map_without_foreign_html():
    for strategy in v.PATHS:
        html = v.route_map(result(strategy), CHUNKS, {1: (2, 1)})
        assert "<script>" not in html and "<b>Part" not in html and f'<b>{v.name_of(strategy)}</b>' in html
    assert "extra search" in v.route_map(result(), CHUNKS, {1: (2, 1)})


def test_the_reason_names_the_closest_other_path():
    html = v.route_map(result(sure={"lookup": 0.04}), CHUNKS, {})
    assert "93%" in html and "The closest other path was <b>lookup</b> with 4%" in html


def test_a_refusal_that_was_not_sure_enough_is_explained():
    assert "at least 90% sure" in v.route_map(result("semantic", sure={"semantic": 0.1, "off_topic": 0.8}), CHUNKS, {})


def test_unused_boxes_have_a_reason():
    assert "lookup finds only a few passages" in v.route_map(result("lookup", by="rule", searches=["server.port"]), CHUNKS, {})
    assert "not about Spring, so nothing is searched" in v.route_map(result("off_topic", "off_topic"), CHUNKS, {})


def test_every_way_follows_the_arrows():
    """Also the second search, from Select and from Verify, and while the steps are running."""
    no = step("select", before=[0], kept=[], enough=False)
    again = step("correct", searches=["x"], found=[0, 1])
    yes = step("select", before=[0], kept=[0], enough=True)
    write = step("generate", passages=[0], wrote=False, draft="")
    check = step("verify", skipped=True)
    start = result()["trace"][:3]
    ways = [result(s, {"chat": "chat", "off_topic": "off_topic"}.get(s, "answered")) for s in v.PATHS]
    for steps in ([no, again, no], [no, again, yes, write, check], [yes, write, check, again, no], [write, check, again, yes, write, check]):
        ways.append(result(status="no_evidence") | {"trace": start + steps + [step("remember")]})
    for r in ways:
        boxes = v.way(r)
        assert set(zip(boxes, boxes[1:])) <= set(v.ARROWS), boxes
        assert v.route_map(r, CHUNKS, {}).count(" checked>") == 1
    html = v.route_map(ways[-1], CHUNKS, {})
    assert "Second time" in html and '<span class="times">2x</span>' in html


def test_a_blocked_question_and_the_empty_page():
    r = result() | {"strategy": "", "status": "blocked", "trace": [step("guard", length=1, blocked=True), step("remember")]}
    assert v.way(r) == ["question", "guard", "blocked"] and "No model reads this question" in v.route_map(r, CHUNKS, {})
    assert v.route_map().count('type="radio"') == len(v.BOXES)


def test_the_running_stop_follows_the_graph():
    state = {"trace": [step("retrieve")], "strategy": "lookup", "status": "", "corrected": False}
    assert v.next_stop(state) == "generate" and v.next_stop({**state, "strategy": "multi"}) == "select"
    assert v.way({**state, "trace": result()["trace"][:3]}, running=True)[-1] == "generate"
