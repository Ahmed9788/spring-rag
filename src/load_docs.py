"""Step 1: download the Spring Boot and Spring Framework docs and turn them into clean sections.

Run:  python src/load_docs.py
Out:  data/sections.jsonl   (one line = one section of one page)
"""
import io
import json
import re
import zipfile
from collections import Counter
from urllib.request import urlopen

import yaml

from config import BOOT_VERSION, RAW, SECTIONS_FILE, SITE

ZIP_URL = f"https://codeload.github.com/spring-projects/spring-boot/zip/refs/tags/v{BOOT_VERSION}"
stats = Counter()          # counts what we could not resolve, printed at the end


# ---------- 1) Download (only the documentation folder is kept) ----------
def download():
    folder = RAW / f"docs-{BOOT_VERSION}"
    done = folder / "done.txt"
    if done.exists():
        return folder
    print("Downloading", ZIP_URL)
    data = urlopen(ZIP_URL, timeout=120).read()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in z.namelist():
            # Short folder names, because Windows refuses paths longer than 260 letters
            if "/documentation/" in name and name.endswith(".adoc"):
                short = name.split("/documentation/")[1].replace("/src/docs/antora/modules/", "/")
            elif "/src/main/java/org/springframework/boot/docs/" in name and name.endswith(".java"):
                short = "java/" + name.split("/org/springframework/boot/docs/")[1]
            else:
                continue
            target = folder / short
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(name))
    done.write_text("ok")
    return folder


# ---------- 2) Inline clean-up: AsciiDoc macros -> plain words ----------
def javadoc(m):
    target, label = m.group(1), m.group(2)
    if label and not label.startswith("format="):
        return label
    target = target.split("/")[-1]                      # drop a "{url}/" prefix
    cls, _, member = target.partition("#")
    name = cls.split(".")[-1].replace("$", ".")
    if "format=annotation" in label:
        name = "@" + name
    if member:
        name += "." + member.split("(")[0].replace("-", " ")
    return name


def configprop(m):
    name, label = m.group(1), m.group(2)
    if "format=envvar" in label:
        return "`" + name.upper().replace(".", "_").replace("-", "") + "`"
    return "`" + name + "`"


def clean_inline(text, titles):
    def xref(m):
        target, label = m.group(1), m.group(2)
        if label:
            return label
        title = titles.get(target.split("#")[-1])
        if title is None:
            stats["xref without title"] += 1
        return title or ""

    text = text.replace("{version-spring-boot}", BOOT_VERSION)
    text = re.sub(r"javadoc:([^\s\[]+)\[([^\]]*)\]", javadoc, text)
    text = re.sub(r"configprop:([^\s\[]+)\[([^\]]*)\]", configprop, text)
    text = re.sub(r"xref:([^\s\[]+)\[([^\]]*)\]", xref, text)
    text = re.sub(r"(?:https?://|\{(?:url|code)[^}]*\})[^\s\[]*\[([^\]]*)\]", r"\1", text)  # links
    text = re.sub(r"`\+(.+?)\+`", r"`\1`", text)         # `+text+` -> `text`
    text = text.replace("\\{", "{").replace("{asterisk}", "*")
    text = re.sub(r"\^(?=\s|$|[.,)])", "", text)
    return text


# ---------- 3) Includes and conditions ----------
def read_page(path, module_dir, modules_dir):
    """Read an .adoc file and paste its include:: files inside it."""
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"include::(?:([\w-]+):)?partial\$(.+?)\[", line)
        if m:
            base = modules_dir / m.group(1) if m.group(1) else module_dir
            part = base / "partials" / m.group(2)
            if part.exists():
                out += read_page(part, module_dir, modules_dir)
            else:
                stats["generated include skipped"] += 1  # created by Spring's own build
        elif line.startswith("include::"):
            stats["other include skipped"] += 1
        else:
            out.append(line)
    return out


def keep_condition(line):
    """We document a normal open-source release, not a snapshot or commercial build."""
    m = re.match(r'ifeval::\["\{([\w-]+)\}" (==|!=) "([\w-]+)"\]', line)
    if not m:
        return True
    value = {"artifact-release-type": "release", "build-type": "opensource",
             "build-and-artifact-release-type": "opensource-release"}[m.group(1)]
    return (value == m.group(3)) == (m.group(2) == "==")


# ---------- 4) Code blocks ----------
def yaml_to_properties(block):
    """server:            server.port=8080
         port: 8080  ->
    Needed because users search for the dotted name, but the docs source only has YAML."""
    lines = []

    def walk(prefix, value):
        if isinstance(value, dict):
            for k, v in value.items():
                k = str(k)
                sep = "" if not prefix or k.startswith("[") else "."
                walk(prefix + sep + k, v)
        elif isinstance(value, list):
            for i, v in enumerate(value):
                walk(f"{prefix}[{i}]", v)
        else:
            lines.append(f"{prefix}={'' if value is None else value}")

    try:
        for doc in yaml.load_all(block, Loader=yaml.BaseLoader):
            walk("", doc)
    except yaml.YAMLError:
        stats["yaml not converted"] += 1
        return ""
    return "\n".join(lines)


