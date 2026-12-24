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
LLM = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")    # the cheapest one that a new key can use
EMBEDDER = os.environ.get("EMBEDDER", "nomic-ai/nomic-embed-text-v1.5-Q")    # runs on this computer, free
# US dollars for 1 million tokens (input, output), December 2026
PRICES = {"gemini-2.5-flash-lite": (0.10, 0.40), "gemini-3.1-flash-lite": (0.25, 1.50),
          "gemini-3.5-flash-lite": (0.30, 2.50)}
