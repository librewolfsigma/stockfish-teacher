"""Turn engine data + verified facts into the review output format.

For every move:
    Move 12... Nxe4?? (blunder)
    What happened: <1-2 verified causes>
    Why it matters: <consequence along the engine line, shown in SAN>
    Better: <best move> because <verified fact>

Mistakes, inaccuracies and blunders get the full block; best/good moves are
labelled only.  Every sentence comes from templates.py filled with Facts —
nothing is free-form.
"""
from __future__ import annotations

import io
import os
from dataclasses import dataclass, field

import chess
import chess.pgn

from .config import (ADAPTIVE_TIME_MULTIPLIER, PIECE_VALUES, REVIEW_MULTI_PV,
                     REVIEW_TIME_S)
from .cache import AnalysisCache
from concurrent.futures import ThreadPoolExecutor
from queue import Queue
import threading

from .classify import (MoveClassification, apply_context_overlays,
                       classify_move, line_win_percent)
from .consequence import (ConsequenceProber, ProbePool, RecordingEval,
                          gate_fork_facts, gate_hanging_facts,
                          gate_trapped_facts, MATE_CP)
from .engine import Engine, find_stockfish
from .openings import is_book_move
from .features import DANGER_KINDS, collect_facts, is_danger_for, sort_facts
from .features.positional import positional_reasons
from .features.structure import detect as structure_detect
from .templates import KIND_TEMPLATES
from .guard import escalate_if_needed, near_boundary
from .templates import (
    _join,
    BETTER,
    BIGGEST_DROP_MOMENT,
    HEADLINE,
    HEADLINE_NONE,
    LABEL_MARKS,
    LEVEL_STAKE,
    MISSED_BEST_MATE,
    MISSED_HANGING,
    MISSED_MATE_MOMENT,
    MISSED_MATE_SENTENCE,
    MOVE_HEADER,
    REVIEW_TAIL,
    WALKED_INTO_MATE_SENTENCE,
    WALKED_MATE_MOMENT,
    WHAT_HAPPENED,
    WHY_IT_MATTERS,
    eval_level,
    render_fact,
    render_positional_reason,
)
from .types import Analysis, Fact, LineEval

# labels that get the full What happened / Why it matters / Better
# block (W8: "miss" joins the family); a tricky-inaccuracy is caught by
# the BAND check in classification_blocks, so the badge never hides
# the block
FULL_BLOCK_LABELS = ("inaccuracy", "mistake", "blunder", "miss")


def classification_blocks(cls: MoveClassification) -> bool:
    """Whether this classification merits the full What happened /
    Why it matters / Better block (export.py uses the same rule).

    book and forced never block (chess.com passes no judgement on
    theory, and a move with no reasonable alternative deserves no
    blame); a tricky-inaccuracy still blocks through its BAND -- the
    concession happened, the badge only explains its shape."""
    if cls.label in ("book", "forced"):
        return False
    return (cls.label in FULL_BLOCK_LABELS
            or cls.band in FULL_BLOCK_LABELS
            or cls.missed_mate or cls.walked_into_mate)

# facts that quantify the mistake or name the ignored threat are causes by
# definition; every other fact must touch the played move or the reply
ALWAYS_CAUSAL_KINDS = {"material_change", "material_balance", "mate_threat"}


def causal_squares(played: chess.Move | None, reply: chess.Move | None) -> set[int]:
    """Squares a fact must touch to count as a cause of `played`: the
    played move's from/to squares and the immediate refutation's from/to."""
    relevant: set[int] = set()
    if played is not None:
        relevant.add(played.from_square)
        relevant.add(played.to_square)
    if reply is not None:
        relevant.add(reply.from_square)
        relevant.add(reply.to_square)
    return relevant


def fact_is_causal(fact: Fact, relevant: set[int]) -> bool:
    """The shared relevance rule (used by the explanation pipeline AND the
    cross-game pattern report, so both count the same causes): facts of an
    always-causal kind, board-wide facts without squares, and facts whose
    squares touch the played move or its refutation."""
    return (fact.kind in ALWAYS_CAUSAL_KINDS
            or not fact.squares
            or relevant.intersection(fact.squares))


