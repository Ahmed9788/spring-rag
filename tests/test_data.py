"""Run:  python -m pytest -q      (after load_docs.py)"""
import io
import json
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from chunking import chunk_section, count_tokens, read_jsonl
from config import SECTIONS_FILE
from get_properties import METADATA, read_metadata, short_type, to_record
from load_docs import clean_inline, yaml_to_properties

SECTIONS = read_jsonl(SECTIONS_FILE)


def test_macros_become_words():
    text = "Use javadoc:org.a.Value[format=annotation] and configprop:server.port[] or xref:x.adoc#b[this]."
    assert clean_inline(text, {}) == "Use @Value and `server.port` or this."


def test_yaml_gives_dotted_names():
    assert yaml_to_properties("server:\n  port: 8080") == "server.port=8080"
    assert yaml_to_properties("a:\n  b: [x, y]") == "a.b[0]=x\na.b[1]=y"


def test_no_macros_left_in_docs():
    for s in SECTIONS:
        prose = re.sub(r"```.*?```", "", s["text"], flags=re.S)
        assert not re.search(r"(javadoc|xref|configprop|include-code):\S+\[", prose), s["url"]


def test_links_are_unique():
    urls = [s["url"] for s in SECTIONS]
    assert len(urls) == len(set(urls))


def test_chunks_lose_nothing_and_respect_limit():
    for s in SECTIONS:
        chunks = chunk_section(s, 350)
        body = " ".join(c["text"][len(s["title"]):] for c in chunks)
        assert set(s["text"].split()) <= set(body.split()), s["url"]
        for c in chunks:
            size = count_tokens(c["text"][len(s["title"]):])
            longest_line = max(count_tokens(x) for x in c["text"].split("\n"))
            assert size <= 350 + 6 or longest_line > 350, (s["url"], size)


def test_property_record():
    jar = io.BytesIO()
    with zipfile.ZipFile(jar, "w") as z:
        z.writestr(METADATA, json.dumps({"properties": [
            {"name": "server.port", "type": "java.lang.Integer", "description": "Server HTTP port.", "defaultValue": 8080}]}))
    text = to_record(read_metadata(jar.getvalue())[0])["text"]
    assert "`server.port`" in text and "`8080`" in text and "Integer" in text
    assert short_type("java.util.Set<java.lang.String>") == "Set<String>"
