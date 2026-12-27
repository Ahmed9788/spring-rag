"""The web page:  streamlit run app.py"""
import json
import os
import re
import sys
import uuid
from html import escape

sys.path.insert(0, "src")
import streamlit as st

st.secrets.load_if_toml_exists()        # on Streamlit Cloud the key is in "Secrets"; on a computer it is in .env
from config import BOOT_VERSION, FRAMEWORK_VERSION, UserError
from route_view import PATHS, find_places, legend, name_of, next_stop, route_map, title_parts, working

st.set_page_config(page_title="Spring assistant", page_icon=":material/route:", layout="wide")

TRY = {"lookup": "server.port default value",
       "semantic": "How do I upload a file?",
       "hybrid": "How do I set a timeout on RestClient?",
       "multi": "What is the difference between @Bean and @Service?",
       "overview": "Explain how auto-configuration works",
       "expand": "users lose their running requests every time I deploy a new version",
       "off_topic": "How do I cook rice?"}

STYLE = """<style>
.block-container{max-width:1360px;padding-top:3.2rem}
[data-testid="stBottomBlockContainer"]{max-width:1360px}
.asked{font-size:1.3rem;font-weight:700;line-height:1.35;color:#16243a;margin:0;max-width:34em;text-wrap:balance;overflow-wrap:anywhere}
.sources{font-size:.92rem;line-height:1.45}
.sources div{display:flex;gap:.6rem;margin:.35rem 0}
.sources .n{flex:none;min-width:1.9rem;color:#4d5d73;font-variant-numeric:tabular-nums}
.sources small{color:#4d5d73;font-size:.92em}
.sources a{color:#0b63b5}
[data-testid="stMarkdownContainer"] :not(pre)>code{font-size:.85em;color:#16243a;background:#e9eef5}
[class*="st-key-map-"]{background:#f1f5fa;padding:1.4rem 1.5rem 1.2rem;border-radius:6px}
[class*="st-key-turn-"]{padding-bottom:1.6rem;margin-bottom:.6rem;border-bottom:1px solid #dfe5ed}
[class*="st-key-try-"] button{justify-content:flex-start;text-align:left;border:0;border-left:6px solid var(--c);border-radius:0;background:#f1f5fa;padding:.6rem .9rem;color:#16243a}
[class*="st-key-try-"] button>div{justify-content:flex-start;width:100%}
[class*="st-key-try-"] button:hover{background:#e3eaf3;color:#16243a}
""" + "".join(f".st-key-try-{p}{{--c:{PATHS[p][0]}}}" for p in TRY) + """
@media (min-width:900px){
 [data-testid="stColumn"]:has([class*="st-key-map-"])>div{height:100%}
 [data-testid="stColumn"] [data-testid="stLayoutWrapper"]:has(>[class*="st-key-map-"]){position:sticky;top:1.2rem;flex:none}
 [class*="st-key-map-"]{max-height:calc(100vh - 11.5rem);overflow-y:auto;scrollbar-width:thin}
}
</style>"""


@st.cache_resource(show_spinner="Loading the documentation ...")
def load():
    from pipeline import Pipeline
    return Pipeline()


def new_conversation():
    st.session_state.chat, st.session_state.turns, st.session_state.shown = str(uuid.uuid4()), [], 0


def ask_example(question):
    st.session_state.example = question


def with_links(answer, sources):
    """[1] in the text becomes a link to the source. Code stays as it is."""
    urls = {str(s["n"]): s["url"] for s in sources}
    parts = re.split(r"(```.*?```|`[^`\n]*`)", answer, flags=re.S)
    return "".join(p if n % 2 else re.sub(r"\[(\d+)\](?!\()", lambda m: f"[\\[{m[1]}\\]]({urls[m[1]]})" if m[1] in urls else m[0], p)
                   for n, p in enumerate(parts))


