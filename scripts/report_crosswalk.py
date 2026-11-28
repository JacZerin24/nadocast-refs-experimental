import json
from pathlib import Path
from collections import Counter

report = json.loads(Path("sample/crosswalk.json").read_text())
for product, rows in report.items():
    counts = Counter(row["status"] for row in rows)
    print(product, len(rows), dict(counts))
    for row in rows:
        print(row["href"], row["status"], " | ".join(row["refs_candidates"]))
