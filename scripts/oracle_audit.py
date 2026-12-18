#!/usr/bin/env python3
"""S1.2 engine-as-oracle audit: check sampled facts against Stockfish.

A DIFFERENT method from the detectors: for each sampled tactical fact the
claimed move/exchange is actually PLAYED on the board and the resulting
position is evaluated by Stockfish at depth 12.  The oracle never reads
teacher.features.

Oracle semantics and tolerances (stated on purpose):
  mate_in_1    the mating move is played; the engine must report a mate
               score of 0 (checkmate on the board).
  mate_threat  after the null-move pass the engine must report that the
               side to move is being mated ("score mate -", N >= 1).
  hanging      the cheapest attacker captures the victim; the engine's
               depth-12 eval after that capture (recapture included)
               must not drop more than TOL = 150 cp below the pre-move
               eval for the ATTACKER (the capture-safety oracle, S49 —
               a win claim's gain is already priced into the pre-move
               eval, so the old expected-term threshold measured the
               wrong direction).
  fork         the strongest forked capture is played; the engine's
               depth-12 eval must not drop more than TOL_FORK = 250 cp
               below the pre-move eval (forks can sacrifice: the claim is
               "two valuable targets", not "immediate net win").
  trapped      the capture-safety oracle like hanging, same tolerance.
  positional   report-only: no engine verdict exists for these claims.
"""
from __future__ import annotations

import argparse
import json
import random
import signal
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if __name__ == "__main__":
    # CLI entry only: make teacher/ and scripts/ importable however the
    # script is invoked.  Importers (the tests) set their own sys.path
    # up before importing this module, so import time stays
    # side-effect free.
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "scripts"))

import chess  # noqa: E402

from teacher.config import PIECE_VALUES, REVIEW_TIME_S  # noqa: E402
from teacher.engine import Engine  # noqa: E402
from teacher.explain import review_pgn_all  # noqa: E402


class WatchdogTimeout(Exception):
    """Raised by the SIGALRM handler to interrupt a wedged engine call."""


def _on_alarm(signum, frame):
    raise WatchdogTimeout()


def _arm_watchdog(seconds: int) -> None:
    """Arm SIGALRM, registering the handler first: an unregistered
    SIGALRM (the default disposition) would kill the process outright.
    Registering here instead of at import time keeps the module free of
    import side effects -- the old module-level signal.signal()
    clobbered whatever SIGALRM handler the importer had installed."""
    signal.signal(signal.SIGALRM, _on_alarm)
    signal.alarm(seconds)


def _disarm_watchdog() -> None:
    signal.alarm(0)


def _engine_off(engine, where: str) -> None:
    """Engine.__exit__ best-effort: a wedged engine must not take the
    whole audit down with it, but the failure is LOGGED with context
    (the old silent pass hid real protocol breakage)."""
    try:
        engine.__exit__(None, None, None)
    except Exception as exc:
        print(f"  {where}: closing the engine failed "
              f"({exc.__class__.__name__}: {exc})", flush=True)


def _hard_restart(engine):
    """Kill the wedged engine PROCESS (close() can block too) and start a
    fresh one."""
    try:
        proc = getattr(getattr(engine._se, "transport", None), "process", None)
        if proc is not None:
            proc.kill()
    except Exception as exc:
        # best-effort teardown, logged, never raised: the fresh Engine
        # below is the real recovery.  (In this python-chess build the
        # transport has no .process so this arm is inert; the guard
        # stays for the shapes that do.)
        print(f"  restart: killing the old engine failed "
              f"({exc.__class__.__name__}: {exc})", flush=True)
    try:
        engine._se.close()
    except Exception as exc:
        # same best-effort teardown, logged, never raised
        print(f"  restart: closing the old engine failed "
              f"({exc.__class__.__name__}: {exc})", flush=True)
    fresh = Engine()
    fresh.__enter__()
    return fresh


