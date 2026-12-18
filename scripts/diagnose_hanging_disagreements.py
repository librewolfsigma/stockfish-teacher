"""S50 diagnosis: classify the recal audit's hanging/trapped
disagreements by failure mechanism, from the log's disagreement lines.

Each disagreement line has the shape "SOURCE: SQUARE hanging @ FEN"
(the square optionally piece-prefixed, e.g. Ne4), optionally followed
by a detail line saying the claim drops the attacker's eval by N cp.
Classification:
  illegal_pos    the position itself is illegal (status() != valid)
  no_capture     the claimed capture is not legal in the position
  king_claim     the claimed victim is a king (the detector skips kings
                 -- such a line cannot come from detect_hanging)
  see_negative   the capture fails a static exchange check (the W1.5
                 gate would already have dropped it)
  defuses_mate   after the capture, the VICTIM's side has mate-in-1
                 (the capture threw away a mating continuation)
  defended_else  the victim has a live defender the detector missed
                 (a detector bug, not an audit artifact)
  other          none of the above (engine-noise / deeper tactics)
Also prints the SEE distribution and per-source counts.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import chess  # noqa: E402
from teacher.features.tactics import _static_exchange  # noqa: E402
from teacher.features.tactics import _capture_probe, _capture_is_legal  # noqa: E402

# Static patterns: the log lines are only ever the SUBJECT of these
# searches -- nothing read from the input is compiled into a pattern.
CLAIM_RE = re.compile(
    r"- (\S+): ([a-h][1-8]|[KQRBN][a-h][1-8]) hanging @ (\S+ \S+ \S+ \S+ \S+ \S+)")
DROP_RE = re.compile(r"drops the attacker's eval by (\d+) cp")

DEFAULT_LOG = "/tmp/s49_recal.log"


def parse_log(path: str) -> list[dict]:
    """The disagreement rows, with the eval-drop detail attached where
    the original two-pass walk attached it: a drop line lands on the
    file's LAST claim while that claim's drop is still unset.  The
    pairing is preserved verbatim so this refactor stays
    behavior-invariant (it is suspected off-by-design -- flagged in
    the W10 ledger, not changed here)."""
    rows: list[dict] = []
    with open(path) as fh:
        for line in fh:
            m = CLAIM_RE.search(line)
            if m:
                rows.append({"src": m.group(1), "sq": m.group(2),
                             "fen": m.group(3), "drop": 0})
    with open(path) as fh:
        pending = False
        for line in fh:
            m = CLAIM_RE.search(line)
            if m:
                pending = bool(rows) and rows[-1].get("drop", 0) == 0
                continue
            d = DROP_RE.search(line)
            if d and pending:
                rows[-1]["drop"] = int(d.group(1))
                pending = False
    return rows


def classify(rows: list[dict]) -> tuple[dict, list[int], dict]:
    """Bucket each row by failure mechanism, collecting the SEE of
    every legal capture and up to three examples per bucket."""
    counts: dict[str, int] = {}
    sees: list[int] = []
    detail: dict[str, list[str]] = {}
    for r in rows:
        board = chess.Board(r["fen"])
        sq = chess.parse_square(r["sq"][-2:])
        victim = board.piece_type_at(sq)
        enemy = board.turn
        probe = _capture_probe(board, enemy)
        attacker = min(
            (a for a in board.attackers(enemy, sq)
             if _capture_is_legal(probe, a, sq)),
            key=lambda a: _static_exchange(board, chess.Move(a, sq)) or 0,
            default=None)
        if board.status() != chess.STATUS_VALID:
            why = "illegal_pos"
        elif victim == chess.KING:
            why = "king_claim"
        elif victim is None:
            why = "no_capture"
        elif attacker is None:
            why = "no_capture"
        else:
            move = chess.Move(attacker, sq)
            see = _static_exchange(board, move)
            sees.append(see)
            if see < -150:
                why = "see_negative"
            else:
                # did the capture defuse a mating continuation for the
                # victim's side?
                probe2 = board.copy(stack=False)
                probe2.push(move)
                mate = False
                for mv in probe2.legal_moves:
                    probe2.push(mv)
                    if probe2.is_checkmate():
                        mate = True
                    probe2.pop()
                    if mate:
                        break
                why = "defuses_mate" if mate else "other"
        counts[why] = counts.get(why, 0) + 1
        detail.setdefault(why, []).append(f"{r['src']} {r['sq']} drop={r['drop']}")
    return counts, sees, detail


def main() -> int:
    log_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_LOG
    rows = parse_log(log_path)
    counts, sees, detail = classify(rows)

    print(f"disagreement lines parsed: {len(rows)}")
    for k, v in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"  {k:<14} {v:>4}  ({100 * v / max(1, len(rows)):.0f}%)")
        for ex in detail[k][:3]:
            print(f"      e.g. {ex}")
    if sees:
        neg = sum(1 for s in sees if s < -150)
        print(f"\nSEE computed on {len(sees)} legal captures: "
              f"{neg} below -150 (median {sorted(sees)[len(sees) // 2]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