def load_java_examples(folder):
    files = {}
    for f in (folder / "java").rglob("*.java"):
        files[f.relative_to(folder / "java").as_posix()[:-5].lower()] = f
    return files


def java_example(name, section_id, java_files):
    """include-code::MyBean[] in section a.b-c lives in docs/a/bc/MyBean.java"""
    path = section_id.replace("-", "").replace(".", "/")
    f = java_files.get(f"{path}/{name}".lower())
    if f is None:
        stats["java example not found"] += 1
        return ""
    code = f.read_text(encoding="utf-8")
    code = re.sub(r"^/\*.*?\*/\s*", "", code, flags=re.S)                 # licence header
    code = re.sub(r"^(package|import) .*\n", "", code, flags=re.M)
    code = re.sub(r"^\s*// (@fold|@chomp|tag::|end::).*\n", "", code, flags=re.M)
    return re.sub(r"\n{3,}", "\n\n", code).strip()


# ---------- 5) Page -> sections ----------
def split_page(lines, page, url, titles, java_files):
    sections, path, body = [], [], []
    anchor, section_id, style = None, None, ""
    fence, code, keep = None, [], [True]

    def close():
        text = re.sub(r"\n{3,}", "\n\n", "\n".join(body)).strip()
        if path and text:
            sections.append({"id": section_id, "page": page, "url": f"{url}#{section_id}",
                             "title": " > ".join(path), "text": text})
        body.clear()

    for line in lines:
        if fence:                                           # inside a code block
            if line.strip() == fence:
                block = "\n".join(code)
                body.append("```\n" + block.replace("{version-spring-boot}", BOOT_VERSION) + "\n```")
                if style.startswith("[configprops"):
                    props = yaml_to_properties(block)
                    if props:
                        body.append("```\n" + props + "\n```")
                fence, code, style = None, [], ""
            else:
                code.append(line)
            continue
        if line.startswith("ifeval::"):
            keep.append(keep_condition(line)); continue
        if line.startswith("endif::"):
            keep.pop(); continue
        if not all(keep):
            continue
        if line.strip() in ("----", "...."):
            fence = line.strip(); continue

        m = re.match(r"\[\[([\w.\-]+)\]\]$", line)
        if m:
            anchor = m.group(1); continue
        m = re.match(r"(={1,6}) (\S.*)$", line)
        if m:                                               # a new heading
            close()
            level = len(m.group(1))
            path = path[:level - 1] + [clean_inline(m.group(2), titles)]
            section_id = anchor or re.sub(r"\W+", "-", m.group(2).lower())
            anchor, style = None, ""
            continue
        m = re.match(r"include-code::([\w/.$-]+)\[", line)
        if m:
            code_text = java_example(m.group(1), section_id, java_files)
            if code_text:
                body.append("```java\n" + code_text + "\n```")
            continue
        if re.match(r"\[.*\]$", line):                      # block attributes
            style = line; continue
        if line.startswith("//") or re.match(r"(={4,}|\*{4,}|--|\|===|:[\w-]+:.*)$", line.strip()):
            continue                                        # comments and block borders
        if line.strip() == "+":
            continue
        line = re.sub(r"^\.(?=[A-Z])", "", line)            # block title ".Title"
        line = re.sub(r"^[*.]+ ", "- ", line)               # list item
        line = re.sub(r"^\|\s*", "| ", line)                # table cell
        body.append(clean_inline(line, titles).rstrip())
    close()
    return sections


def main():
    docs = download()
    pages = []
    for modules_dir in sorted(docs.glob("spring-boot*")):
        for module_dir in sorted(p for p in modules_dir.iterdir() if p.is_dir()):
            root = module_dir / "pages"
            for f in sorted(root.rglob("*.adoc")):
                rel = f.relative_to(root).as_posix()[:-5]
                page = rel if module_dir.name == "ROOT" else f"{module_dir.name}/{rel}"
                pages.append((page, read_page(f, module_dir, modules_dir)))

    titles = {}                                             # anchor -> heading text, for xref
    for page, lines in pages:
        for a, b in zip(lines, lines[1:]):
            m, h = re.match(r"\[\[([\w.\-]+)\]\]$", a), re.match(r"={1,6} (.+)$", b)
            if m and h:
                titles[m.group(1)] = clean_inline(h.group(1), {})

    java_files = load_java_examples(docs)
    sections = []
    for page, lines in pages:
        sections += split_page(lines, page, f"{SITE}/{page}.html", titles, java_files)

    print(f"Spring Boot: {len(pages)} pages -> {len(sections)} sections")
    import load_framework
    framework = load_framework.load()
    count = len({s["page"] for s in framework})
    print(f"Spring Framework: {count} pages -> {len(framework)} sections")
    sections += framework

    SECTIONS_FILE.parent.mkdir(exist_ok=True)
    with open(SECTIONS_FILE, "w", encoding="utf-8", newline="\n") as f:
        for s in sections:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    words = sum(len(s["text"].split()) for s in sections)
    print(f"{len(sections)} sections, {words} words")
    for k, v in stats.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    main()