def analyse_cached(
    engine: Engine,
    cache: AnalysisCache | None,
    board: chess.Board,
    *,
    time_s: float = REVIEW_TIME_S,
    depth: int | None = None,
    multipv: int = 1,
) -> Analysis:
    """engine.analyse, but first consulting the cache.

    The key carries the engine's identity: an entry written by one engine
    build must never be served to another (labels flip between builds)."""
    key = AnalysisCache.key_for(board.fen(), time_s=time_s, depth=depth,
                                multipv=multipv, engine=engine.identity())
    if cache is not None:
        cached = cache.get(key)
        if cached is not None:
            return cached
    analysis = engine.analyse(board, time_s=time_s, depth=depth, multipv=multipv)
    if cache is not None:
        cache.put(key, analysis)
    return analysis


# fact kinds that mark a position as tactically loaded -- where a shallow
# search is most dangerous; used by the opt-in adaptive analysis time
TACTICAL_FACT_KINDS = {"hanging", "mate_in_1", "mate_threat", "fork", "trapped"}


def _analysis_time(facts: list[Fact], base_time_s: float, adaptive: bool) -> float:
    """Per-position analysis time.  With adaptive on, tactically loaded
    positions get ADAPTIVE_TIME_MULTIPLIER times longer."""
    if not adaptive:
        return base_time_s
    loaded = any(f.kind in TACTICAL_FACT_KINDS for f in facts)
    return base_time_s * (ADAPTIVE_TIME_MULTIPLIER if loaded else 1.0)


@dataclass
class ReviewEntry:
    """Everything known about one played move, plus its rendered text."""

    ply: int
    move_number: int
    is_black: bool
    san: str
    color: chess.Color
    fen_before: str
    fen_after: str
    best_line_before: LineEval | None
    best_line_after: LineEval | None
    classification: MoveClassification
    facts: list[Fact] = field(default_factory=list)
    what_happened: list[str] = field(default_factory=list)
    why_it_matters: str | None = None
    better: str | None = None
    escalated: bool = False  # eval-instability guard re-checked this move

    def header(self) -> str:
        dots = "..." if self.is_black else "."
        mark = LABEL_MARKS.get(self.classification.label, "")
        return MOVE_HEADER.format(number=self.move_number, dots=dots,
                                  san=self.san + mark, label=self.classification.label)

    def render(self) -> str:
        lines = [self.header()]
        if self.what_happened or self.why_it_matters or self.better:
            if self.what_happened:
                lines.append(WHAT_HAPPENED.format(summary=" ".join(self.what_happened)))
            if self.why_it_matters:
                lines.append(WHY_IT_MATTERS.format(consequence=self.why_it_matters))
            if self.better:
                lines.append(self.better)
        return "\n".join(lines)


