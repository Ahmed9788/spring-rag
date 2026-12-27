"""Used by the evaluation scripts."""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import numpy as np

import gemini
from config import UserError

gemini.CACHE = ROOT / "data/gemini_cache.jsonl"
lines = []


def say(text=""):
    print(text, flush=True)
    lines.append(str(text))


def read_csv(name):
    with open(ROOT / "questions" / name, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def difference(a, b, name):
    """Is a better than b? 95% interval from resampling the questions."""
    d = np.array(a, dtype=float) - np.array(b, dtype=float)
    means = d[np.random.default_rng(0).integers(0, len(d), (10000, len(d)))].mean(1)
    low, high = np.percentile(means, [2.5, 97.5])
    say(f"{name}: {d.mean():+.3f}  (95% interval {low:+.3f} to {high:+.3f})")
    return d.mean(), low, high


def run(main, report):
    """Runs one script and always saves its report. If the free limit ends, the next run continues."""
    try:
        main()
        say(f"\nSpent about ${gemini.usage['dollars']:.2f} on the paid plan ({gemini.usage['calls']} calls)\nRESULT: finished")
    except UserError as e:
        say(f"\nRESULT: STOPPED: {e}\nNothing is lost: run it again and it continues from here.")
        sys.exit(1)
    except Exception as e:
        say(f"\nRESULT: FAILED: {type(e).__name__}: {e}")
        raise
    finally:
        (ROOT / "results").mkdir(exist_ok=True)
        (ROOT / "results" / report).write_text("\n".join(lines), encoding="utf-8")


def save(name, rows):
    (ROOT / "results").mkdir(exist_ok=True)
    with open(ROOT / "results" / name, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    save_csv(name.replace(".jsonl", ".csv"), rows)


def save_csv(name, rows):
    """One line per row. {"adaptive": {"calls": 4}} becomes the column "adaptive calls"."""
    flat = [{(f"{k} {k2}" if isinstance(v, dict) else k): v2 for k, v in r.items()
             for k2, v2 in (v.items() if isinstance(v, dict) else [("", v)])} for r in rows]
    (ROOT / "results").mkdir(exist_ok=True)
    with open(ROOT / "results" / name, "w", encoding="utf-8-sig", newline="") as f:       # utf-8-sig: Excel shows it correctly
        w = csv.DictWriter(f, list(dict.fromkeys(k for r in flat for k in r)))
        w.writeheader()
        w.writerows(flat)
