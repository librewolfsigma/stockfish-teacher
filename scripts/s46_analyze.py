#!/usr/bin/env python3
"""S46: parse the oracle-audit log's disagreement lines and bucket the
hanging (and fork) failures by their detail pattern, printing FENs for
eyeballing.  The audit prints, per disagreement:

    i/N hanging disagreed
        detail: <text> | fen_after <fen>
"""
from __future__ import annotations

import collections
import re
import sys

LOG = sys.argv[1] if len(sys.argv) > 1 else "/tmp/s46_audit.log"

line_re = re.compile(r"^\s*\d+/\d+ (\w+) disagreed")
detail_re = re.compile(r"detail: (.*?) \| fen_after (\S+)")
after_re = re.compile(r"fen_after (\S+)")

per_kind: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
current: tuple[str, str] | None = None  # (kind, detail)

with open(LOG, encoding="utf-8") as fh:
    for line in fh:
        m = line_re.match(line)
        if m:
            current = (m.group(1), "")
            continue
        if current:
            d = detail_re.search(line)
            if d:
                per_kind[current[0]].append((d.group(1), d.group(2)))
                current = None

total = 0
for kind, rows in sorted(per_kind.items(), key=lambda kv: -len(kv[1])):
    total += len(rows)
    print(f"\n=== {kind}: {len(rows)} disagreement(s)")
    buckets: dict[str, list[str]] = collections.defaultdict(list)
    for detail, fen in rows:
        # bucket by the detail's leading pattern (strip the numbers)
        key = re.sub(r"\d+", "#", detail.split("|")[0].strip())[:70]
        buckets[key].append(fen)
    for key, fens in sorted(buckets.items(), key=lambda kv: -len(kv[1])):
        print(f"  {len(fens)}x  {key}")
        for fen in fens[:3]:
            print(f"        {fen}")
print(f"\ntotal disagreements parsed: {total}")
