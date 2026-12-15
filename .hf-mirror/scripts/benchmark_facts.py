"""Fact benchmark: 20 famous positions with hand-verified expectations.

Each entry gives either a famous game's move list (played out with
python-chess, so the FEN is provably the game's) or an explicit FEN for a
textbook pattern, plus the facts a reliable detector MUST report (and, for
the negative entries, facts it must NOT report).  Expectations were
verified by hand square by square; see the per-entry comments.

Run:  python3 scripts/benchmark_facts.py
No engine is needed: collect_facts() is a pure function of the board.
"""
from __future__ import annotations

import io

import chess
import chess.pgn

from teacher.features import collect_facts

OPERA = (
    "1.e4 e5 2.Nf3 d6 3.d4 Bg4 4.dxe5 Bxf3 5.Qxf3 dxe5 6.Bc4 Nf6 7.Qb3 Qe7 "
    "8.Nc3 c6 9.Bg5 b5 10.Nxb5 cxb5 11.Bxb5+ Nbd7 12.0-0-0 Rd8 13.Rxd7 Rxd7 "
    "14.Rd1 Qe6 15.Bxd7+ Nxd7 16.Qb8+ Nxb8"
)
BLACKBURNE = "1.e4 e5 2.Nf3 Nc6 3.Bc4 Nd4 4.Nxe5 Qg5 5.Nxf7 Qxg2 6.Rf1 Qxe4+ 7.Be2"
PETROFF = "1.e4 e5 2.Nf3 Nf6 3.Nxe5 d6 4.Nf3 Nxe4 5.Qe2 Qe7 6.d3 Nf6 7.Bg5"
FRIED_LIVER = "1.e4 e5 2.Nf3 Nc6 3.Bc4 Nf6 4.Ng5 d5 5.exd5 Nxd5 6.Nxf7"

