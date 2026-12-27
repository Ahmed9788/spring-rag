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
from route_view import PATHS, WORKING, find_places, name_of, next_stop, route_map, title_parts, totals

st.set_page_config(page_title="Spring assistant", page_icon=":material/route:", layout="wide")

TRY = {"lookup": "server.port default value",
       "semantic": "How do I upload a file?",
       "hybrid": "How do I set a timeout on RestClient?",
       "multi": "What is the difference between @Bean and @Service?",
       "overview": "Explain how auto-configuration works",
       "expand": "users lose their running requests every time I deploy a new version",
       "off_topic": "How do I cook rice?"}

STYLE = """<style>
.block-container{max-width:1760px;padding:1.1rem 1.6rem 1rem}
[data-testid="stHeader"]{background:none;pointer-events:none;height:0}
.brand{display:flex;flex-direction:column;line-height:1.25;color:#16243a}
.brand b{font-size:1.35rem;font-weight:800}
.brand span{font-size:.86rem;color:#4d5d73}
.st-key-chat{border:1px solid #c3cddb;border-radius:12px;padding:1rem;background:#fff}
.me{display:flex;justify-content:flex-end}
.me div{background:#0b63b5;color:#fff;border-radius:16px 16px 4px 16px;padding:.6rem .95rem;max-width:82%;line-height:1.45;overflow-wrap:anywhere;white-space:pre-wrap}
.st-key-chat [data-testid="stChatMessage"]{background:none;padding:0;gap:.6rem;align-items:flex-start}
.st-key-chat [data-testid="stChatMessageContent"]{background:#eef2f8;border-radius:4px 16px 16px 16px;padding:.7rem 1rem;flex:0 1 auto;width:auto;max-width:90%;min-width:0;margin:0 auto 0 0}
.st-key-chat [data-testid="stChatMessageContent"] [data-testid="stVerticalBlock"]{gap:.55rem}
.sources{display:flex;flex-wrap:wrap;gap:.35rem;font-size:.84rem;line-height:1.3}
.sources a{background:#fff;border:1px solid #c3cddb;border-radius:6px;padding:.25rem .55rem;color:#0b63b5;text-decoration:none}
.sources a:hover{border-color:#0b63b5;text-decoration:underline}
.typing{display:flex;align-items:center;gap:.7rem;color:#16243a}
.typing i{display:inline-block;width:7px;height:7px;margin-right:4px;border-radius:50%;background:#4d5d73;animation:typing 1.2s infinite}
.typing i:nth-child(2){animation-delay:.2s}.typing i:nth-child(3){animation-delay:.4s}
@keyframes typing{0%,60%,100%{transform:none;opacity:.45}30%{transform:translateY(-4px);opacity:1}}
@media (prefers-reduced-motion:reduce){.typing i{animation:none}}
[data-testid="stMarkdownContainer"] :not(pre)>code{font-size:.85em;color:#16243a;background:#dde5ef}
[class*="st-key-try-"] button{justify-content:flex-start;text-align:left;background:#fff;color:#0b63b5;border-radius:12px;padding:.35rem .8rem;min-height:0}
[class*="st-key-try-"] button>div{justify-content:flex-start;width:100%}
[class*="st-key-show-"] button{min-height:0;padding:.2rem .7rem;font-size:.84rem;background:none}
.st-key-map{background:#f6f8fb;border-radius:12px;padding:1rem 1.2rem}
@media (min-width:1101px){
 [data-testid="stLayoutWrapper"]:has(>.st-key-chat){height:calc(100vh - 11.2rem)!important;flex:none!important}
 .st-key-chat{height:100%!important}
 [data-testid="stLayoutWrapper"]:has(>.st-key-map){height:calc(100vh - 2.2rem)!important;flex:none!important}
 .st-key-map{height:100%!important;flex-wrap:nowrap;overflow-y:auto;scrollbar-width:thin}
 .st-key-map>*{flex:none}
}
@media (max-width:1100px){
 [data-testid="stHorizontalBlock"]:has(.st-key-map){flex-direction:column}
 [data-testid="stHorizontalBlock"]:has(.st-key-map)>[data-testid="stColumn"]{width:100%;flex:none}
 [data-testid="stLayoutWrapper"]:has(>.st-key-chat){height:70vh!important;flex:none!important}
 .st-key-chat{height:100%!important}
}
pre code,pre code *{background:none!important}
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


def say():
    return st.chat_message("assistant", avatar=":material/smart_toy:")


def user_says(text):
    st.html(f'<div class="me"><div>{escape(text)}</div></div>')


def typing(text):
    return f'<div class="typing"><span><i></i><i></i><i></i></span>{text}</div>'


def show_answer(r):
    st.markdown(with_links(r["answer"], r["sources"]))
    if r["sources"]:
        links, numbers = "", {}
        for s in r["sources"]:              # two passages can be from the same section
            numbers.setdefault((s["title"], s["url"]), []).append(str(s["n"]))
        for (whole, url), n in numbers.items():
            parents, last = title_parts(whole)
            links += (f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener" title="{escape(parents, quote=True)}">'
                      f'[{", ".join(n)}] {escape(last)}</a>')
        st.html(f'<div class="sources">{links}</div>')


def show_turn(n):
    st.session_state.shown = n


st.html(STYLE)
try:
    pipeline = load()
except UserError as e:
    st.error(str(e))
    st.stop()
if "chat" not in st.session_state:
    new_conversation()
turns = st.session_state.turns

left, right = st.columns([36, 64], gap="medium")
with left:
    title, button = st.columns([3, 1.1], vertical_alignment="center")
    title.html(f'<div class="brand"><b>Spring assistant</b><span>Spring Boot {BOOT_VERSION} and Spring Framework {FRAMEWORK_VERSION}</span></div>')
    button.button("New chat", icon=":material/add:", on_click=new_conversation, disabled=not turns, width="stretch")
    messages = st.container(key="chat", height=600, autoscroll=True)
    question = st.chat_input("Ask about Spring", submit_mode="disable") or st.session_state.pop("example", None)
with messages:
    with say():
        st.markdown("Hi! Ask me anything about Spring. I answer only from the official documentation, and the diagram shows how I got there. "
                    "Each of these takes a different way:")
        for path, text in TRY.items():
            st.button(text, key=f"try-{path}", on_click=ask_example, args=(text,), disabled=bool(question))
    for n, r in enumerate(turns):
        user_says(r["question"])
        with say():
            show_answer(r)
            here = n == st.session_state.shown and not question
            st.button("Shown in the diagram" if here else "Show in the diagram", key=f"show-{n}", icon=":material/account_tree:",
                      on_click=show_turn, args=(n,), disabled=here or bool(question))
    if question:
        user_says(question)
        with say():
            waiting = st.empty()
            waiting.html(typing(WORKING["guard"]))


def heading(r):
    kind = f"{name_of(r['strategy'])}" if r["strategy"] else "blocked" if r["status"] == "blocked" else "choosing"
    about = PATHS[r["strategy"]][1] if r["strategy"] else ""
    return f'<div class="brand"><b>Search type: {kind}</b><span>{about + ". " if about else ""}{totals(r)}</span></div>'


with right, st.container(key="map"):
    head, space = st.empty(), st.empty()
    if not question:
        if turns:
            shown = turns[st.session_state.shown]
            head.html(heading(shown))
            space.html(route_map(shown, pipeline.chunks, shown["places"]))
        else:
            head.html('<div class="brand"><b>How an answer is made</b><span>Ask a question and watch it move through the boxes.</span></div>')
            space.html(route_map())

if question:
    def watch(state):
        head.html(heading(state))
        space.html(route_map(state, pipeline.chunks, {}, running=True))
        if next_stop(state):
            waiting.html(typing(WORKING[next_stop(state)]))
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