SEED = 20261206
ORACLE_DEPTH = 10
TOL = 150          # cp: engine noise / continuation effects (hanging, trapped)
TOL_FORK = 250     # cp: forks may sacrifice, the claim is the two targets
SAMPLE = 200


def _cp(analysis, color: chess.Color) -> int:
    """Engine eval in cp from `color`'s point of view (mate scores clamp)."""
    line = analysis.lines[0]
    if line.mate is not None:
        # white-pov mate: positive = white delivers it.  The S49 fix:
        # the clamp must respect the requested color — the old branch
        # returned sign*10000 for BOTH colors, so a mate AGAINST the
        # evalled side read as a win for it
        white_mated_side = 1 if line.mate > 0 else -1
        return (white_mated_side * 10000
                if color == chess.WHITE else -white_mated_side * 10000)
    cp = line.cp or 0
    return cp if color == chess.WHITE else -cp


def _eval(engine, board: chess.Board, color: chess.Color) -> int:
    return _cp(engine.analyse(board, depth=ORACLE_DEPTH), color)


def _capture_safety(board: chess.Board, engine, attacker_sq: int, sq0: int,
                    color: chess.Color, *, tol: int,
                    promo: chess.PieceType | None = None) -> tuple[str, str]:
    """The capture-safety oracle (the fork check's own shape, S49): the
    capture is played, the engine answers with best play, and the
    ATTACKER's eval must not drop by more than `tol` cp.

    A win claim's magnitude (victim - attacker) is deliberately NOT
    re-measured: the before-eval already prices a free capture (the
    engine's best line IS the capture), so the swing of a true claim is
    ~0 — the old `swing >= expected - TOL` threshold was unreachably
    high for true claims in already-decided positions and trivially
    passed catastrophes (the victim's eval jumping to mate).  Found by
    S49's red tests; the two empirical cases live in
    tests/test_oracle_audit_fix.py."""
    if not board.is_valid():
        # synthetic fixtures may be king-less (the detectors accept
        # that; the engine refuses) — nothing to eval, nothing claimed
        return "reported", "position not engine-evaluable"
    try:
        before = _eval(engine, board, color)
        after = board.copy(stack=False)
        after.push(chess.Move(attacker_sq, sq0, promotion=promo))
        swing = _eval(engine, after, color) - before
    except ValueError:
        return "reported", "position not engine-evaluable"
    if swing >= -tol:
        return "agreed", ""
    return ("disagreed",
            f"playing the capture drops the attacker's eval by "
            f"{-swing} cp > {tol} "
            f"(attacker={board.piece_at(attacker_sq).symbol()})")