ENTRIES: list[dict] = [
    # ------------------------------------------------------------------
    # famous games (position reached by replaying the game's own moves)
    # ------------------------------------------------------------------
    {
        "name": "Opera Game, after 16...Nxb8 (Morphy vs Duke Karl & Count Isouard, Paris 1858)",
        "moves": OPERA,
        # 17.Rd8#: the knight left d7 (the rook's file is open), the queen
        # on b8 covers d8 and the g5 bishop covers e7 -- king is boxed
        "expect": [{"kind": "mate_in_1", "side": "white", "uci": "d1d8"}],
    },
    {
        "name": "Opera Game, after 15...Nxd7 (before the queen sacrifice)",
        "moves": OPERA.rsplit("16.", 1)[0],
        # Qb3 attacks the queen on e6 along the clear b3-c4-d5-e6 diagonal
        # with black's own f7 pawn behind her on the ray (a skewer by the
        # documented definition: front queen >= back pawn)
        "expect": [{"kind": "skewer", "side": "black", "squares": ["e6", "f7"]}],
    },
    {
        "name": "Opera Game, after 14...Qe6 (the quiet facts)",
        "moves": OPERA.rsplit("15.", 1)[0],
        # two real, hand-verifiable facts: the e4 pawn is attacked by the
        # f6 knight and defended by nobody, and the rook on d7 is
        # absolutely pinned to Ke8 by the b5 bishop (and is also attacked
        # by a lower-value piece -- exactly why the game won the exchange
        # with 15.Bxd7+)
        "expect": [
            {"kind": "hanging", "side": "white", "squares": ["e4"]},
            {"kind": "hanging", "side": "black", "squares": ["d7"]},
            {"kind": "pin_absolute", "side": "black", "squares": ["d7"]},
        ],
    },
    {
        "name": "Scholar's setup, after 3.Bc4 (black to move)",
        "moves": "1.e4 e5 2.Qh5 Nc6 3.Bc4",
        # after a pass white mates with Qxf7# (Kxf7 is answered by Bc4);
        # f7 is also absolutely pinned to Ke8 by the queen on h5
        "expect": [
            {"kind": "mate_threat", "side": "white", "uci": "h5f7"},
            {"kind": "pin_absolute", "side": "black", "squares": ["f7"]},
        ],
    },
    {
        "name": "Scholar's mate order, after 3...Nf6?? (white to move)",
        "moves": "1.e4 e5 2.Bc4 Nc6 3.Qh5 Nf6",
        # 4.Qxf7#: Bc4 guards the queen, every king square is covered
        "expect": [{"kind": "mate_in_1", "side": "white", "uci": "h5f7"}],
    },
    {
        "name": "Scholar's setup, after 2.Qh5 (black to move)",
        "moves": "1.e4 e5 2.Qh5",
        # the queen attacks e5 along the open 5th rank; nothing defends it
        "expect": [{"kind": "hanging", "side": "black", "squares": ["e5"]}],
    },
    {
        "name": "Légal's mate, after 6...Ke7 (white to move)",
        "moves": "1.e4 e5 2.Bc4 d6 3.Nf3 Bg4 4.Nc3 g6 5.Nxe5 Bxd1 6.Bxf7+ Ke7",
        # 7.Nd5#: the knight checks e7, f6 is covered by the same knight,
        # e8 by the bishop on f7, d7 by the e5 knight -- and the black
        # bishop on d1 (which just ate the queen) is itself undefended
        "expect": [
            {"kind": "mate_in_1", "side": "white", "uci": "c3d5"},
            {"kind": "hanging", "side": "black", "squares": ["d1"]},
        ],
    },
    {
        "name": "Blackburne Shilling Gambit, after 4...Qg5?? (white to move)",
        "moves": "1.e4 e5 2.Nf3 Nc6 3.Bc4 Nd4 4.Nxe5 Qg5",
        # the queen attacks the undefended g2 (nothing guards it: the
        # bishop left f1) and the knight on e5 is attacked by Nc6 with no
        # defender -- two separate hanging facts
        "expect": [
            {"kind": "hanging", "side": "white", "squares": ["g2"]},
            {"kind": "hanging", "side": "white", "squares": ["e5"]},
        ],
    },
    {
        "name": "Blackburne Shilling finish, after 7.Be2 (black to move)",
        "moves": BLACKBURNE,
        # 7...Nf3#: the king is smothered by its own Qd1, Pd2, Pf2, Rf1,
        # Be2; the knight on f3 cannot be captured (Rf1 is blocked by f2)
        "expect": [{"kind": "mate_in_1", "side": "black", "uci": "d4f3"}],
    },
    {
        "name": "Immortal Game, after 14...Ng8 (Anderssen vs Kieseritzky, London 1851)",
        "moves": (
            "1.e4 e5 2.f4 exf4 3.Bc4 Qh4+ 4.Kf1 b5 5.Bxb5 Nf6 6.Nf3 Qh6 "
            "7.d3 Nh5 8.Nh4 Qg5 9.Nf5 c6 10.g4 Nf6 11.Rg1 cxb5 12.h4 Qg6 "
            "13.h5 Qg5 14.Qf3 Ng8"
        ),
        # nothing hangs here (the h-pawn stands on h5, NOT h4, so the g5
        # queen is not attacked) -- the real content of this razor-sharp
        # position is the mutual pin/discovered web: the g4 pawn is pinned
        # by the g5 queen against the g1 rook, the rook in turn unmasks
        # onto that queen when the pawn moves, the f3 queen unmasks onto
        # the undefended a8 rook through e4, and black mirrors it with the
        # f4 pawn pinned by Bc1 against Qg5
        "expect": [
            {"kind": "pin_relative", "side": "white", "squares": ["g4", "g1"]},
            {"kind": "discovered_attack", "side": "white", "squares": ["g1", "g4", "g5"]},
            {"kind": "discovered_attack", "side": "white", "squares": ["f3", "e4", "a8"]},
            {"kind": "pin_relative", "side": "black", "squares": ["f4", "g5"]},
            {"kind": "discovered_attack", "side": "black", "squares": ["g5", "f4", "c1"]},
        ],
    },
    {
        "name": "Petroff trap, after 7.Bg5 (black to move)",
        "moves": PETROFF,
        # the f6 knight is pinned against the queen on e7 (g5-f6-e7 ray)
        "expect": [{"kind": "pin_relative", "side": "black", "squares": ["f6", "e7"]}],
    },
    {
        "name": "Petroff trap, after 7...Qxe2+?? (white to move)",
        "moves": PETROFF + " Qxe2+",
        # the queen walked onto e2 next to the untouched f1 bishop and the
        # king: Bf1xe2 just wins her (this is the point of the trap)
        "expect": [{"kind": "hanging", "side": "black", "squares": ["e2"]}],
    },
    {
        "name": "Fried Liver, after 6.Nxf7 (black to move)",
        "moves": FRIED_LIVER,
        # the knight on f7 forks the queen on d8 and the rook on h8 (both
        # captures legal); the queen is also attacked by a lower-value
        # piece with only her king defending her (e5 is defended by the
        # c6 knight, so it is not a fork target)
        "expect": [
            {"kind": "fork", "side": "white", "squares": ["f7", "d8", "h8"]},
            {"kind": "hanging", "side": "black", "squares": ["d8"]},
        ],
    },
    # ------------------------------------------------------------------
    # textbook patterns (constructed positions, labelled honestly)
    # ------------------------------------------------------------------
    {
        "name": "Back-rank mate (textbook pattern)",
        "fen": "6k1/5ppp/8/8/8/8/8/4R1K1 w - - 0 1",
        # 1.Re8#: f8 and h8 are covered along the open 8th rank, the king
        # is walled in by its own pawns and no defender rook remains;
        # nothing hangs for either side in the pre-mate position
        "expect": [
            {"kind": "mate_in_1", "side": "white", "uci": "e1e8"},
            {"kind": "hanging", "side": "white", "absent": True},
            {"kind": "hanging", "side": "black", "absent": True},
        ],
    },
    {
        "name": "Anastasia's mate (textbook pattern)",
        "fen": "8/4N2k/6pp/6P1/8/8/1B6/6KR w - - 0 1",
        # 1.Rxh6#: knight e7 seals g8 and g6, the bishop seals g7, the
        # pawn on g5 guards the landing rook, h8 falls to the h-file
        "expect": [{"kind": "mate_in_1", "side": "white", "uci": "h1h6"}],
    },
    {
        "name": "Philidor's legacy, after Qg8+ Rxg8 (textbook pattern)",
        "fen": "6rk/6pp/8/6N1/8/8/8/6K1 w - - 0 1",
        # 1.Nf7# -- the smothered mate: the king is boxed in by its own
        # rook and pawns
        "expect": [{"kind": "mate_in_1", "side": "white", "uci": "g5f7"}],
    },
    {
        "name": "Arabian mate (textbook pattern)",
        "fen": "7k/6pp/5N2/8/8/8/8/6KR w - - 0 1",
        # 1.Rxh7#: the knight guards h7 (and g8), g7 is its own pawn
        "expect": [{"kind": "mate_in_1", "side": "white", "uci": "h1h7"}],
    },
    {
        "name": "King skewer (textbook pattern, black to move)",
        "fen": "3r4/3k4/8/8/8/8/8/3QK3 b - - 0 1",
        # Qd1 checks Kd7 on the open d-file; the king must leave the file
        # and the rook on d8 behind it falls
        "expect": [{"kind": "skewer", "side": "black", "squares": ["d7", "d8"]}],
    },
    {
        "name": "Discovered attack (textbook pattern)",
        "fen": "3q2k1/8/8/8/3B4/8/8/3R2K1 w - - 0 1",
        # the bishop on d4 masks the rook's file; any bishop move opens
        # Rxd8 on the queen worth more than the rook
        "expect": [{"kind": "discovered_attack", "side": "white",
                    "squares": ["d1", "d4", "d8"]}],
    },
    {
        "name": "Trapped queen (real middlegame position, verified move by move)",
        "fen": "3r1b2/3b2pr/p2k4/1p2N2P/5Q2/4Pp2/QBP1q2R/2R3K1 w - - 2 33",
        # every queen escape lands on an attacked square; Qd2 only looks
        # safe on the pre-move board because the queen herself blocks the
        # Rh2 rank line (verified in scripts/verify_trapped.py)
        "expect": [{"kind": "trapped", "side": "black", "squares": ["e2"]}],
    },
]


