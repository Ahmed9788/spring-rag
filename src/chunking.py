"""Step 3: cut the sections into chunks.

Rules:
  1. A chunk never mixes two sections, so every chunk has one exact link to cite.
  2. A chunk is made of whole blocks (paragraph or code example).
     A block is cut only if it is bigger than the limit by itself.
  3. The section title is written at the top of every chunk.

Run:  python src/chunking.py
Out:  data/chunks.jsonl
"""
import json
import re

from config import CHUNKS_FILE, PROPERTIES_FILE, SECTIONS_FILE

MAX_TOKENS = 350        # first value only: we will test 200 / 350 / 500 on the question set


def count_tokens(text):
    """Quick estimate: words and symbols (code has many symbols)."""
    return len(re.findall(r"\w+|[^\w\s]", text))


def split_blocks(text):
    """Split into paragraphs, but keep every ``` code block in one piece."""
    blocks = []
    for part in re.split(r"(```.*?```)", text, flags=re.S):
        if part.startswith("```"):
            blocks.append(part)
        else:
            blocks += [p.strip() for p in part.split("\n\n") if p.strip()]
    return blocks


def cut_big_block(block, limit):
    """Cut one very big block at line ends."""
    is_code = block.startswith("```")
    lines = block.split("\n")
    if is_code:
        first, lines = lines[0], lines[1:-1]
    parts, current = [], []
    for line in lines:
        if current and count_tokens("\n".join(current + [line])) > limit:
            parts.append(current)
            current = []
        current.append(line)
    parts.append(current)
    if is_code:
        return ["\n".join([first] + p + ["```"]) for p in parts]
    return ["\n".join(p) for p in parts]


def chunk_section(section, max_tokens=MAX_TOKENS):
    blocks = []
    for b in split_blocks(section["text"]):
        blocks += cut_big_block(b, max_tokens) if count_tokens(b) > max_tokens else [b]
    groups, current = [], []
    for b in blocks:
        if current and count_tokens("\n\n".join(current + [b])) > max_tokens:
            groups.append(current)
            current = []
        current.append(b)
    if current:
        groups.append(current)
    return [{"chunk_id": f"{section['page']}#{section['id']}/{i}", "section_id": section["id"],
             "url": section["url"], "title": section["title"],
             "text": section["title"] + "\n\n" + "\n\n".join(g)} for i, g in enumerate(groups)]


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def main():
    sections = read_jsonl(SECTIONS_FILE)
    if PROPERTIES_FILE.exists():
        sections += read_jsonl(PROPERTIES_FILE)
    else:
        print("WARNING: properties.jsonl is missing, run get_properties.py first")
    chunks = [c for s in sections for c in chunk_section(s)]
    with open(CHUNKS_FILE, "w", encoding="utf-8", newline="\n") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    sizes = sorted(count_tokens(c["text"]) for c in chunks)
    print(f"{len(sections)} sections -> {len(chunks)} chunks")
    print(f"tokens per chunk: median {sizes[len(sizes)//2]}, max {sizes[-1]}")


if __name__ == "__main__":
    main()