def _best_move_reason(
    board: chess.Board,
    best_move: chess.Move,
    color: chess.Color,
    facts_before: list[Fact],
    best_line: LineEval,
) -> str:
    """A verified reason why `best_move` is the engine's choice."""
    opponent = not color
    # 1) it mates in one
    for fact in facts_before:
        if fact.kind == "mate_in_1" and fact.side == color and fact.data["uci"] == best_move.uci():
            return f"it mates in one ({fact.data['san']})"
    # 2) it captures a piece of the opponent that is hanging
    if board.is_capture(best_move):
        target = chess.square_name(best_move.to_square)
        for fact in facts_before:
            if (fact.kind == "hanging" and fact.side == opponent
                    and fact.data["square"] == target):
                return f"it wins the {fact.data['piece']} on {target}, which is hanging"
    after_board = board.copy()
    after_board.push(best_move)
    after_facts = collect_facts(after_board)
    # 3) it defuses the opponent's mate threat (re-verified after the move)
    threats = [f for f in facts_before if f.kind == "mate_threat" and f.side == opponent]
    if threats and not any(f.kind == "mate_threat" for f in after_facts):
        return f"it stops {threats[0].data['san']}"
    # 4) it creates a mate threat of its own (the fact is verified: with a
    # pass the threat move mates)
    own_threats = [f for f in after_facts
                   if f.kind == "mate_threat" and f.side == color]
    if own_threats:
        return f"it threatens {own_threats[0].data['san']}"
    # 5) it saves one of the reader's attacked pieces
    own_hanging = sorted(
        (f for f in facts_before if f.kind == "hanging" and f.side == color),
        key=lambda f: -PIECE_VALUES[
            chess.Piece.from_symbol(f.pieces[0]).piece_type],
    )
    for fact in own_hanging:
        sq = fact.data["square"]
        if not any(f.kind == "hanging" and f.side == color
                   and f.data["square"] == sq for f in after_facts):
            if best_move.from_square == chess.parse_square(sq):
                return f"it moves the attacked {fact.data['piece']} away from {sq}"
            return f"it saves the attacked {fact.data['piece']} on {sq}"
    # 6) it forks the opponent with the piece it just moved
    to_sq = chess.square_name(best_move.to_square)
    for fact in after_facts:
        if (fact.kind == "fork" and fact.side == color
                and fact.data["square"] == to_sq):
            return f"it forks the {_join(fact.data['targets'])}"
    # 7) it brings more attackers to an opponent piece than can defend it
    already = {f.data["square"] for f in facts_before
               if f.kind == "hanging" and f.side == opponent}
    newly = sorted(
        (f for f in after_facts
         if f.kind == "hanging" and f.side == opponent
         and f.data["square"] not in already),
        key=lambda f: -PIECE_VALUES[
            after_board.piece_at(chess.parse_square(f.data["square"])).piece_type],
    )
    if newly:
        fact = newly[0]
        n = fact.data["defender_count"]
        state = ("which is undefended" if n == 0
                 else f"defended by only {n} piece{'s' if n != 1 else ''}")
        return f"it attacks the {fact.data['piece']} on {fact.data['square']}, {state}"
    # 8) verified positional reasons for a quiet move (pure detectors, in
    # their fixed priority order: castling, outpost, rook_open_file,
    # passed_pawn_push, pawn_lever, development, mobility_gain,
    # king_activity); at most two, joined with " and "
    reasons = positional_reasons(board, best_move)[:2]
    if reasons:
        return " and ".join(render_positional_reason(f) for f in reasons)
    # 8b) verified structure facts about the engine's move itself (static
    # detectors on the already-pushed move -- no engine calls); the
    # benefit kinds double as Better-reasons for quiet engine moves
    for fact in structure_detect(after_board, best_move):
        if fact.kind in ("knight_outpost", "centralization",
                         "rook_to_open_file"):
            return KIND_TEMPLATES[fact.kind].format(**fact.data)
    # 9) fallback: the engine's own evaluation (a verified number)
    pct = line_win_percent(best_line, color)
    return f"it is the engine's top choice (win chance {pct:.0f}%)"


def _missed_opportunity(
    board: chess.Board,
    played: chess.Move,
    best_move: chess.Move,
    color: chess.Color,
    facts_before: list[Fact],
) -> str | None:
    """'You missed that ...' when the played move is not the engine's best
    and the best move mates or wins hanging material -- both verified by
    facts the detectors already produce; None otherwise."""
    if played == best_move:
        return None
    opponent = not color
    for fact in facts_before:
        if (fact.kind == "mate_in_1" and fact.side == color
                and fact.data["uci"] == best_move.uci()):
            return MISSED_BEST_MATE.format(san=fact.data["san"])
    if board.is_capture(best_move):
        target = chess.square_name(best_move.to_square)
        for fact in facts_before:
            if (fact.kind == "hanging" and fact.side == opponent
                    and fact.data["square"] == target):
                return MISSED_HANGING.format(piece=fact.data["piece"], square=target)
    return None


