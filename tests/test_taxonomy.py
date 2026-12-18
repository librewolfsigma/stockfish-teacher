"""W8: the chess.com Game Review taxonomy round.

chess.com's public labels: Brilliant !!, Great !, Best, Excellent,
Good, Book, Forced, Inaccuracy ?!, Mistake ?, Miss x, Blunder ?? --
plus the December 2026 Tricky badge ("a good move or an inaccuracy
that leaves the other player with a difficult decision").  chess.com
publishes prose definitions, not thresholds; the numeric vocabulary
here is THIS project's, documented in config.py (W8 constants) and
pinned by these engine-free tests.

The backbone stays the win% band (best/excellent/good/inaccuracy/
mistake/blunder); apply_context_overlays re-badges a move when the
context earns it, mirroring chess.com's published prose:

- Brilliant: a best-band move that newly offers the opponent real
  material (a sacrifice the engine certifies as sound).
- Great: a best-band move whose second-best alternative is clearly
  worse -- "the only good move".
- Forced: one legal move, or every alternative clearly worse.
- Miss: clearly winning before, no longer winning after.
- Tricky: a good/inaccuracy-band concession whose opponent now faces
  a narrow path (their second-best reply clearly worse than best).
- Book: the move stays inside known opening theory.
"""
from __future__ import annotations

import chess

from teacher.classify import (
    MoveClassification,
    apply_context_overlays,
    classify_move,
    persistent_deficit,
)
from teacher.types import LineEval


def line(cp: int | None = None, mate: int | None = None,
         moves: tuple[str, ...] = ("e2e4",)) -> LineEval:
    return LineEval(moves=[chess.Move.from_uci(m) for m in moves],
                    cp=cp, mate=mate, depth=20)


def base(label: str, before: float = 50.0, after: float = 48.0,
         loss: float = 2.0) -> MoveClassification:
    """A classification whose numbers are consistent with its band."""
    return MoveClassification(label=label, band=label,
                              win_pct_before=before, win_pct_after=after,
                              loss=loss)


QUIET = "4k3/8/8/8/8/8/8/4K3 w - - 0 1"          # nothing to capture
# White Qh5 can take the e5 pawn; d6 defends it: QxP "wins" 900 but
# loses the queen to 100 -- a net +800 offer for Black
QUEEN_TAKES_DEFENDED_PAWN = "4k3/8/3p4/4p2Q/8/8/8/4K3 w - - 0 1"
QUEEN_TOOK_DEFENDED_PAWN = "4k3/8/3p4/4Q3/8/8/8/4K3 b - - 0 1"


def overlay(cls: MoveClassification, *, label_mover=chess.WHITE,
            second_best_before: LineEval | None = None,
            second_best_after: LineEval | None = None,
            best_line_after: LineEval | None = None,
            book_move: bool = False,
            legal_move_count: int | None = None,
            board_before: str = QUIET,
            board_after: str = QUIET,
            played: str = "e2e4"):
    return apply_context_overlays(
        cls,
        played=chess.Move.from_uci(played),
        board_before=chess.Board(board_before),
        board_after=chess.Board(board_after),
        color=label_mover,
        second_best_before=second_best_before,
        second_best_after=second_best_after,
        best_line_after=best_line_after,
        book_move=book_move,
        legal_move_count=legal_move_count,
    )


# ------------------------------------------------------------- the bands
def test_band_split_gives_excellent_its_own_band() -> None:
    # loss ~1.8 win% (cp 0 -> -20): the old "best" noise band is now
    # chess.com's Excellent; loss ~0.45 (cp 0 -> -5) stays best
    result = classify_move(chess.Move.from_uci("d2d4"), line(cp=0),
                           line(cp=-20), chess.WHITE)
    assert result.label == "excellent" and result.band == "excellent"
    result = classify_move(chess.Move.from_uci("d2d4"), line(cp=0),
                           line(cp=-5), chess.WHITE)
    assert result.label == "best"