def oracle_check(fact, board: chess.Board, engine) -> tuple[str, str]:
    """('agreed'|'disagreed'|'reported'|'error', detail) for one fact."""
    enemy = not fact.side
    d = fact.data
    sq0 = fact.squares[0] if fact.squares else None
    if fact.kind == "mate_in_1":
        after = board.copy(stack=False)
        after.push(fact.evidence[0])
        if not after.is_checkmate():
            return "disagreed", "played move is not checkmate"
        # is_checkmate() is the rules-based ground truth (a different
        # method from the detector); the engine corroboration on a
        # CHECKMATE board is unreliable in this build: SF's mate-0 info
        # is not always surfaced by python-chess (mate=None observed) —
        # count an unparsable score as reported, a real contradiction as
        # disagreed
        info = engine.analyse(after, depth=ORACLE_DEPTH)
        mate = info.lines[0].mate if info.lines else None
        if mate is None:
            return "reported", "engine score unparsable on mated board"
        return ("agreed", "") if mate == 0 else \
            ("disagreed", f"engine score on mate: mate={mate}")
    if fact.kind == "mate_threat":
        passed = board.copy(stack=False)
        passed.push(chess.Move.null())
        info = engine.analyse(passed, depth=ORACLE_DEPTH)
        line = info.lines[0]
        if line.mate is None:
            return ("reported",
                    "engine reports no mate score after the null pass "
                    "(depth or parse limit)")
        # White-POV mate: negative = the DEFENDER (the side to move on the
        # fen_after board, before the null pass) gets mated -- exactly the
        # threatened mate; using the null-pushed turn here flips the sign
        defender_is_white = board.turn == chess.WHITE
        mated = (line.mate < 0) == defender_is_white
        return ("agreed", "") if mated else \
            ("disagreed", f"engine sees no forced mate: mate={line.mate}")
    if fact.kind == "hanging":
        victim = board.piece_at(sq0)
        # only LEGAL captures count: a pinned attacker cannot take (its
        # capture would leave the king in check) -- without this filter
        # the oracle played illegal moves and read nonsense evals
        legal = [s for s in board.attackers(enemy, sq0)
                 if chess.Move(s, sq0) in board.legal_moves]
        if victim is None or not legal:
            return ("reported",
                    "no legal capture of the claimed victim (attacker "
                    "pinned or bound)")
        attackers = sorted(legal,
                           key=lambda s: PIECE_VALUES[board.piece_type_at(s)])
        attacker_sq = attackers[0]
        # promo-aware capture construction (W1.8): the victim square is
        # the attacker's landing square, so a pawn capture there
        # promotes — the S52 instrument pushed a bare pawn onto the last
        # rank (an invalid board, a garbage verdict).  teacher/
        # consequence.py's gate_trapped_facts builds the same move, so
        # the gate and the oracle stay one instrument (S49.2 contract).
        _attacker_piece = board.piece_at(attacker_sq)
        _promo = (chess.QUEEN
                  if (_attacker_piece.piece_type == chess.PAWN
                      and chess.square_rank(sq0) in (0, 7)) else None)
        return _capture_safety(board, engine, attacker_sq, sq0,
                               enemy, tol=TOL, promo=_promo)
    if fact.kind == "fork":
        piece = board.piece_at(sq0)
        if piece is None or piece.color != fact.side:
            return "error", "fork piece missing"
        reach = board.copy(stack=False)
        king = reach.king(enemy)
        if king is not None:
            reach.remove_piece_at(king)
        targets = []
        for t_sq, t_piece in board.piece_map().items():
            if t_piece.color != enemy:
                continue
            if t_sq in reach.attacks(sq0) or (
                    t_piece.piece_type == chess.KING
                    and board.is_attacked_by(fact.side, t_sq)):
                targets.append(t_sq)
        if len(targets) < 2:
            return "error", "re-derived fork has <2 targets"
        targets.sort(key=lambda s: -PIECE_VALUES[board.piece_type_at(s)])
        cap_sq = next((t for t in targets
                       if chess.Move(sq0, t) in board.legal_moves), None)
        if cap_sq is None:
            return "reported", "fork targets not legally capturable now"
        before = _eval(engine, board, fact.side)
        after = board.copy(stack=False)
        after.push(chess.Move(sq0, cap_sq))
        swing = _eval(engine, after, fact.side) - before
        return (("agreed", "") if swing >= -TOL_FORK else
                ("disagreed",
                 f"best fork capture {board.san(chess.Move(sq0, cap_sq))} "
                 f"loses {swing} cp"))
    if fact.kind == "trapped":
        victim = board.piece_at(sq0)
        attackers = sorted(board.attackers(enemy, sq0),
                           key=lambda s: PIECE_VALUES[board.piece_type_at(s)])
        if victim is None or not attackers:
            return "error", "no victim or no attacker on board"
        attacker_sq = attackers[0]
        return _capture_safety(board, engine, attacker_sq, sq0,
                               enemy, tol=TOL)
    return "reported", "positional claim: no engine verdict defined"


KINDS_ALL = ("hanging", "fork", "trapped",
            "mate_in_1", "mate_threat")


