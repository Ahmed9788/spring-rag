"""Step 2: get every Spring Boot configuration property (name, default, meaning).

The docs source does NOT contain the property tables (Spring generates them when
it builds the site), so we read them from the published Spring Boot jars.

Run:  python src/get_properties.py      (needs internet, downloads from Maven Central)
Out:  data/properties.jsonl
"""
import io
import json
import re
import zipfile
from urllib.error import HTTPError
from urllib.request import urlopen

from config import BOOT_VERSION, PROPERTIES_FILE, RAW, SITE

MAVEN = "https://repo1.maven.org/maven2/org/springframework/boot"
METADATA = "META-INF/spring-configuration-metadata.json"


def module_names():
    """All spring-boot-* modules listed in Spring Boot's own dependency list."""
    saved = RAW / f"jars-{BOOT_VERSION}" / "dependencies.pom"
    if not saved.exists():
        saved.write_bytes(urlopen(f"{MAVEN}/spring-boot-dependencies/{BOOT_VERSION}/"
                                  f"spring-boot-dependencies-{BOOT_VERSION}.pom", timeout=60).read())
    pom = saved.read_text(encoding="utf-8")
    names = set(re.findall(r"<artifactId>(spring-boot[\w-]*)</artifactId>", pom))
    return sorted(n for n in names if "starter" not in n)


def read_metadata(jar_bytes):
    with zipfile.ZipFile(io.BytesIO(jar_bytes)) as z:
        if METADATA not in z.namelist():
            return []
        return json.loads(z.read(METADATA)).get("properties", [])


def short_type(name):
    """java.util.Set<java.lang.String> -> Set<String>"""
    return re.sub(r"(?:\w+\.)+", "", name).replace("$", ".")


def to_record(p):
    """One property -> one small text that search can find and the LLM can read."""
    name = p["name"]
    default = p.get("defaultValue")
    if isinstance(default, bool):
        default = str(default).lower()
    elif isinstance(default, list):
        default = ", ".join(map(str, default))
    text = [f"Property: `{name}`",
            f"Description: {p.get('description', 'no description')}",
            f"Default value: {'not set' if default is None else f'`{default}`'}",
            f"Type: {short_type(p.get('type', 'unknown'))}"]
    old = p.get("deprecation")
    if old or p.get("deprecated"):
        old = old or {}
        text.append("Deprecated." + (f" Use `{old['replacement']}` instead." if old.get("replacement") else "")
                    + (f" Reason: {old['reason']}" if old.get("reason") else ""))
    return {"id": f"property.{name}", "page": "appendix/application-properties",
            "url": f"{SITE}/appendix/application-properties/index.html#application-properties",
            "title": f"Common Application Properties > {name}", "text": "\n".join(text)}


def main():
    jars = RAW / f"jars-{BOOT_VERSION}"
    jars.mkdir(parents=True, exist_ok=True)
    records = {}
    for module in module_names():
        jar = jars / f"{module}.jar"
        if not jar.exists():
            try:
                jar.write_bytes(urlopen(f"{MAVEN}/{module}/{BOOT_VERSION}/{module}-{BOOT_VERSION}.jar", timeout=60).read())
            except HTTPError as e:
                print(f"  {module}: skipped (HTTP {e.code})")
                continue
        props = read_metadata(jar.read_bytes())
        for p in props:
            records.setdefault(p["name"], to_record(p))
        print(f"  {module}: {len(props)}")
    with open(PROPERTIES_FILE, "w", encoding="utf-8", newline="\n") as f:
        for name in sorted(records):
            f.write(json.dumps(records[name], ensure_ascii=False) + "\n")
    print(f"{len(records)} properties saved")


if __name__ == "__main__":
    main()
