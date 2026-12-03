"""Review benchmark: the ENGINE-BACKED review path (review_pgn) on famous
games, with hand-verified expectations about labels and flags.

The fact benchmark (benchmark_facts.py) checks the pure detectors; this one
checks what the full product tells a student: move labels (best..blunder),
missed-mate / walked-into-mate flags, and the rendered explanations.

Expectations were adjudicated by hand against the engine output AND chess
reasoning, exactly like the fact benchmark; the reasoning is written into
each entry.  Run:  python3 scripts/benchmark_review.py  (needs Stockfish).
"""
from __future__ import annotations

import io

import chess.pgn

from teacher.config import REVIEW_TIME_S
from teacher.engine import Engine
from teacher.explain import review_pgn_all

SCHOLAR = "1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7#"
OPERA = (
    "1.e4 e5 2.Nf3 d6 3.d4 Bg4 4.dxe5 Bxf3 5.Qxf3 dxe5 6.Bc4 Nf6 7.Qb3 Qe7 "
    "8.Nc3 c6 9.Bg5 b5 10.Nxb5 cxb5 11.Bxb5+ Nbd7 12.0-0-0 Rd8 13.Rxd7 Rxd7 "
    "14.Rd1 Qe6 15.Bxd7+ Nxd7 16.Qb8+ Nxb8 17.Rd8#"
)
BLACKBURNE = "1.e4 e5 2.Nf3 Nc6 3.Bc4 Nd4 4.Nxe5 Qg5 5.Nxf7 Qxg2 6.Rf1 Qxe4+ 7.Be2 Nf3#"
LEGAL = "1.e4 e5 2.Bc4 d6 3.Nf3 Bg4 4.Nc3 g6 5.Nxe5 Bxd1 6.Bxf7+ Ke7 7.Nd5#"
PETROFF = "1.e4 e5 2.Nf3 Nf6 3.Nxe5 d6 4.Nf3 Nxe4 5.Qe2 Qe7 6.d3 Nf6 7.Bg5 Qxe2+"
IMMORTAL = (
    "1.e4 e5 2.f4 exf4 3.Bc4 Qh4+ 4.Kf1 b5 5.Bxb5 Nf6 6.Nf3 Qh6 7.d3 Nh5 "
    "8.Nh4 Qg5 9.Nf5 c6 10.g4 Nf6 11.Rg1 cxb5 12.h4 Qg6 13.h5 Qg5 14.Qf3 Ng8 "
    "15.Bxf4 Qf6 16.Nc3 Bc5 17.Nd5 Qxb2 18.Bd6 Bxg1 19.e5 Qxa1+ 20.Ke2 Na6 "
    "21.Nxg7+ Kd8 22.Qf6+ Nxf6 23.Be7#"
)

GAMES: list[dict] = [
    {
        "name": "Scholar's mate",
        "moves": SCHOLAR,
        # 3...Nf6?? walks into Qxf7#: the flag is threshold-independent, the
        # label needs the win% crash (52 -> 0); the mating move is the
        # engine's own best move, hence "best" on any Stockfish
        "expect": {
            "Nf6": {"label": "blunder", "walked_into_mate": True, "loss_at_least": 40},
            "Qxf7#": {"label": "best"},
        },
    },
    {
        "name": "Opera Game (Morphy vs Duke Karl & Count Isouard, 1858)",
        "moves": OPERA,
        # 13.Rxd7!! wins the exchange by force and IS the engine's best move
        # at review time (loss 0.0) -- the famous sacrifice is vindicated;
        # 15...Nxd7 is the only legal reply to the double attack (0% after);
        # 16.Qb8+ deflects into Rd8# (mate found by the engine)
        "expect": {
            "Rxd7": {"label": "best"},
            "Nxd7": {"walked_into_mate": True},
            "Qb8+": {"label": "best"},
            "Rd8#": {"label": "best"},
        },
    },
    {
        "name": "Blackburne Shilling Gambit",
        "moves": BLACKBURNE,
        # 4.Nxe5?? drops material to 4...Qg5 (g2 hangs and the knight on e5
        # is attacked by Nc6); 0.4s calls it inaccuracy, deeper searches make
        # it worse, so the assertion is a tolerant band; 5.Nxf7?? is an
        # outright blunder; the finish Nf3# is the engine's best move
        "expect": {
            "Nxe5": {"label_in": {"inaccuracy", "mistake", "blunder"},
                     "loss_at_least": 12},
            "Qg5": {"label_in": {"best", "good"}},
            "Nxf7": {"label": "blunder", "loss_at_least": 30},
            "Nf3#": {"label": "best"},
        },
    },
    {
        "name": "Légal's mate",
        "moves": LEGAL,
        # 5.Nxe5! sacrifices the queen into a forced mate-in-3 the engine
        # sees instantly, so it is "best"; 5...Bxd1?? (greedy queen grab)
        # walks into the mate and crashes the win% to zero
        "expect": {
            "Nxe5": {"label_in": {"best", "good"}},
            "Bxd1": {"label_in": {"blunder", "mistake"},
                     "walked_into_mate": True, "loss_at_least": 20},
            "Nd5#": {"label": "best"},
        },
    },
    {
        "name": "Petroff pin position (adjudicated: the 'trap' is NOT this line)",
        "moves": PETROFF,
        # 7...Qxe2+?? is actually a clean queen trade (Bf1xe2 recaptures;
        # engine: +4 white at 0.4s AND at 1s) -- the widely repeated claim
        # that it loses the queen is wrong here because BOTH bishops are
        # still home.  The review must NOT slander it.
        "expect": {
            "Bg5": {"label": "best"},
            "Qxe2+": {"label_in": {"best", "good"}},
        },
    },
    {
        "name": "Immortal Game (Anderssen vs Kieseritzky, 1851)",
        "moves": IMMORTAL,
        # KNOWN HORIZON LIMIT, documented on purpose: 18.Bd6!! (the famous
        # double-bishop sacrifice mating in 6) evaluates WORSE than the
        # quiet 18.Rae1 for any practical review depth -- verified at 0.4s
        # (+0 vs +418) and 3.0s (+148 vs +512).  A review that cannot see
        # 12 plies of forced play has no way to vindicate it, so the honest
        # expectation is the (relative) negative label.  14...Ng8 is
        # likewise horizon-rated.  The delivered mate is the engine's best.
        "expect": {
            "Ng8": {"label_in": {"good", "inaccuracy", "mistake", "blunder"}},
            "Bd6": {"label_in": {"mistake", "blunder"}},
            "Be7#": {"label": "best"},
        },
    },
]


