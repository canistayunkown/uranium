"""Report per-variant geometric means for complete validated runs."""
import json
import sys
from pathlib import Path
from statistics import geometric_mean, median


def report(path):
    doc = json.loads(path.read_text(encoding="utf8"))
    count = 8 if "skips" in doc else 200
    cases = doc["cases"]
    warmups = doc["warmups"]
    measured = 1 if doc["quick"] else 7
    if len(cases) != count or warmups != 2:
        raise ValueError("Incomplete workload")
    variants = set(next(iter(cases.values()))["medians"])
    samples = {name: [] for name in variants}
    for key, case in cases.items():
        rows = case["rounds"]
        if len(rows) != warmups + measured or any(set(r) != variants for r in rows):
            raise ValueError("Missing measurements for " + key)
        for name in variants:
            samples[name].append([median(row[name][i] for row in rows[warmups:]) for i in (0, 1)])
    print(path.name, count, "cases,", measured, "measured rounds per case")
    for name, reason in doc.get("skips", {}).items():
        print("Skipped", name, reason)
    print("Variant                  wall ms    kernel ms")
    for name, rows in sorted(samples.items()):
        values = [f"{geometric_mean(col):12.5f}" if min(col) > 0 else "  unresolved" for col in zip(*rows)]
        print(f"{name:20}", *values)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Supply suite.json or memory.json")
    for filename in sys.argv[1:]:
        report(Path(filename))
