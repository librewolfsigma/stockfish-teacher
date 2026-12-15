# Release notes — stockfish-teacher 0.2.0

## What this release is

The verification round: the claim verifier now re-derives every Fact kind
completely, an independent meta-test proves each kind carries its full
kit (template, checker, adversarial case, Black mirror), and six new
structure detectors explain what a single move does to trades, pawn
structure, pins and piece placement.  Plus the release machinery.

## Highlights

- **Full claim re-derivation**: no "partial" facts — mobility and
  king-activity numbers are re-derived from the stored pre-move FEN.
- **Engine-as-oracle audit** (nightly): 200 sampled facts checked against
  Stockfish at depth 12 with stated tolerances; disagreements triaged as
  detector bugs (fixed test-first) or documented engine-horizon cases.
- **Registry meta-test**: adding a Fact kind without its full kit fails CI.
- **Six structure detectors** (S3): trade quality with bishop-pair state,
  pawn-structure damage, absolute-pin changes, rook on the seventh,
  doubled rooks, long-diagonal bishop — each with >=2 positive and >=2
  negative tests, an adversarial case and a Black mirror.
- **Coverage benchmark** (nightly): real Lichess games (CC0), label
  distribution, generic-fallback rate, verified-cause fraction.
- **Release machinery**: tag -> draft release with sdist+wheel (twine
  checked), dependabot, user guide, architecture doc, known limits.

## Known limitations

See docs/KNOWN_LIMITS.md (engine-dependent labels, teaching-tier split,
attack-based mobility, single-move scope of structure facts, Maia on
Windows untested, python-chess 2.0 migration pending).
