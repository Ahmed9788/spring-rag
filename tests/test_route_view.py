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
        trace += [step("generate", passages=[1], wrote=True), step("verify", skipped=False, checked=2, removed=["<script>x</script>"], supported=True)]
    trace.append(step("remember"))
    return {"strategy": strategy, "status": status, "trace": trace, "sources": [{"n": 1}], "history": [["q", "a"]], "corrected": False, **more}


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


def test_skipped_stops_have_a_reason():
    assert "Not needed: lookup finds few passages" in v.route_map(result("lookup", by="rule", searches=["server.port"]), CHUNKS, {})
    assert "nothing to look for" in v.route_map(result("off_topic", "off_topic"), CHUNKS, {})


def test_the_running_stop_follows_the_graph():
    state = {"trace": [step("retrieve")], "strategy": "lookup", "status": "", "corrected": False}
    assert v.next_stop(state) == "generate" and v.next_stop({**state, "strategy": "multi"}) == "select"
