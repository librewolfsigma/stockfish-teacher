#!/usr/bin/env python3
"""v0.9.0 release prep: fold the 60-game confidence rates into the
docs, date the CHANGELOG, add the gate-closure fixes, bump the
single-source version and its packaging pin, and fix a doubled
heading typo in TAXONOMY.md left by a sed patch."""
from pathlib import Path

R = Path("/home/z/my-project")


def patch(rel: str, old: str, new: str) -> None:
    p = R / rel
    t = p.read_text()
    if new in t:
        print(f"already patched {rel}")
        return
    assert old in t, f"{rel}: target not found: {old[:70]!r}"
    assert t.count(old) == 1, f"{rel}: target not unique"
    p.write_text(t.replace(old, new))
    print(f"patched {rel}")


# 1) TAXONOMY.md — both corpus measurements + the heading typo
patch("docs/TAXONOMY.md",
      "## ## The sacrifice instrument",
      "## The sacrifice instrument")
patch("docs/TAXONOMY.md",
      """Measured on the 10-game / 718-ply real corpus slice: brilliant
0.4% (3), great 3.9%, forced 5.9%, miss 0.7%, tricky 0.3%,
book capped at ply 6 -- the rare badges stay rare.""",
      """Measured on the real corpus twice: the W8.1 10-game slice (718
plies) read brilliant 0.4% (3), great 3.9%, forced 5.9%, miss 0.7%,
tricky 0.3%, book capped at ply 6; the release-confidence run (60
games, 4206 plies) held every rare badge -- brilliant 0.8% (~1 per
2 games), great 4.2%, forced 4.4%, miss 1.0%, tricky 0.7%, book
6.3% with the deepest named theory at ply 11.  The rare badges stay
rare at 6x the sample.""")

# 2) KNOWN_LIMITS.md — the 60-game confirmation
patch("docs/KNOWN_LIMITS.md",
      """badge rates on the 10-game slice: brilliant 0.4%, great 3.9%,
  forced 5.9%, miss 0.7%, tricky 0.3%.""",
      """badge rates on the 10-game slice: brilliant 0.4%, great 3.9%,
  forced 5.9%, miss 0.7%, tricky 0.3%; the 60-game
  release-confidence run held them (0.8% / 4.2% / 4.4% / 1.0% /
  0.7%).""")

# 3) CHANGELOG — date the release, fold in the 60-game rates, add
#    the W8.1 gate-closure fixes.  The heading is disambiguated by
#    its section body: a second "## [Unreleased]" at line ~407 is a
#    0.2.x-era historical marker kept verbatim (no-rewrite doctrine).
patch("CHANGELOG.md",
      "## [Unreleased]\n\n### Added\n- The chess.com Game Review taxonomy",
      "## [0.9.0] - 2026-12-18\n\n### Added\n- The chess.com Game Review taxonomy")
patch("CHANGELOG.md",
      """(forced 9.3% then
  22.8%, brilliant 2.2% then 7.2% of real corpus plies; final rates:
  brilliant 0.4%, great 3.9%, forced 5.9%)""",
      """(forced 9.3% then
  22.8%, brilliant 2.2% then 7.2% of real corpus plies; final rates
  on the 10-game slice: brilliant 0.4%, great 3.9%, forced 5.9%; the
  60-game release-confidence run held every rare badge: 0.8% / 4.2%
  / 4.4%)""")
patch("CHANGELOG.md",
      """- The review walk doubled the played SAN into the book lookup, so no
  book badge could ever fire (found by the sample-game run).""",
      """- The review walk doubled the played SAN into the book lookup, so no
  book badge could ever fire (found by the sample-game run).
- benchmark_calibration now re-checks every one of the twelve badges
  against gold time (its pre-W8 label filter silently skipped the
  new quiet labels), and fact_confidence skips the whole quiet
  family -- a badge that passes no judgement carries no
  fact-confidence claim.""")

# 4) the single-source version + its packaging pin
patch("teacher/__init__.py",
      '__version__ = "0.8.1"', '__version__ = "0.9.0"')
patch("tests/test_packaging.py",
      'assert teacher.__version__ == "0.8.1"',
      'assert teacher.__version__ == "0.9.0"')

print("v0.9.0 release prep complete")
