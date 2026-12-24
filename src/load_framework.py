"""The Spring Framework reference docs -> clean sections. Used by load_docs.py.

Same format as the Spring Boot docs, with some differences: every example exists in Java and in
Kotlin (we keep Java), and links are written as <<anchor,text>>.
"""
import io
import re
import textwrap
import zipfile
from urllib.request import urlopen

from config import FRAMEWORK_SITE, FRAMEWORK_VERSION, RAW

ZIP_URL = f"https://codeload.github.com/spring-projects/spring-framework/zip/refs/tags/v{FRAMEWORK_VERSION}"
SKIP = ("languages", "appendix", "index", "page-layout")        # Kotlin, Groovy and pages without content


def download():
    folder = RAW / f"framework-{FRAMEWORK_VERSION}"
    done = folder / "done.txt"
    if done.exists():
        return folder
    print("Downloading", ZIP_URL)
    data = urlopen(ZIP_URL, timeout=300).read()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in z.namelist():
            if "/framework-docs/modules/ROOT/" in name and name.endswith(".adoc"):
                short = name.split("/framework-docs/modules/ROOT/")[1]
            elif "/framework-docs/src/main/java/org/springframework/docs/" in name and name.endswith(".java"):
                short = "java/" + name.split("/org/springframework/docs/")[1]
            else:
                continue
            target = folder / short
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(name))
    done.write_text("ok")
    return folder


def clean(text, titles):
    title = lambda anchor: titles.get(anchor.split("#")[-1], "")
    text = re.sub(r"<<([^,>]+),([^>]+)>>", r"\2", text)
    text = re.sub(r"<<([^>]+)>>", lambda m: title(m.group(1)), text)
    text = re.sub(r"xref:([^\s\[]+)\[([^\]]*)\]", lambda m: m.group(2) or title(m.group(1)), text)
    text = re.sub(r"(?:link:)?(?:https?://|\{[a-z][\w-]*\}/?)[^\s\[]*\[([^\]]*)\]", r"\1", text)
    text = re.sub(r"\{[A-Z]+\}[^\s\[]*\[([^\]]*)\]", r"\1", text)
    text = re.sub(r"^\[\.small\]#.*?#$", "", text, flags=re.M)        # "See equivalent in the ... stack"
    text = re.sub(r"(?:pass:\w*|footnote:\w*)\[(.*?)\]", r"\1", text)
    text = re.sub(r"`\+(.+?)\+`", r"`\1`", text)
    return text.replace("{asterisk}", "*").replace("\\{", "{").replace("^]", "]").replace("+++", "")


def clean_code(lines):
    code = textwrap.dedent("\n".join(lines).expandtabs(4))
    return re.sub(r"[ \t]*(?://|#|<!--)?[ \t]*<\d+>(?:[ \t]*-->)?[ \t]*$", "", code, flags=re.M).strip("\n")


def java_file(name, page, anchor, files, tag):
    """include-code::./MyBean[] on page core/a-b is in java/core/ab/<anchor>/MyBean.java"""
    start = page.replace("-", "") + "/"
    if "../" in name:                                       # a file of a neighbour section
        start, name = "", name.split("../")[-1]
    found = [f for f in files if f.startswith(start) and f.endswith(f"/{name}.java")]
    if len(found) > 1 and anchor:
        found = [f for f in found if f"/{anchor.replace('-', '')}/" in "/" + f] or found
    if not found:
        return ""
    code = files[found[0]].read_text(encoding="utf-8")
    part = re.search(rf"// tag::{tag}\[\]\n(.*?)// end::{tag}\[\]", code, re.S)
    code = part.group(1) if part else re.sub(r"^/\*.*?\*/\s*|^(package|import) .*\n", "", code, flags=re.S | re.M)
    return clean_code([x for x in code.split("\n") if not re.match(r"\s*// (tag|end)::", x)])


