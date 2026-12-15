#!/usr/bin/env python3
"""S2.3: cluster the generic-fallback weak moves dumped by
benchmark_coverage.py and print the top clusters with example FENs —
this drives which extra S3 detectors are worth building."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

path = sys.argv[1] if len(sys.argv) > 1 else ".teacher-state/bench/fb_before.json"
data = json.loads(Path(path).read_text())
counts = Counter(f["cluster"] for f in data)
print(f"fallback weak moves: {len(data)}\n")
print(f"{'cluster':<20} {'count':>6} {'share':>7}")
for name, n in counts.most_common():
    print(f"{name:<20} {n:>6} {100.0 * n / len(data):>6.0f}%")
print("\ntop clusters with 3 example FENs each:")
shown = 0
for name, n in counts.most_common():
    examples = [f["fen"] for f in data if f["cluster"] == name][:3]
    print(f"\n{name} ({n}):")
    for e in examples:
        print(f"  {e}")
    shown += 1
    if shown >= 5:
        break