def show_answer(r):
    st.markdown(with_links(r["answer"], r["sources"]))
    if r["sources"]:
        rows, numbers = "", {}
        for s in r["sources"]:              # two passages can be from the same section
            numbers.setdefault((s["title"], s["url"]), []).append(str(s["n"]))
        for (whole, url), n in numbers.items():
            parents, last = title_parts(whole)
            rows += (f'<div><span class="n">{", ".join(n)}</span><span><a href="{escape(url, quote=True)}" target="_blank" rel="noopener">{escape(last)}</a> '
                     f'<small>{escape(parents)}</small></span></div>')
        st.html(f'<div class="sources"><b>Sources</b>{rows}</div>')


def show_map(r, running=False):
    st.html(route_map(r, pipeline.chunks, r.get("places") or {}, running))


st.html(STYLE)
try:
    pipeline = load()
except UserError as e:
    st.error(str(e))
    st.stop()
if "chat" not in st.session_state:
    new_conversation()
turns = st.session_state.turns
question = st.chat_input("Ask about Spring") or st.session_state.pop("example", None)

title, button = st.columns([5, 1], vertical_alignment="bottom")
title.title("Spring assistant", anchor=False)
title.write(f"Answers only from the Spring Boot {BOOT_VERSION} and Spring Framework {FRAMEWORK_VERSION} documentation, and shows how it found them.")
if turns:
    button.button("New conversation", on_click=new_conversation, width="stretch")

left, right = st.columns([1, 1], gap="large")
with left:
    examples = st.empty()               # always here, so the buttons go away at once when a question starts
    if not turns and not question:
        with examples.container():
            st.subheader("Try a question", anchor=False)
            for path, text in TRY.items():
                st.button(text, key=f"try-{path}", on_click=ask_example, args=(text,), width="stretch")
    for n, r in enumerate(turns):
        with st.container(key=f"turn-{n}"):
            st.html(f'<p class="asked">{escape(r["question"])}</p>')
            show_answer(r)
            if len(turns) > 1 or question:
                here = n == st.session_state.shown and not question
                label = f"{name_of(r['strategy']) or 'blocked'}, {sum(t['seconds'] for t in r['trace']):.1f} s"
                if st.button(f"Route on the map: {label}" if here else f"Show route: {label}", key=f"show-{n}", disabled=here):
                    st.session_state.shown = n
                    st.rerun()
    if question:
        with st.container(key=f"turn-{len(turns)}"):
            st.html(f'<p class="asked">{escape(question)}</p>')
            waiting = st.empty()
            waiting.html(working("guard"))
# another key = a new box, so the finished map starts at the top
with right, st.container(key="map-live" if question else f"map-{len(turns)}-{st.session_state.shown}"):
    heading, space = st.empty(), st.empty()
    if not question:
        if turns:
            shown = turns[st.session_state.shown]
            heading.subheader(f"Route: {name_of(shown['strategy']) or 'blocked'}", anchor=False)
            with space:
                show_map(shown)
        else:
            heading.subheader("Six ways to search", anchor=False)
            space.html(legend() + '<p style="max-width:58ch;margin:.8rem 0 0">Every question takes the path that fits it best. Ask one, and this map shows '
                       "which path it took, why the others were not chosen, and what happened at every stop.</p>")

if question:
    heading.subheader("Choosing the route", anchor=False)

    def watch(state):
        if state["strategy"]:
            heading.subheader(f"Route: {name_of(state['strategy'])}", anchor=False)
        with space:
            show_map(state, running=True)
        if next_stop(state):
            waiting.html(working(next_stop(state)))
    try:
        r = pipeline.ask(question, st.session_state.chat, watch)
        r["places"] = find_places(pipeline.search_engine, r)
    except UserError as e:
        waiting.error(str(e))
        st.stop()
    if os.environ.get("SAVE_CHATS") == "1":         # off by default: the questions are private
        with open("chat_log.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({k: v for k, v in r.items() if k not in ("trace", "places")}, ensure_ascii=False) + "\n")
    turns.append(r)
    st.session_state.shown = len(turns) - 1
    st.rerun()
