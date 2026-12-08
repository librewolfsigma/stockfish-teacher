# Opening data (bundled)

Files `a.tsv`..`e.tsv` come from the Lichess `chess-openings` repository
(https://github.com/lichess-org/chess-openings), licensed **CC0 1.0
(public domain)** — no attribution required by the license; this note
records the provenance anyway.  Downloaded 2026-12-08, ~3.87k named
lines, columns: eco, name, pgn (numbered SAN).

`teacher/openings.py` converts each line to a cleaned SAN prefix and
matches games longest-prefix-first; the built-in BOOK tuple in the same
module remains the fallback when these files are absent.