def review_pgn(
    pgn_text: str,
    engine: Engine,
    cache: AnalysisCache | None = None,
    time_s: float = REVIEW_TIME_S,
    adaptive: bool = False,
    guard_on: bool = True,
    depth: int | None = None,
) -> list[ReviewEntry]:
    """Label every move of the first game in `pgn_text` and explain mistakes."""
    return review_pgn_all(pgn_text, engine, cache=cache, time_s=time_s,
                          adaptive=adaptive, guard_on=guard_on,
                          depth=depth)[0]


def _collect_review_positions(pgn_text: str, time_s: float,
                              adaptive: bool, depth: int | None,
                              ) -> list[tuple[chess.Board, float]]:
    """Every distinct position a review will analyse, with its budget:
    the same walk _review_game uses (the before-position of every move
    plus the final after-position), deduplicated by cache key."""
    stream = io.StringIO(pgn_text)
    positions: list[tuple[chess.Board, float]] = []
    seen: set[tuple[str, float, int | None]] = set()

    def add(board: chess.Board) -> None:
        budget = _analysis_time(collect_facts(board), time_s, adaptive)
        key = (board.fen(), budget, depth)
        if key not in seen:
            seen.add(key)
            positions.append((board.copy(stack=False), budget))

    while True:
        game = chess.pgn.read_game(stream)
        if game is None:
            break
        board = game.board()
        pushed = False
        for node in game.mainline():
            add(board)
            board.push(node.move)
            pushed = True
        if pushed:  # the last move's "after"
            add(board)
    return positions


def _prefill_cache(positions: list[tuple[chess.Board, float]],
                   cache: AnalysisCache, template: Engine,
                   depth: int | None, workers: int) -> None:
    """Phase A of W8.1: analyse every position once across `workers`
    engine processes (each worker thread owns its own Stockfish
    subprocess -- the parallelism is real multiprocess, at the engine
    level).  The review itself stays serial: it only replays this
    cache, so the output cannot drift from the serial path."""
    workers = max(1, workers)
    free: Queue = Queue()
    engines: list[Engine] = []
    lock = threading.Lock()
    for _ in range(workers):
        eng = Engine(path=template._path)
        eng.__enter__()
        with lock:
            engines.append(eng)
        free.put(eng)

    def work(board_budget: tuple[chess.Board, float]) -> None:
        board, budget = board_budget
        eng = free.get()
        try:
            analyse_cached(eng, cache, board, time_s=budget, depth=depth,
                           multipv=REVIEW_MULTI_PV)
        finally:
            free.put(eng)

    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(work, positions))
    finally:
        for eng in engines:
            try:
                eng.__exit__(None, None, None)
            except Exception:
                pass  # a worker's exit must never mask the review itself


def _new_probe_engine():
    """S49.1: the probe factory — an ENTERED engine (an unentered
    Engine raises on analyse(); every probe failed silently until the
    S50 fail-closed gate exposed it).  Module-level so the serial
    prober, the W6 probe pool and the tests share one patch point."""
    probe_engine = Engine(find_stockfish())
    probe_engine.__enter__()
    return probe_engine


def _dry_gate(facts: list, position: chess.Board, record: RecordingEval) -> None:
    """The gates in dry mode (W6): the same chained calls as `_gate`,
    verdicts discarded, every board the gates would probe recorded."""
    kept, _dropped = gate_hanging_facts(facts, position, record)
    kept, _dropped = gate_fork_facts(kept, position, record)
    kept, _dropped = gate_trapped_facts(kept, position, record)