# ----------------------------------------------------------- brilliant
def test_best_move_whose_sacrifice_sticks_is_brilliant() -> None:
    # the PV is Black's best reply: the pawn takes the queen and the
    # material is NOT regained -- the net swing stays 800 down
    result = overlay(base("best"), board_before=QUEEN_TAKES_DEFENDED_PAWN,
                     board_after=QUEEN_TOOK_DEFENDED_PAWN,
                     played="h5e5",
                     best_line_after=line(cp=-300,
                                          moves=("d6e5",)))
    assert result.label == "brilliant"
    assert result.band == "best", "the backbone band survives the badge"


def test_routine_capture_is_not_brilliant() -> None:
    # W8.1: the first cut (SEE-delta >= 300) called a routine winning
    # capture a sacrifice -- the net-swing walk kills exactly that
    result = overlay(base("best"),
                     board_before="4k3/8/8/4p2Q/8/8/8/4K3 w",
                     board_after="4k3/8/8/4Q3/8/8/8/4K3 b",
                     played="h5e5",
                     best_line_after=line(cp=20, moves=("e8f7",)))
    assert result.label == "best"


def test_excellent_move_offering_material_is_not_brilliant() -> None:
    # chess.com: the brilliant must BE the engine's move -- a near-best
    # sacrifice is a good practical shot, not a certified brilliant
    result = overlay(base("excellent"),
                    board_before=QUEEN_TAKES_DEFENDED_PAWN,
                    board_after=QUEEN_TOOK_DEFENDED_PAWN, played="h5e5")
    assert result.label == "excellent"


def test_best_move_without_a_sacrifice_stays_best() -> None:
    assert overlay(base("best")).label == "best"


# ---------------------------------------------------------------- great
def test_only_good_move_is_great() -> None:
    # the second line is ~9 win% worse for the mover (inside the Great
    # band, below the Forced band): a move worth credit, not a no-brainer
    result = overlay(base("best", before=50.0, loss=0.0),
                     second_best_before=line(cp=-100))
    assert result.label == "great"


def test_close_second_choice_is_not_great() -> None:
    result = overlay(base("best", before=50.0, loss=0.0),
                     second_best_before=line(cp=-10))
    assert result.label == "best"


# --------------------------------------------------------------- forced
def test_single_legal_move_is_forced_whatever_the_band() -> None:
    assert overlay(base("best"), legal_move_count=1).label == "forced"
    assert overlay(base("blunder", after=20.0, loss=30.0),
                   legal_move_count=1).label == "forced"


def test_all_alternatives_clearly_losing_is_forced() -> None:
    # ABSOLUTE, not relative (W8.1): the alternatives leave the mover
    # at ~19% (clearly losing) while the played move is best-band
    result = overlay(base("best", before=50.0, loss=0.0),
                     second_best_before=line(cp=-400),
                     legal_move_count=3)
    assert result.label == "forced"


def test_relative_dominance_alone_is_not_forced() -> None:
    # W8.1: the first cut fired "forced" on 9.3% of real corpus plies
    # -- one clearly-best move in a sharp position is PLAY, not force.
    # The alternative is ~36.5% (worse by 13.5 win% but not losing):
    # that earns Great, never Forced
    result = overlay(base("best", before=50.0, loss=0.0),
                     second_best_before=line(cp=-165),
                     legal_move_count=3)
    assert result.label == "great"


def test_a_blunder_with_alternatives_is_not_rescued_as_forced() -> None:
    result = overlay(base("blunder", after=20.0, loss=30.0),
                     second_best_before=line(cp=-400),
                     legal_move_count=5)
    assert result.label == "blunder"


# ----------------------------------------------------------------- miss
def test_winning_to_not_winning_is_a_miss() -> None:
    result = overlay(base("mistake", before=72.0, after=44.0, loss=28.0))
    assert result.label == "miss"
    assert result.band == "mistake"


def test_not_clearly_winning_is_not_a_miss() -> None:
    result = overlay(base("mistake", before=55.0, after=44.0, loss=11.0))
    assert result.label == "mistake"


# --------------------------------------------------------------- tricky
def test_concession_leaving_a_narrow_path_is_tricky() -> None:
    # the mover concedes (good band, loss 4); the opponent's best is
    # worth 54 for them, their second-best ~33: one narrow path
    result = overlay(base("good", before=50.0, after=46.0, loss=4.0),
                     second_best_after=line(cp=190),
                     label_mover=chess.WHITE)
    assert result.label == "tricky"
    assert result.band == "good"