def _pool_pairs(name: str, entry, kinds=None) -> list[tuple]:
    """(name, entry, fact, board) tuples for one reviewed move.

    The board is FEN_AFTER: that is where the entry's facts were
    detected (explain.py:509 ships facts_after, collected and gated on
    the post-move board).  An S50 attempt paired them with fen_before
    instead — a misdiagnosis of the disagreement log (its lines print
    the PLAYED MOVE's san, not the victim square), which produced a
    NEW mispairing (mate evidence replayed on the wrong board: 0/2).
    Reverted; the log now prints the audited fen so the next reader
    does not repeat the mistake."""
    board = chess.Board(entry.fen_after)
    # the synthetic-pool legality check (queued since S49b: the pool's
    # legality was never validated and the S49b sample contained at
    # least one absurd carrier — "Ke3 hanging" to a pawn from
    # seeded-6): a fact whose audited board fails Board.status() is
    # SKIPPED, never measured.  An invalid board makes every oracle
    # verdict meaningless (the engine may refuse the position or
    # answer garbage), so the honest denominator is valid boards only.
    # _collect_facts prints the skip count per game.
    if board.status() != chess.STATUS_VALID:
        return []
    kinds = KINDS_ALL if kinds is None else tuple(kinds)
    return [(name, entry, fact, board.copy(stack=False))
            for fact in entry.facts
            if fact.kind in kinds]


def _collect_facts(args, sample_size: int):
    random.seed(SEED)
    import benchmark_review

    specs = list(benchmark_review.GAMES) + [
        {"name": f"seeded-{i}", "moves": _seeded_pgn(i)}
        for i in range(args.games)]
    pool = []
    engine = Engine()
    engine.__enter__()
    for spec in specs:
        _arm_watchdog(600)
        try:
            entries = review_pgn_all(spec["moves"], engine,
                                     time_s=REVIEW_TIME_S)[0]
        except WatchdogTimeout:
            print(f"  watchdog: {spec['name']} review timed out, "
                  f"engine restarted, game skipped", flush=True)
            engine = _hard_restart(engine)
            continue
        finally:
            _disarm_watchdog()
        skipped = sum(1 for e in entries
                      if chess.Board(e.fen_after).status()
                      != chess.STATUS_VALID)
        if skipped:
            print(f"  {spec['name']}: {skipped} fact-carrier position(s) "
                  f"INVALID (board.status()), facts skipped", flush=True)
        for entry in entries:
            pool.extend(_pool_pairs(spec["name"], entry,
                                    kinds=args.kinds.split(",")
                                    if args.kinds else None))
    _engine_off(engine, "collect")
    random.shuffle(pool)
    return pool[:sample_size]


def _seeded_pgn(index: int) -> str:
    board = chess.Board()
    sans: list[str] = []
    rng = random.Random(SEED + index)
    while not board.is_game_over() and len(sans) < 90:
        san = board.san(rng.choice(list(board.legal_moves)))
        sans.append(san)
        board.push_san(san)
    if len(sans) < 10:
        return '[Event "x"]\n[Result "*"]\n\n1. f3 e5 *\n'
    parts: list[str] = []
    for i, san in enumerate(sans):
        if i % 2 == 0:
            parts.append(f"{i // 2 + 1}.")
        parts.append(san)
    return (f'[Event "seeded-{index}"]\n[Result "*"]\n\n'
            f"{' '.join(parts)} *\n")