def _collect_probe_tasks(pgn_text: str, engine: Engine, cache: AnalysisCache,
                         time_s: float, adaptive: bool,
                         depth: int | None) -> list[chess.Board]:
    """W6: every board the consequence gates will probe, collected by
    a dry pass over the SAME walk `_review_game` gates — the
    before-facts of every ply plus the after-facts of every ply.  The
    after-facts need the analysis line; it replays from the cache
    (warm after the W8.1 prefill — zero live engine calls on the
    covered keys).  The escalation path is deliberately NOT
    replicated: a position the real walk escalates may ask for a
    probe the dry pass did not record, and the walk's dict-miss
    fallback probes it live — correctness is the fallback's job; the
    preflight is an accelerator, never an authority."""
    record = RecordingEval()
    stream = io.StringIO(pgn_text)
    while True:
        game = chess.pgn.read_game(stream)
        if game is None:
            break
        board = game.board()
        for node in game.mainline():
            _dry_gate(collect_facts(board), board, record)
            board_before = board.copy(stack=False)
            board.push(node.move)
            budget = _analysis_time(collect_facts(board), time_s, adaptive)
            analysis = analyse_cached(engine, cache, board,
                                      time_s=budget, depth=depth,
                                      multipv=REVIEW_MULTI_PV)
            _dry_gate(collect_facts(board, line=analysis.lines[0],
                                    before=board_before, played=node.move),
                      board, record)
    return record.boards


def _probe_preflight(pgn_text: str, engine: Engine, cache: AnalysisCache,
                     time_s: float, adaptive: bool, depth: int | None,
                     workers: int) -> dict[str, int | None] | None:
    """Pre-measure every consequence probe in ONE parallel batch (the
    W6 perf round — the W5 measurement put ~2/3 of the review wall on
    the serial probes).  Returns {fen: cp} — or None when the corpus
    asks for no probes at all, in which case no probe engine boots."""
    boards = _collect_probe_tasks(pgn_text, engine, cache, time_s,
                                  adaptive, depth)
    if not boards:
        return None
    pool = ProbePool(_new_probe_engine, size=workers)
    try:
        evals = pool.eval_batch(boards)
    finally:
        pool.close()
    return {b.fen(): cp for b, cp in zip(boards, evals)}


def review_pgn_all(
    pgn_text: str,
    engine: Engine,
    cache: AnalysisCache | None = None,
    time_s: float = REVIEW_TIME_S,
    adaptive: bool = False,
    guard_on: bool = True,
    depth: int | None = None,
    workers: int = 1,
) -> list[list[ReviewEntry]]:
    """Label every move of EVERY game in `pgn_text`, one entry list per game
    (a PGN file may contain many games).  Raises ValueError when the text
    holds no game at all.

    With workers > 1 (W8.1) every distinct position is pre-analysed
    once across that many engine processes and the review then runs as
    the unchanged serial walk replaying the cache -- the output is
    byte-identical to the serial path by construction (pinned by the
    tests/test_parallel_review.py property test)."""
    stream = io.StringIO(pgn_text)
    cache = cache if cache is not None else AnalysisCache()
    if workers > 1:
        _prefill_cache(_collect_review_positions(pgn_text, time_s,
                                                 adaptive, depth),
                       cache, engine, depth, workers)
    # W6: pre-measure the consequence probes in ONE parallel batch
    # (the same `workers` size as the prefill); the kill-switch skips
    # it, and a corpus with no gated claims boots no probe engine
    probe_evals: dict[str, int | None] | None = None
    if workers > 1 and os.environ.get("TEACHER_NO_CONSEQUENCE") != "1":
        probe_evals = _probe_preflight(pgn_text, engine, cache, time_s,
                                       adaptive, depth, workers)
    reviews: list[list[ReviewEntry]] = []
    while True:
        game = chess.pgn.read_game(stream)
        if game is None:
            break
        reviews.append(_review_game(game, engine, cache, time_s=time_s,
                                    adaptive=adaptive, guard_on=guard_on,
                                    depth=depth, probe_evals=probe_evals))
    if not reviews:
        raise ValueError("no game found in PGN text")
    if not any(reviews):
        # header-only PGN (or only no-move games): say so instead of
        # returning empty entry lists that downstream surfaces would have
        # to crash on (audit items 16/31)
        raise ValueError("no game with moves found in PGN text "
                         "(the PGN is header-only or empty)")
    return reviews


