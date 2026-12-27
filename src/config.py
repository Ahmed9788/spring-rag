"""Settings used by all the scripts. Change them here only."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"                      # downloaded files (not in git)
SECTIONS_FILE = DATA / "sections.jsonl"      # output of load_docs.py
PROPERTIES_FILE = DATA / "properties.jsonl"  # output of get_properties.py
CHUNKS_FILE = DATA / "chunks.jsonl"          # output of chunking.py

BOOT_VERSION = "4.2.1"                  # fixed version, so results can be repeated
SITE = "https://docs.spring.io/spring-boot"
FRAMEWORK_VERSION = "7.1.1"             # the version that Spring Boot 4.2.1 uses
FRAMEWORK_SITE = "https://docs.spring.io/spring-framework/reference"


class UserError(Exception):
    """A problem that the user can understand and solve. Only the message is shown."""


def read_env():
    """The Gemini key is only in the file .env, which is never uploaded to GitHub."""
    file = ROOT / ".env"
    for line in file.read_text(encoding="utf-8-sig").splitlines() if file.exists() else []:
        name, sign, value = line.partition("=")
        if sign and not name.strip().startswith("#"):
            os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


read_env()
# "opencode" (DeepSeek) if there is an OpenCode key, otherwise "gemini". LLM_PROVIDER in .env decides it by hand
PROVIDER = os.environ.get("LLM_PROVIDER") or ("opencode" if os.environ.get("OPENCODE_API_KEY") else "gemini")
if PROVIDER == "opencode":
    LLM = os.environ.get("OPENCODE_MODEL", "deepseek-v4.1-flash-free")
else:
    LLM = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")    # the cheapest one that a new key can use
LOCAL_EMBEDDER = "nomic-ai/nomic-embed-text-v1.5-Q"     # runs on this computer, free
# US dollars for 1 million tokens (input, output), December 2026
PRICES = {"gemini-2.5-flash-lite": (0.10, 0.40), "gemini-3.1-flash-lite": (0.25, 1.50),
          "gemini-3.5-flash-lite": (0.30, 2.50),
          "deepseek-v4.1-flash": (0.12, 0.48), "deepseek-v4.1-flash-free": (0, 0)}
# OPENCODE_GO=1 uses the Go subscription and not the balance. Go is meant for coding agents: keep the app private
OPENCODE_GO = os.environ.get("OPENCODE_GO") == "1"
if OPENCODE_GO:
    PRICES["deepseek-v4.1-flash"] = (0.15, 0.60)
# The bigger model finds the right chunk more often (results/chunking_findings.md), but it needs the Go plan
EMBEDDER = os.environ.get("EMBEDDER", "qwen3-embedding-8b" if OPENCODE_GO else LOCAL_EMBEDDER)
# Who chooses the search strategy: "jev" (a small decision model in the Go plan) or "llm" (one call to the LLM above)
ROUTER = os.environ.get("ROUTER", "jev" if OPENCODE_GO else "llm")
JEV = "jev-1.16"
