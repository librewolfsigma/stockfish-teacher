"""S49b plan Task 1 Step 2: print the recal JSON's per-kind tally and
the pooled rates vs the 80% floor (computed in code, never in the
head).  reported/error facts are NOT agreement evidence and stay out
of the denominator, matching the audit's own tally semantics."""
import json
import sys

FLOOR = 80.0

path = sys.argv[1] if len(sys.argv) > 1 else "/tmp/s49_recal.json"
with open(path) as fh:
    data = json.load(fh)
if "per_kind" in data:
    print(f"oracle_depth={data.get('oracle_depth')} source={data.get('source')}")
    data = data["per_kind"]

total_a = total_d = 0
print(f"{'kind':<14}{'agreed':>7}{'disagree':>9}{'reported':>9}"
      f"{'error':>7}{'rate%':>8}  verdict")
for kind, v in sorted(data.items()):
    agreed = v.get("agreed", 0)
    disagreed = v.get("disagreed", 0)
    reported = v.get("reported", 0)
    error = v.get("error", 0)
    denom = agreed + disagreed
    rate = 100.0 * agreed / denom if denom else None
    verdict = ("UNMEASURED (0 samples -> no constant)" if not denom
               else "ABOVE floor" if rate >= FLOOR else "BELOW floor")
    print(f"{kind:<14}{agreed:>7}{disagreed:>9}{reported:>9}{error:>7}"
          f"{'' if rate is None else f'{rate:>8.1f}'}  {verdict}")
    if denom:
        total_a += agreed
        total_d += disagreed
if total_a + total_d:
    pooled = 100.0 * total_a / (total_a + total_d)
    print(f"\npooled over measured kinds: {total_a}/{total_a + total_d}"
          f" = {pooled:.1f}%  ({'ABOVE' if pooled >= FLOOR else 'BELOW'}"
          f" the {FLOOR:.0f}% floor)")