def build_game(moves: str) -> chess.pgn.Game:
    game = chess.pgn.read_game(io.StringIO(moves))
    if game is None:
        raise ValueError("no game found")
    return game


def check_expectations(entry_list: list, expect: dict) -> list[str]:
    problems: list[str] = []
    for san, checks in expect.items():
        entry = next((e for e in entry_list if e.san == san), None)
        if entry is None:
            problems.append(f"move {san!r} not found in reviewed game")
            continue
        cls = entry.classification
        if "label" in checks and cls.label != checks["label"]:
            problems.append(
                f"{san}: expected label {checks['label']!r}, got {cls.label!r} "
                f"(win% {cls.win_pct_before}->{cls.win_pct_after}, loss {cls.loss}, "
                f"missed_mate={cls.missed_mate}, walked_into_mate={cls.walked_into_mate})")
        if "label_in" in checks and cls.label not in checks["label_in"]:
            problems.append(
                f"{san}: expected label in {checks['label_in']}, got {cls.label!r} "
                f"(loss {cls.loss})")
        if "loss_at_least" in checks and cls.loss < checks["loss_at_least"]:
            problems.append(
                f"{san}: expected loss >= {checks['loss_at_least']}, got {cls.loss}")
        if "missed_mate" in checks and cls.missed_mate != checks["missed_mate"]:
            problems.append(f"{san}: expected missed_mate={checks['missed_mate']}, got {cls.missed_mate}")
        if "walked_into_mate" in checks and cls.walked_into_mate != checks["walked_into_mate"]:
            problems.append(
                f"{san}: expected walked_into_mate={checks['walked_into_mate']}, got {cls.walked_into_mate}")
        if checks.get("has_block"):
            if not (entry.what_happened or entry.why_it_matters or entry.better):
                problems.append(f"{san}: weak move must get an explanation block")
        if checks.get("quotes_fact"):
            if not entry.what_happened:
                problems.append(f"{san}: What happened must quote a verified fact")
    return problems


def main() -> int:
    passed = failed = 0
    with Engine() as engine:
        for spec in GAMES:
            game = build_game(spec["moves"])
            reviews = review_pgn_all(spec["moves"], engine, time_s=REVIEW_TIME_S)
            entries = reviews[0]
            print(f"\n== {spec['name']} ({len(entries)} plies reviewed)")
            for entry in entries:
                cls = entry.classification
                flags = []
                if cls.missed_mate:
                    flags.append("MISSED-MATE")
                if cls.walked_into_mate:
                    flags.append("WALKED-INTO-MATE")
                print(f"  {entry.move_number}{'...' if entry.is_black else '.'} "
                      f"{entry.san:8} {cls.label:10} loss={cls.loss:5.1f} "
                      f"win%={cls.win_pct_before}->{cls.win_pct_after} "
                      f"{' '.join(flags)}")
            problems = check_expectations(entries, spec["expect"])
            if problems:
                failed += 1
                print("  FAIL:")
                for problem in problems:
                    print(f"    - {problem}")
            else:
                passed += 1
                print("  PASS")
    print(f"\n{passed}/{passed + failed} games fully match hand-verified expectations")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