def test_easy_reply_is_not_tricky() -> None:
    result = overlay(base("good", before=50.0, after=46.0, loss=4.0),
                     second_best_after=line(cp=-30))
    assert result.label == "good"


def test_blunder_is_never_tricky() -> None:
    result = overlay(base("blunder", after=20.0, loss=30.0),
                     second_best_after=line(cp=-350))
    assert result.label == "blunder"


# ----------------------------------------------------------------- book
def test_theory_move_is_book_whatever_the_engine_says() -> None:
    assert overlay(base("blunder", after=20.0, loss=30.0),
                   book_move=True).label == "book"
    assert overlay(base("best"), book_move=True).label == "book"


# ------------------------------------------------- the deficit walk
def test_deficit_walk_reads_a_stuck_sacrifice() -> None:
    # 1.Qxe5 dxe5 and the queen is never regained: the queen for the
    # pawn -- the NET swing is +700 (before) -> -100 (after) = 800
    before = chess.Board(QUEEN_TAKES_DEFENDED_PAWN)
    after = chess.Board(QUEEN_TOOK_DEFENDED_PAWN)
    got = persistent_deficit(before, after, line(cp=-300,
                                                 moves=("d6e5",)),
                             chess.WHITE)
    assert got == 800


def test_deficit_walk_is_zero_for_a_routine_capture() -> None:
    # W8.1: the first cut (SEE-delta) called a routine winning capture
    # a sacrifice -- 2.2% of real plies.  Taking a BARE pawn ends the
    # sequence BETTER than it started: net swing 0, stays best
    before = chess.Board("4k3/8/8/4p2Q/8/8/8/4K3 w")
    after = chess.Board("4k3/8/8/4Q3/8/8/8/4K3 b")
    got = persistent_deficit(before, after, line(cp=20,
                                                 moves=("e8f7",)),
                             chess.WHITE)
    assert got == 0


def test_deficit_walk_is_zero_for_a_won_trade() -> None:
    # BxN pxB: the mover ends -20 net (bishop 320 vs knight 300) --
    # well under the brilliant threshold, and the swing is NEGATIVE
    # (better than start), clamped to a small non-sacrifice number
    before = chess.Board("4k3/4p3/3p1n2/6B1/8/8/8/4K3 w")
    after = chess.Board("4k3/4p3/3p1B2/8/8/8/8/4K3 b")
    got = persistent_deficit(before, after, line(cp=20,
                                                 moves=("e7f6",)),
                             chess.WHITE)
    assert got == 20  # 320 lost vs 300 gained: not a sacrifice


def test_deficit_walk_is_zero_without_a_line() -> None:
    before = chess.Board(QUEEN_TAKES_DEFENDED_PAWN)
    after = chess.Board(QUEEN_TOOK_DEFENDED_PAWN)
    assert persistent_deficit(before, after, None, chess.WHITE) == 0


def test_throwing_the_queen_stays_a_blunder_not_a_miss() -> None:
    # chess.com: a Miss is a missed WIN that leaves the game roughly
    # balanced; a move that makes you clearly WORSE is a blunder, even
    # from a winning position
    result = overlay(base("blunder", before=72.0, after=18.0, loss=54.0))
    assert result.label == "blunder"


def test_book_detection_is_move_level() -> None:
    # the book badge must end where theory ends, not stick to the
    # whole game once an opening was detected (the earlier pinned
    # "data hole" at 2.Bc4 Nc6 closed when the W8 parse fix made the
    # bundled table actually load: a named line covers that ply too)
    from teacher.openings import is_book_move
    assert is_book_move(["e4", "e5"])
    assert is_book_move(["e4", "e5", "Bc4"])
    assert is_book_move(["e4", "e5", "Nf3", "Nc6"])
    assert is_book_move(["e4", "e5", "Bc4", "Nc6"])
    assert not is_book_move(["e4", "e5", "Bc4", "Nc6", "Qxf7+"])
    assert not is_book_move(["e4", "e5", "Bc4", "Nc6", "Qxf7+", "Kxf7"])
