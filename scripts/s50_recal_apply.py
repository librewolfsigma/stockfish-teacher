"""S50 plan task 4: print the recal JSON's honest rates and the exact
KIND_AGREEMENT pairs to apply (constants from the JSON ONLY — nothing
carried over from the mispaired S49b audit).  Read-only printer; the
application is an Edit to teacher/confidence.py."""
import json
import sys

FLOOR = 80.0

path = sys.argv[1] if len(sys.argv) > 1 else "/tmp/s50_recal.json"
with open(path) as fh:
    data = json.load(fh)
per = data.get("per_kind", data)
print(f"oracle_depth={data.get('oracle_depth')} source={data.get('source')}")

total_a = total_d = 0
print(f"\n{'kind':<14}{'agreed':>7}{'disagree':>9}{'reported':>9}"
      f"{'error':>7}{'rate%':>8}  verdict")
for kind, v in sorted(per.items()):
    agreed, disagreed = v.get("agreed", 0), v.get("disagreed", 0)
    reported, error = v.get("reported", 0), v.get("error", 0)
    denom = agreed + disagreed
    rate = 100.0 * agreed / denom if denom else None
    verdict = ("UNMEASURED -> no constant" if not denom
               else "ABOVE floor" if rate >= FLOOR else "BELOW floor")
    print(f"{kind:<14}{agreed:>7}{disagreed:>9}{reported:>9}{error:>7}"
          f"{'' if rate is None else f'{rate:>8.1f}'}  {verdict}")
    if denom:
        total_a += agreed
        total_d += disagreed
        print(f"      pair -> \"{kind}\": ({agreed}, {denom}),")
if total_a + total_d:
    pooled = 100.0 * total_a / (total_a + total_d)
    print(f"\npooled over measured kinds: {total_a}/{total_a + total_d}"
          f" = {pooled:.1f}%  ({'ABOVE' if pooled >= FLOOR else 'BELOW'}"
          f" the {FLOOR:.0f}% floor)")