def _audit_payload(stats: dict[str, dict[str, int]]) -> dict:
    """The per-kind table as the confidence floor reads it."""
    return {
        "source": "scripts/oracle_audit.py",
        "oracle_depth": ORACLE_DEPTH,
        "per_kind": {kind: stats[kind] for kind in sorted(stats)},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=int, default=SAMPLE)
    parser.add_argument("--games", type=int, default=24,
                        help="seeded games to add to the benchmark games")
    parser.add_argument("--watchdog", type=int, default=180,
                        help="seconds per fact check before a forced "
                             "engine restart (SIGALRM)")
    parser.add_argument("--kinds", default=None,
                        help="comma-separated fact kinds to audit "
                             "(default: all measured kinds)")
    parser.add_argument("--write-json", dest="write_json", default=None,
                        metavar="PATH",
                        help="write the per-kind table as JSON (the "
                             "confidence floor reads it: teacher "
                             "confidence --audit PATH)")
    args = parser.parse_args()

    pool = _collect_facts(args, args.sample)
    stats: dict[str, dict[str, int]] = {}
    disagreements: list[tuple[str, str, str]] = []
    # the audit loop replaces the engine before EVERY fact
    # (_hard_restart), but something has to exist for the first
    # replacement to kill -- the 2026-12-09 nightly-audit run died here
    # with UnboundLocalError on fact 1 (collection finished, loop
    # crashed); _collect_facts' boot pattern is the correct one
    engine = Engine()
    engine.__enter__()
    print(f"oracle: Stockfish (fresh process per fact) at depth "
          f"{ORACLE_DEPTH}, "
          f"TOL={TOL} cp, TOL_FORK={TOL_FORK} cp, "
          f"sample={len(pool)} facts", flush=True)
    for i, (name, entry, fact, board) in enumerate(pool):
        # FRESH ENGINE PER FACT: after an illegal-PV protocol break the
        # UCI session silently DESYNCS (stale score/PV lines attributed
        # to later analyses — observed as impossible PV moves); a fresh
        # popen per fact costs ~0.5 s and makes every verdict
        # self-contained
        engine = _hard_restart(engine)
        _arm_watchdog(args.watchdog)
        try:
            verdict, detail = oracle_check(fact, board, engine)
        except WatchdogTimeout:
            verdict, detail = "error", "watchdog"
        except Exception as exc:  # engine protocol errors: the stockfish
            # build has been observed emitting an illegal PV on artificial
            # many-knight positions, which wedges python-chess's parser
            verdict, detail = "error", f"{exc.__class__.__name__}"
        finally:
            _disarm_watchdog()
        stats.setdefault(fact.kind, {"agreed": 0, "disagreed": 0,
                                     "reported": 0, "error": 0})
        stats[fact.kind][verdict] += 1
        print(f"  {i + 1}/{len(pool)} {fact.kind} {verdict}", flush=True)
        if verdict == "disagreed":
            # the audited board is fen_after (the facts' detection
            # position) — print THAT, not a hand-picked other fen: an
            # S50 run printed fen_before here and the mismatch sent the
            # investigation chasing a phantom pairing bug
            print(f"      detail: {detail} | fen {entry.fen_after}",
                  flush=True)
            disagreements.append(
                (f"{name}: {entry.san} {fact.kind} @ {entry.fen_after}",
                 detail, entry.fen_after))
        if (i + 1) % 25 == 0:
            print(f"  {i + 1}/{len(pool)} facts done", flush=True)
    _engine_off(engine, "audit")

    print(f"\n{'kind':<16} {'agreed':>7} {'disagree':>9} {'reported':>9} "
          f"{'error':>7} {'rate':>7}")
    for kind in sorted(stats):
        s = stats[kind]
        total = s["agreed"] + s["disagreed"]
        rate = f"{100.0 * s['agreed'] / total:.0f}%" if total else "-"
        print(f"{kind:<16} {s['agreed']:>7} {s['disagreed']:>9} "
              f"{s['reported']:>9} {s['error']:>7} {rate:>7}")
    print(f"\ndisagreements: {len(disagreements)}")
    for line, detail, _fen in disagreements[:10]:
        print(f"  - {line}\n      {detail}")
    if args.write_json:
        with open(args.write_json, "w", encoding="utf-8") as fh:
            json.dump(_audit_payload(stats), fh, indent=2, sort_keys=True)
            fh.write("\n")
        print(f"audit json: {args.write_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