def split_page(lines, page, titles, files):
    sections, path, body = [], [], []
    anchor, section_id, language = None, None, ""
    fence, code, tab = None, [], ""

    def close():
        # once more over whole paragraphs, because some links continue on the next line
        parts = re.split(r"(```.*?```)", "\n".join(body), flags=re.S)
        text = "".join(p if p.startswith("```") else clean(p, titles) for p in parts)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        if path and text:
            link = f"{FRAMEWORK_SITE}/{page}.html" + (f"#{section_id}" if section_id else "")
            sections.append({"id": f"framework/{page}#{section_id or ''}", "page": f"framework/{page}", "url": link,
                             "title": "Spring Framework: " + " > ".join(path), "text": text})
        body.clear()

    for line in lines:
        if fence:
            if line.strip() == fence:
                if tab != "Kotlin" and language != "kotlin" and code:
                    body.append("```\n" + clean_code(code) + "\n```")
                fence, code, language = None, [], ""
            else:
                code.append(line)
            continue
        if line.strip() in ("----", "...."):
            fence = line.strip(); continue
        if re.match(r"={4,}$", line.strip()):               # end or start of tabs and boxes
            tab = ""; continue
        m = re.match(r"(Java|Kotlin|Groovy|XML|Xml|Properties)::$", line.strip())
        if m:
            tab = m.group(1); continue
        m = re.match(r"\[\[([^\],]+)[^\]]*\]\]$", line)
        if m:
            anchor = m.group(1); continue
        m = re.match(r"(={1,6}) (\S.*)$", line)
        if m:
            close()
            path = path[:len(m.group(1)) - 1] + [clean(m.group(2), titles)]
            section_id, anchor, tab = anchor, None, ""
            if section_id is None and len(m.group(1)) > 1:
                section_id = re.sub(r"\W+", "-", m.group(2).lower()).strip("-")
            continue
        m = re.match(r"include-code::(?:\./)?([\w./]+)\[(?:tag=([\w-]+))?", line)
        if m:
            text = java_file(m.group(1), page, section_id, files, m.group(2) or "snippet")
            if text:
                body.append("```java\n" + text + "\n```")
            continue
        m = re.match(r"\[source,\s*(\w+)", line)
        if m:
            language = m.group(1); continue
        if re.match(r"\[.*\]$", line) or tab == "Kotlin":
            continue
        if line.startswith(("//", "image::", "include::")) or re.match(r"(\*{4,}|--|\|===|:[\w-]+:.*|\+)$", line.strip()):
            continue
        line = re.sub(r"^\.(?=[A-Z])", "", line)
        line = re.sub(r"^(?:[*.]+|<\d+>) ", "- ", line)
        line = re.sub(r"^\|\s*", "| ", line)
        body.append(clean(line, titles).rstrip())
    close()
    return sections


def load():
    folder = download()
    root = folder / "pages"
    pages = []
    for f in sorted(root.rglob("*.adoc")):
        page = f.relative_to(root).as_posix()[:-5]
        if page.split("/")[0] in SKIP or page.endswith("kotlin"):
            continue
        lines = []
        for line in f.read_text(encoding="utf-8").splitlines():
            m = re.match(r"include::partial\$(.+?)\[(?:leveloffset=\+(\d))?", line)
            part = folder / "partials" / m.group(1) if m else None
            if part and part.exists():
                more = "=" * int(m.group(2) or 0)
                lines += [more + x if re.match(r"={1,5} \S", x) else x for x in part.read_text(encoding="utf-8").splitlines()]
            else:
                lines.append(line)
        pages.append((page, lines))

    titles = {}
    for page, lines in pages:
        for a, b in zip(lines, lines[1:]):
            m, h = re.match(r"\[\[([^\],]+)", a), re.match(r"={1,6} (.+)$", b)
            if m and h:
                titles[m.group(1)] = clean(h.group(1), {})
    files = {p.relative_to(folder / "java").as_posix(): p for p in (folder / "java").rglob("*.java")}
    return [s for page, lines in pages for s in split_page(lines, page, titles, files)]
