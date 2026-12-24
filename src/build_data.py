"""Builds the data, runs the tests and checks the laptop.   python src/build_data.py
Everything printed is also saved in setup_report.txt"""
import platform
import subprocess
import sys

COMMANDS = [
    ("Python", [sys.executable, "--version"]),
    ("Docs", [sys.executable, "src/load_docs.py"]),
    ("Properties", [sys.executable, "src/get_properties.py"]),
    ("Chunks", [sys.executable, "src/chunking.py"]),
    ("Tests", [sys.executable, "-m", "pytest", "-q"]),
]

report = [f"System: {platform.platform()}"]
failed = []
for name, cmd in COMMANDS:
    print(f"--- {name} ...", flush=True)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        out, ok = (r.stdout + r.stderr).strip(), r.returncode == 0
    except FileNotFoundError:
        out, ok = "program not found", False
    if not ok:
        failed.append(name)
    print(out[-1500:])
    report.append(f"\n--- {name} [{'OK' if ok else 'FAILED'}]\n{out}")

report.append(f"\nFAILED: {', '.join(failed) if failed else 'nothing'}")
print(report[-1])
with open("setup_report.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(report))
sys.exit(1 if failed else 0)