def build_board(entry: dict) -> chess.Board:
    if "fen" in entry:
        return chess.Board(entry["fen"])
    game = chess.pgn.read_game(io.StringIO(entry["moves"]))
    if game is None:
        raise ValueError(f"no game found in: {entry['name']}")
    board = game.board()
    for move in game.mainline_moves():
        board.push(move)
    return board


def fact_matches(fact, exp: dict) -> bool:
    if fact.kind != exp["kind"]:
        return False
    side = chess.WHITE if exp["side"] == "white" else chess.BLACK
    if fact.side != side:
        return False
    if "squares" in exp:
        have = {chess.square_name(s) for s in fact.squares}
        if not set(exp["squares"]) <= have:
            return False
    if "uci" in exp and fact.data.get("uci") != exp["uci"]:
        return False
    return True


def main() -> int:
    passed = failed = 0
    kind_hits: dict[str, list[str]] = {}
    print(f"{'result':8} entry")
    for entry in ENTRIES:
        board = build_board(entry)
        facts = collect_facts(board)
        problems: list[str] = []
        for exp in entry["expect"]:
            matches = [f for f in facts if fact_matches(f, exp)]
            if exp.get("absent"):
                if matches:
                    problems.append(
                        f"expected NO {exp['kind']} ({exp['side']}), found one at "
                        f"{[chess.square_name(s) for s in matches[0].squares]}")
            elif not matches:
                closest = [f"{f.kind}/{chess.square_name(f.squares[0]) if f.squares else '-'}"
                           for f in facts if f.kind == exp["kind"]]
                problems.append(
                    f"missing {exp['kind']} ({exp['side']}, squares {exp.get('squares', '-')}, "
                    f"uci {exp.get('uci', '-')}); same-kind facts found: {closest or 'none'}")
        if problems:
            failed += 1
            print(f"{'FAIL':8} {entry['name']}  [{board.fen()}]")
            for problem in problems:
                print(f"         - {problem}")
            print("         actual facts:")
            for fact in facts:
                sqs = [chess.square_name(s) for s in fact.squares]
                side = "white" if fact.side else "black"
                print(f"           {fact.kind:18} {side} {sqs} {fact.data}")
        else:
            passed += 1
            for exp in entry["expect"]:
                kind_hits.setdefault(exp["kind"], []).append(entry["name"])
            print(f"{'PASS':8} {entry['name']}")
    print(f"\n{passed}/{passed + failed} positions fully match hand-verified expectations")
    print("expected-fact kinds covered:")
    for kind in sorted(kind_hits):
        print(f"  {kind:18} {len(kind_hits[kind])} position(s)")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