def _review_game(
    game: chess.pgn.Game,
    engine: Engine,
    cache: AnalysisCache,
    time_s: float,
    adaptive: bool = False,
    guard_on: bool = True,
    depth: int | None = None,
    probe_evals: dict[str, int | None] | None = None,
) -> list[ReviewEntry]:
    """Label every move of one already-parsed game and explain mistakes.

    `probe_evals` (W6): the preflight's {fen: cp} — the parallel path
    answers the gates' probes from it and falls back to the live
    serial prober on a miss; None keeps the pure serial behavior."""
    board = game.board()
    entries: list[ReviewEntry] = []

    # W1.7 (S49): hanging claims are consequence-gated — a claim survives
    # unless PLAYING the capture is a catastrophe for the attacker (the
    # fixed audit's capture-safety semantics, depth 12, the oracle's own
    # tolerance).  TEACHER_NO_CONSEQUENCE=1 is the kill-switch (the
    # TEACHER_NO_STRUCTURE precedent).
    consequence_on = os.environ.get("TEACHER_NO_CONSEQUENCE") != "1"
    # S49.1: ONE probe engine per game (boot-per-probe was the CI cost
    # regression), recreated once on death, wedged probes bounded by a
    # thread timeout — and never the review's main engine
    # the factory must return an ENTERED engine: eval_cp probes run
    # directly on the object, and an unentered Engine raises on
    # analyse() — every probe failed since S49.1 (the neutral-keep
    # masked it; the S50 fail-closed gate exposed it as wholesale
    # probe_unavailable drops)
    prober = ConsequenceProber(_new_probe_engine)

    def _eval_after(board: chess.Board) -> int:
        # W6: the preflight dict answers first (the pool probed the
        # same factory's engines at the same depth — S49.2 holds); a
        # stored None is a measured-unmeasurable and fails closed
        # right here; a miss (the escalation path the dry pass does
        # not replicate) falls back to the live serial probe — the
        # fallback IS the old behavior
        if probe_evals is not None:
            fen = board.fen()
            if fen in probe_evals:
                return probe_evals[fen]
        return prober.eval_cp(board)

    def _gate(facts: list, position: chess.Board, analysis) -> list:
        if not consequence_on:
            return facts
        # S49.2: the gate measures before AND after with the SAME probe
        # engine at the oracle's depth — the review's own analysis is
        # time-based and weaker, and mixing the two produced spurious
        # catastrophes on the engine's own best moves
        kept, _dropped = gate_hanging_facts(facts, position, _eval_after)
        # W1.6: fork claims get the same treatment, mirroring the
        # oracle's verdict definition (best-value capture, deep swing)
        kept, _dropped_fork = gate_fork_facts(kept, position, _eval_after)
        # W1.8: trapped claims join the gate family — the S52 audit's
        # trapped disagreement family is the poisoned capture (the
        # "trapped" piece's capture is a mistake for the attacker, so
        # the piece is defended by a trap); the gate mirrors the
        # oracle's capture-safety verdict, same tolerance
        kept, _dropped_trapped = gate_trapped_facts(kept, position,
                                                    _eval_after)
        return kept

    sans: list[str] = []  # the game's SAN sequence, for book detection
    for ply, node in enumerate(game.mainline()):
        move = node.move
        fen_before = board.fen()
        board_before = board.copy(stack=False)
        facts_before = collect_facts(board)
        before = analyse_cached(engine, cache, board,
                                time_s=_analysis_time(facts_before, time_s, adaptive),
                                depth=depth, multipv=REVIEW_MULTI_PV)
        facts_before = _gate(facts_before, board, before)
        san = board.san(move)
        sans.append(san)
        color = board.turn
        move_number = board.fullmove_number
        is_black = color == chess.BLACK
        best_line = before.lines[0]
        best_move = best_line.moves[0] if best_line.moves else None
        reason = ""
        best_san = None
        missed = None
        if best_move is not None:
            best_san = board.san(best_move)
            reason = _best_move_reason(board, best_move, color, facts_before, best_line)
            missed = _missed_opportunity(board, move, best_move, color, facts_before)

        board.push(move)
        # the "after" analysis IS move n+1's "before" analysis: it uses the
        # same position-derived time budget (adaptive mode gives tactically
        # loaded positions the multiplied budget here too), so the cache key
        # matches and each position costs exactly ONE engine call
        after = analyse_cached(
            engine, cache, board,
            time_s=_analysis_time(collect_facts(board), time_s, adaptive),
            depth=depth, multipv=REVIEW_MULTI_PV)
        classification = classify_move(move, best_line, after.lines[0], color,
                                       board_after=board)
        escalated = False
        if guard_on:
            shallow_label = classification.label
            classification, deep_before, deep_after, escalated = escalate_if_needed(
                board_before, board, move, color, engine, cache, classification)
            if escalated:
                # the deep search is the authority for quoted numbers; the
                # Better move and its reason are ALWAYS re-derived from the
                # deep best line — not only when the label changed (a
                # same-label deep re-check can still pick a different best
                # move; mixing shallow Better text with deep quoted lines
                # would be a provenance bug)
                best_line = deep_before.lines[0]
                after = deep_after
                if best_line.moves:
                    deep_best = best_line.moves[0]
                    best_san = board_before.san(deep_best)
                    reason = _best_move_reason(board_before, deep_best, color,
                                               facts_before, best_line)
                    missed = _missed_opportunity(board_before, move, deep_best,
                                                 color, facts_before)

        # W8: the chess.com context overlays (brilliant / great /
        # book / forced / miss / tricky) re-badge the band the --
        # possibly deep -- numbers produced.  The second lines come
        # from this walk's multipv=2 analyses; the deep re-check stays
        # multipv=1, so an escalated move gets no tricky badge (the
        # deep numbers are the authority there, not the badge).
        classification = apply_context_overlays(
            classification,
            played=move, board_before=board_before, board_after=board,
            color=color,
            second_best_before=(before.lines[1] if len(before.lines) > 1
                                else None),
            second_best_after=(after.lines[1] if len(after.lines) > 1
                               else None),
            best_line_after=after.lines[0],
            book_move=is_book_move(sans),  # sans already contains `san`
            legal_move_count=board_before.legal_moves.count(),
        )

        facts_after = collect_facts(board, line=after.lines[0],
                                    before=board_before, played=move)
        facts_after = _gate(facts_after, board, after)
        entry = ReviewEntry(
            ply=ply, move_number=move_number, is_black=is_black, san=san,
            color=color, fen_before=fen_before, fen_after=board.fen(),
            best_line_before=best_line, best_line_after=after.lines[0],
            classification=classification, facts=facts_after,
            escalated=escalated,
        )
        _fill_block(entry, board, after, best_san, reason, played=move, missed=missed)
        entries.append(entry)
    prober.close()
    return entries


