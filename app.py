"""The web page:  streamlit run app.py"""
import json
import os
import sys
import uuid

sys.path.insert(0, "src")
import streamlit as st

st.secrets.load_if_toml_exists()        # on Streamlit Cloud the key is in "Secrets"; on a computer it is in .env
from config import UserError

st.set_page_config(page_title="Spring assistant", layout="centered")


@st.cache_resource(show_spinner="Loading the documentation ...")
def load():
    from pipeline import Pipeline
    return Pipeline()


def show_details(r):
    if r["sources"]:
        st.markdown("**Sources**\n" + "\n".join(f"- [{s['n']}] [{s['title']}]({s['url']})" for s in r["sources"]))
    with st.expander(f"How it was answered: {r['strategy'] or r['status']} ({sum(t for _, t in r['steps']):.1f} s)"):
        if r["query"] != r["question"]:
            st.write("Understood as:", r["query"])
        if r["strategy"]:
            st.write(f"Router chose **{r['strategy']}**:", r["reason"])
        if r["searches"]:
            st.write("Searched for:", r["searches"])
        if r["corrected"]:
            st.write("The first search was not enough, so it searched again with other words.")
        if r["removed"]:
            st.write("Removed, because the sources do not support it:", r["removed"])
        st.write("Steps (seconds):", " → ".join(f"{name} {t}" for name, t in r["steps"]))
        st.write(f"{r['calls']} Gemini calls, about ${r['dollars']:.5f} on the paid plan")


try:
    pipeline = load()
except UserError as e:
    st.error(str(e))
    st.stop()
if "chat" not in st.session_state:
    st.session_state.chat, st.session_state.turns = str(uuid.uuid4()), []

st.title("Spring assistant")
st.caption("Answers from the Spring Boot 4.2.1 and Spring Framework 7.1.1 documentation, with sources. It says so when it does not know.")
if st.sidebar.button("New conversation"):
    st.session_state.chat, st.session_state.turns = str(uuid.uuid4()), []

for r in st.session_state.turns:
    st.chat_message("user").write(r["question"])
    with st.chat_message("assistant"):
        st.markdown(r["answer"])
        show_details(r)

if question := st.chat_input("Ask about Spring"):
    st.chat_message("user").write(question)
    with st.chat_message("assistant"):
        try:
            with st.spinner("Searching ..."):
                r = pipeline.ask(question, st.session_state.chat)
        except UserError as e:
            st.error(str(e))
            st.stop()
        if os.environ.get("SAVE_CHATS") == "1":         # off by default: the questions are private
            with open("chat_log.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        st.markdown(r["answer"])
        show_details(r)
    st.session_state.turns.append(r)
