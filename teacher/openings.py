"""Opening detection from an ECO table.

No engine, no network: the first moves of a game are matched against the
BUNDLED Lichess chess-openings tables (teacher/data/openings/*.tsv, CC0
public domain, ~3.8k named lines) plus the small built-in fallback table
below (used when the data files are absent, e.g. a stripped install).
The longest matching prefix wins; the move right after it is the
deviation point ("left book at 3...Nf6").  Sequences that match no table
entry are reported as not detected rather than guessed at.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# (SAN moves of the prefix, ECO code, name) -- longest match wins.
# Only unambiguous, widely known sequences are listed on purpose: a
# wrong opening name is worse than none.
BOOK: tuple[tuple[str, str, str], ...] = (
    ("e4 e5", "C40", "Open Game"),
    ("e4 e5 Bc4", "C23", "Bishop's Opening"),
    ("e4 e5 f4", "C30", "King's Gambit"),
    ("e4 e5 f4 exf4", "C33", "King's Gambit Accepted"),
    ("e4 e5 Nf3 Nc6 Bc4", "C50", "Italian Game"),
    ("e4 e5 Nf3 Nc6 Bc4 Bc5 b4", "C51", "Evans Gambit"),
    ("e4 e5 Nf3 Nc6 Bc4 Nf6", "C55", "Two Knights Defense"),
    ("e4 e5 Nf3 Nc6 Bb5", "C60", "Ruy Lopez"),
    ("e4 e5 Nf3 Nc6 Nc3", "C46", "Three Knights Game"),
    ("e4 e5 Nf3 Nc6 Nc3 Nf6 Bb5", "C48", "Four Knights Game"),
    ("e4 e5 Nf3 Nc6 d4", "C44", "Scotch Game"),
    ("e4 e5 Nf3 Nf6", "C42", "Petrov's Defense"),
    ("e4 e5 Nc3", "C25", "Vienna Game"),
    ("e4 c5", "B20", "Sicilian Defense"),
    ("e4 c5 Nf3 d6", "B50", "Sicilian, 2...d6"),
    ("e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6", "B90", "Sicilian, Najdorf"),
    ("e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 g6", "B70", "Sicilian, Dragon"),
    ("e4 c5 Nf3 e6", "B40", "Sicilian, 2...e6"),
    ("e4 c5 Nf3 Nc6", "B30", "Sicilian, 2...Nc6"),
    ("e4 c5 c3", "B22", "Sicilian, Alapin"),
    ("e4 c5 d4 cxd4 c3", "B21", "Smith-Morra Gambit"),
    ("e4 e6", "C00", "French Defense"),
    ("e4 e6 d4 d5 e5", "C02", "French, Advance"),
    ("e4 e6 d4 d5 exd5", "C01", "French, Exchange"),
    ("e4 e6 d4 d5 Nc3 Bb4", "C15", "French, Winawer"),
    ("e4 e6 d4 d5 Nc3 Nf6", "C11", "French, Classical"),
    ("e4 c6", "B10", "Caro-Kann Defense"),
    ("e4 c6 d4 d5", "B12", "Caro-Kann, main line"),
    ("e4 d5", "B01", "Scandinavian Defense"),
    ("e4 Nf6", "B02", "Alekhine's Defense"),
    ("e4 d6", "B07", "Pirc Defense"),
    ("e4 g6", "B06", "Modern Defense"),
    ("d4", "A40", "Queen's Pawn Game"),
    ("d4 d5", "D00", "Closed Game"),
    ("d4 d5 c4", "D06", "Queen's Gambit"),
    ("d4 d5 c4 e6", "D30", "Queen's Gambit Declined"),
    ("d4 d5 c4 e6 Nc3 Nf6", "D35", "Queen's Gambit Declined, main line"),
    ("d4 d5 c4 c6", "D10", "Slav Defense"),
    ("d4 d5 c4 c6 Nf3 e6", "D43", "Semi-Slav Defense"),
    ("d4 d5 c4 dxc4", "D20", "Queen's Gambit Accepted"),
    ("d4 d5 Nf3 Nf6 Bf4", "D02", "London System"),
    ("d4 Nf6", "A45", "Indian Game"),
    ("d4 Nf6 c4 e6 Nc3 Bb4", "E20", "Nimzo-Indian Defense"),
    ("d4 Nf6 c4 e6 Nf3 b6", "E12", "Queen's Indian Defense"),
    ("d4 Nf6 c4 g6", "E60", "King's Indian Defense"),
    ("d4 Nf6 c4 g6 Nc3 d5", "D80", "Grünfeld Defense"),
    ("d4 f5", "A80", "Dutch Defense"),
    ("c4", "A10", "English Opening"),
    ("c4 e5", "A20", "English, King's English"),
    ("c4 c5", "A30", "English, Symmetrical"),
    ("c4 Nf6", "A15", "English, Anglo-Indian"),
    ("Nf3", "A04", "Zukertort Opening"),
    ("Nf3 d5", "A06", "Reti Opening"),
)

_BOOK_LIST = [(moves.split(), eco, name) for moves, eco, name in BOOK]

_TSV_DIR = Path(__file__).resolve().parent / "data" / "openings"
# PGN move numbers carry a dot ("1.", "2."), SAN digits never do
# ("Nf3", "d6"): requiring the dot strips ONLY the numbers.  The old
# pattern r"\d+\.*" also ate every digit INSIDE a SAN ("Nf3" -> "Nf"),
# silently corrupting the whole bundled table -- opening detection
# fell back to the tiny built-in BOOK for every game (found by the
# W8 taxonomy round's move-level book tests).
_NUM_PREFIX_RE = re.compile(r"\d+\.+")


def _tsv_index() -> dict[tuple[str, ...], tuple[str, str]]:
    """SAN-prefix index from the bundled TSVs (lazy, deterministic: files
    in sorted order, first occurrence wins on transposition duplicates).
    Empty when the data files are missing -- BOOK remains the fallback."""
    global _TSV_INDEX
    if _TSV_INDEX is None:
        index: dict[tuple[str, ...], tuple[str, str]] = {}
        if _TSV_DIR.is_dir():
            for path in sorted(_TSV_DIR.glob("*.tsv")):
                for line in path.read_text(encoding="utf-8").splitlines():
                    parts = line.split("\t")
                    if len(parts) != 3 or parts[0] == "eco":
                        continue
                    eco, name, pgn = parts
                    sans = tuple(_clean(s) for s in
                                 _NUM_PREFIX_RE.sub(" ", pgn).split())
                    if sans:
                        # register the full line AND every prefix: a
                        # book is a tree (W8 move-level book detection
                        # asks whether the game is still INSIDE a
                        # line, not whether it has reached a named
                        # node); first registration wins on duplicate
                        # prefixes (transpositions)
                        for size in range(1, len(sans) + 1):
                            index.setdefault(sans[:size],
                                             (eco.strip(), name.strip()))
        _TSV_INDEX = index
    return _TSV_INDEX


_TSV_INDEX: dict[tuple[str, ...], tuple[str, str]] | None = None


@dataclass
class OpeningInfo:
    """The opening a move sequence belongs to (longest prefix match)."""

    eco: str
    name: str
    book_plies: int  # plies (half-moves) matched from the table
    deviation_san: str | None  # first move after the matched prefix


def _clean(san: str) -> str:
    return san.strip("+#")


def opening_for(sans: list[str]) -> OpeningInfo | None:
    """Longest-prefix match of the cleaned SAN sequence: the bundled ECO
    tables first (longest full named line), then the built-in BOOK."""
    cleaned = [_clean(san) for san in sans]
    index = _tsv_index()
    for size in range(len(cleaned), 0, -1):
        hit = index.get(tuple(cleaned[:size]))
        if hit is not None:
            eco, name = hit
            deviation = cleaned[size] if size < len(cleaned) else None
            return OpeningInfo(eco=eco, name=name, book_plies=size,
                               deviation_san=deviation)
    best: tuple[int, str, str] | None = None
    for moves, eco, name in _BOOK_LIST:
        if len(moves) > len(cleaned):
            continue
        if all(a == b for a, b in zip(moves, cleaned)):
            if best is None or len(moves) > best[0]:
                best = (len(moves), eco, name)
    if best is None:
        return None
    book_plies, eco, name = best
    deviation = cleaned[book_plies] if book_plies < len(cleaned) else None
    return OpeningInfo(eco=eco, name=name, book_plies=book_plies,
                       deviation_san=deviation)


def is_book_move(sans: list[str]) -> bool:
    """True when the FULL SAN sequence (the played move included) is
    still inside a known opening line: no deviation exists.  This is
    the chess.com Book semantics -- the move is theory, and the engine
    passes no judgement on theory."""
    info = opening_for(sans)
    return info is not None and info.deviation_san is None


def _plural_name(info: OpeningInfo, sans: list[str]) -> str:
    # even book_plies -> the deviation is WHITE's move (n.); odd -> Black's (n...)
    dots = "." if (info.book_plies % 2 == 0) else "..."
    number = info.book_plies // 2 + 1
    if info.deviation_san is None:
        return f"{info.name} ({info.eco}), still in book after " \
               f"{info.book_plies} plies"
    return (f"{info.name} ({info.eco}), left book at "
            f"{number}{dots}{info.deviation_san}")


def openings_report(sans_per_game: list[list[str]]) -> str:
    """One line per game: the detected opening and the deviation point."""
    source = ("bundled ECO tables"
              if _tsv_index() else "built-in table")
    lines = [f"openings over {len(sans_per_game)} game(s) "
             f"({source}, longest prefix match):"]
    for index, sans in enumerate(sans_per_game, start=1):
        info = opening_for(sans)
        if info is None:
            lines.append(f"- game {index}: not in the opening table")
        else:
            lines.append(f"- game {index}: {_plural_name(info, sans)}")
    return "\n".join(lines)