def _fill_block(
    entry: ReviewEntry,
    board_after: chess.Board,
    after: Analysis,
    best_san: str | None,
    reason: str,
    played: chess.Move | None = None,
    missed: str | None = None,
) -> None:
    """Fill What happened / Why it matters / Better for weak moves."""
    color = entry.color
    weak = classification_blocks(entry.classification)
    flagged = entry.classification.missed_mate or entry.classification.walked_into_mate
    if not (weak or flagged):
        return
    refutation = after.lines[0]
    relevant = causal_squares(
        played,
        refutation.moves[0] if refutation.moves else None,
    )
    causes = [f for f in entry.facts if fact_is_causal(f, relevant)]
    dangers = sort_facts(
        f for f in causes
        if f.kind in DANGER_KINDS and is_danger_for(f, color)
    )
    sentences = [render_fact(f, color) for f in dangers[:2]]
    missed_mate_text = None
    if entry.classification.missed_mate:
        mate_line = entry.best_line_before
        if mate_line is not None and mate_line.mate is not None:
            missed_mate_text = MISSED_MATE_SENTENCE.format(
                side_name="You",
                san=f"mate in {abs(mate_line.mate)}",
            )
            sentences.insert(0, missed_mate_text)
    if entry.classification.walked_into_mate:
        mate_line = entry.best_line_after
        if mate_line is not None and mate_line.mate is not None:
            opponent = "White" if color == chess.BLACK else "Black"
            sentences.insert(0, WALKED_INTO_MATE_SENTENCE.format(
                opponent_name=opponent,
                san=f"mate in {abs(mate_line.mate)}",
            ))
    if missed is not None:
        # the verified missed fact leads, before any structural fact (the
        # separate forced-mate sentence would repeat it), and "What
        # happened" shows at most two facts
        sentences = [missed] + [s for s in sentences if s != missed_mate_text][:1]
    if not sentences:
        # e.g. a queen sacrifice-ish blunder with no static danger fact:
        # quote the verified material change along the engine line
        material = sort_facts(f for f in entry.facts if f.kind == "material_change")
        losing = [f for f in material if f.side != color]
        if losing:
            sentences.append(render_fact(losing[0], color))
    entry.what_happened = sentences

    if entry.classification.label in FULL_BLOCK_LABELS:
        shown = refutation.moves[:6]
        if shown:
            line_san = board_after.variation_san(shown)
            before_pct = entry.classification.win_pct_before
            after_pct = entry.classification.win_pct_after
            consequence = (
                f"after {line_san} your win chance falls from "
                f"{before_pct:.0f}% to {after_pct:.0f}%"
            )
            losing = [f for f in entry.facts
                      if f.kind == "material_change" and f.side != color]
            if losing:
                consequence += "; " + render_fact(losing[0], color).rstrip(".")
            # A2 stakes: the level wording quotes the mover's VERIFIED win%
            # after the move, and only when the instability guard stood
            # behind those numbers (the move was escalated and re-checked
            # deep, or sits far enough from every boundary that the guard
            # let the shallow numbers stand).  No new engine calls.
            if entry.escalated or not near_boundary(entry.classification.loss):
                consequence += "; " + LEVEL_STAKE.format(
                    level=eval_level(entry.classification.win_pct_after))
            entry.why_it_matters = consequence
        if best_san is not None:
            entry.better = BETTER.format(best_san=best_san, reason=reason)


def _headline_entry(entries: list[ReviewEntry]) -> ReviewEntry | None:
    """The A1 headline selection rule (documented, deterministic):

    1. the first missed mate by ply;
    2. else the first walked-into mate by ply;
    3. else the largest verified win%-loss among weak moves
       (inaccuracy/mistake/blunder), ties broken by the EARLIEST ply;
    4. None when the game has no weak move and no mate flag at all --
       the report then says so honestly instead of inventing a moment."""
    for flag in ("missed_mate", "walked_into_mate"):
        flagged = [e for e in entries if getattr(e.classification, flag)]
        if flagged:
            return flagged[0]
    weak = [e for e in entries if e.classification.label in FULL_BLOCK_LABELS]
    if not weak:
        return None
    return max(weak, key=lambda e: (e.classification.loss, -e.ply))


def headline_text(entries: list[ReviewEntry]) -> str | None:
    """The rendered headline line for a game (None when no major moment)."""
    entry = _headline_entry(entries)
    if entry is None:
        return None
    dots = "..." if entry.is_black else "."
    if entry.classification.missed_mate:
        moment = MISSED_MATE_MOMENT
    elif entry.classification.walked_into_mate:
        moment = WALKED_MATE_MOMENT
    else:
        moment = BIGGEST_DROP_MOMENT.format(
            before=entry.classification.win_pct_before,
            after=entry.classification.win_pct_after)
    return HEADLINE.format(number=entry.move_number, dots=dots, san=entry.san,
                           label=entry.classification.label, moment=moment)


def format_report(entries: list[ReviewEntry]) -> str:
    """Whole-game report: A1 headline first (or the honest no-moment
    line), then the per-move sections, then the A6 drill invitation that
    points at the headline position."""
    if not entries:
        return HEADLINE_NONE
    headline = headline_text(entries)
    blocks: list[str] = []
    if headline is not None:
        blocks.append(headline)
    else:
        blocks.append(HEADLINE_NONE)
    for entry in entries:
        blocks.append(entry.render())
    top = _headline_entry(entries)
    if top is not None:
        blocks.append(REVIEW_TAIL.format(number=top.move_number,
                                         fen=top.fen_before))
    return "\n\n".join(blocks)
