"""Interactive board review: the self-contained upgrade of the static report.

This is the #1 Chessigma experience gap, closed on our terms: ONE .html
file (no server, no external assets, no build step) that embeds a
step-through board per game -- classification chips, win% graph, best-move
and played-move arrows, danger-square marks, and a per-move coach card.
Every sentence on the card is the SAME deterministic text the CLI prints
(`ReviewEntry.render()`), and every arrow/number is re-derivable from the
embedded FENs; nothing is generated at view time.

Safety: the payload travels as JSON inside <script type="application/json">
with every "<" escaped to \\u003c, so user-controlled names/SAN can never
close the script tag; the viewer reads it with JSON.parse and inserts text
via textContent only.  No wall-clock data is embedded, so output stays
deterministic byte-for-byte.
"""
from __future__ import annotations

import json

import chess

from .explain import ReviewEntry

_LABEL_COLORS = {
    "best": "#167d3c", "good": "#3c7d16", "inaccuracy": "#9a7b00",
    "mistake": "#b05e00", "blunder": "#b02020",
}
_WEAK = ("inaccuracy", "mistake", "blunder")


def _sq_name(sq: int) -> str:
    return chess.square_name(sq)


def _arrow(entry: ReviewEntry, uci_move: chess.Move | None) -> dict | None:
    """Arrow endpoints for a move (file/rank 0-7 each, CSS-side maps them)."""
    if uci_move is None:
        return None
    return {"from": _sq_name(uci_move.from_square),
            "to": _sq_name(uci_move.to_square)}


def _line_san(entry: ReviewEntry, max_plies: int = 6) -> str | None:
    """The engine's best line as a SAN continuation string (up to
    `max_plies` plies, then an ellipsis) -- the PV-list row, verbatim
    from the stored LineEval, re-derived from the FEN like everything
    else on the card."""
    line = entry.best_line_before
    if not line or not line.moves:
        return None
    board = chess.Board(entry.fen_before)
    sans: list[str] = []
    for move in line.moves[:max_plies]:
        if move not in board.legal_moves:  # never print a broken line
            break
        sans.append(board.san(move))
        board.push(move)
    if not sans:
        return None
    suffix = " ..." if len(line.moves) > max_plies else ""
    return " ".join(sans) + suffix


def _eval_chip(line) -> str | None:
    """White-POV eval chip like the screenshots' PV list: +0.43 / -1.12 /
    M3 (white mates) / -M3 (black mates).  LineEval stores cp/mate from
    white's point of view, so the sign carries straight over."""
    if line is None:
        return None
    if line.mate is not None:
        sign = "-" if line.mate < 0 else ""
        return f"{sign}M{abs(line.mate)}"
    if line.cp is not None:
        return f"{line.cp / 100:+.2f}"
    return None


def _move_payload(entry: ReviewEntry) -> dict:
    """One move's verified data for the viewer (JSON-serializable)."""
    cls = entry.classification
    best_san = None
    best_arrow = None
    line = entry.best_line_before
    if line and line.moves:
        board = chess.Board(entry.fen_before)
        best_san = board.san(line.moves[0])
        best_arrow = _arrow(entry, line.moves[0])
    played_arrow = _arrow(entry, chess.Board(entry.fen_before).parse_san(entry.san)
                          if entry.san in _legal_sans(entry.fen_before) else None)
    mate_badge = None
    if line is not None and line.mate is not None:
        mate_badge = f"M{abs(line.mate)}"
    marks = [{"sq": _sq_name(sq), "kind": fact.kind}
             for fact in entry.facts for sq in fact.squares]
    coach_what = " ".join(entry.what_happened).strip()
    return {
        "n": entry.move_number,
        "dots": "..." if entry.is_black else ".",
        "san": entry.san,
        "label": cls.label,
        "wb": round(cls.win_pct_before, 1),
        "wa": round(cls.win_pct_after, 1),
        "bestSan": best_san,
        "bestArrow": best_arrow,
        "playedArrow": played_arrow,
        "bestLine": _line_san(entry),
        "bestEval": _eval_chip(line),
        "mate": mate_badge,
        "missedMate": cls.missed_mate,
        "walkedIntoMate": cls.walked_into_mate,
        "marks": marks,
        "kinds": sorted({fact.kind for fact in entry.facts}),
        "what": coach_what,
        "why": entry.why_it_matters or "",
        "better": entry.better or "",
        "escalated": entry.escalated,
        "fenBefore": entry.fen_before,
        "fenAfter": entry.fen_after,
    }


def _legal_sans(fen: str) -> set[str]:
    board = chess.Board(fen)
    return {board.san(m) for m in board.legal_moves}


def game_payload(entries: list[ReviewEntry], headers: dict | None,
                 humans: dict[str, list[dict]] | None = None,
                 clocks: list[str | None] | None = None) -> dict:
    """The JSON-serializable viewer payload for one game.

    `humans` (optional) maps a position FEN to the Lichess-explorer move
    list [{"san": ..., "pct": ...}] baked in at build time.  `clocks`
    (optional) carries the PGN's per-ply %clk values -- embedded only
    when the PGN really has them; the viewer never fabricates clocks."""
    from .accuracy import game_accuracy
    from .explain import _headline_entry
    moves = [_move_payload(e) for e in entries]
    # A1 in the viewer: the game's most instructive moment carries the
    # star -- the SAME deterministic selection rule the report headline
    # uses; no moment exists when the game has no major verified event.
    headline = _headline_entry(entries)
    for entry, move in zip(entries, moves):
        if headline is not None and entry is headline:
            move["moment"] = True
    if humans:
        for entry, move in zip(entries, moves):
            got = humans.get(entry.fen_before)
            if got:
                move["humans"] = got
    if clocks:
        for move, clk in zip(moves, clocks):
            if clk:
                move["clk"] = clk
    payload: dict = {
        "moves": moves,
        "accuracy": round(game_accuracy(entries), 1) if entries else 0.0,
    }
    if headers:
        payload["white"] = str(headers.get("White", "?"))
        payload["black"] = str(headers.get("Black", "?"))
        payload["whiteElo"] = str(headers.get("WhiteElo", ""))
        payload["blackElo"] = str(headers.get("BlackElo", ""))
        payload["result"] = str(headers.get("Result", "*"))
    return payload


def _json_embed(data: dict) -> str:
    """JSON safe for inline <script type="application/json"> embedding."""
    return json.dumps(data, ensure_ascii=True).replace("<", "\\u003c")


_BOARD_CSS = """
.brv { border: 1px solid var(--line); border-radius: .5rem;
       padding: .75rem; margin: 1rem 0; background: var(--card); }
.brv .pcards { display: flex; flex-wrap: wrap; gap: .5rem; margin-bottom: .5rem; }
.brv .pcard { background: #fff; border: 1px solid var(--line);
              border-radius: .4rem; padding: .25rem .6rem; font-size: .9rem; }
.brv .layout { display: flex; flex-wrap: wrap; gap: .75rem; }
.brv .bcol { flex: 1 1 20rem; min-width: 16rem; max-width: 36rem; }
.brv .ccol { flex: 1 1 14rem; min-width: 14rem; }
.brv .bwrap { position: relative; max-width: 100%; }
.brv svg.board { width: 100%; height: auto; display: block;
                 border-radius: .3rem; }
.brv .nav { display: flex; gap: .35rem; margin: .5rem 0; flex-wrap: wrap; }
.brv .nav button { padding: .3rem .7rem; border: 1px solid var(--line);
                   background: #fff; border-radius: .4rem; cursor: pointer;
                   font-size: .95rem; }
.brv .nav button:hover { background: #eef1f4; }
.brv .strip { display: flex; flex-wrap: wrap; gap: .25rem; margin-top: .5rem; }
.brv .strip button { border: 1px solid var(--line); background: #fff;
                     border-radius: .3rem; padding: .1rem .35rem;
                     cursor: pointer; font-size: .8rem; }
.brv .strip button.cur { outline: 2px solid #e0a800; background: #fff7df; }
.brv .coach { background: #fff; border: 1px solid var(--line);
              border-radius: .5rem; padding: .6rem .75rem; margin-bottom: .6rem; }
.brv .coach .lbl { display: inline-block; color: #fff; border-radius: .3rem;
                   padding: .05rem .45rem; font-size: .8rem; margin-right: .4rem; }
.brv .coach p { margin: .3rem 0; font-size: .92rem; }
.brv .coach .why { color: var(--muted); }
.brv .coach .better { color: #167d3c; }
.brv .coach .moment { color: #8a6d00; font-weight: 600;
                      margin-top: .25rem; }
.brv .coach .humans { color: var(--muted); font-size: .85rem;
                      margin-top: .35rem; }
.brv .gain { font-size: .92rem; }
.brv .gain .chip { display: inline-block; border: 1.5px solid;
                   border-radius: .3rem; padding: .05rem .45rem;
                   font-weight: 600; background: #fff; }
.brv .pv { font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
           font-size: .82rem; overflow-wrap: anywhere; }
.brv .evalchip { display: inline-block; background: #1f2430; color: #fff;
                 border-radius: .25rem; padding: .05rem .4rem;
                 font-weight: 600; }
.brv .clocks { display: flex; gap: .5rem; margin-bottom: .4rem;
               flex-wrap: wrap; }
.brv .clocks .pcard { font-variant-numeric: tabular-nums; }
.brv .graph { margin-top: .4rem; }
.brv .graph svg { width: 100%; height: auto; display: block; }
.brv .srcnote { color: var(--muted); font-size: .8rem; margin-top: .4rem; }
@media (max-width: 640px) { .brv .bcol, .brv .ccol { max-width: 100%; } }
"""

_BOARD_JS = """
(function () {
  var ROOT = document.getElementById('brv-__ID__');
  if (!ROOT) return;
  var DATA = JSON.parse(document.getElementById('brv-data-__ID__').textContent);
  var MOVES = DATA.moves || [];
  var N = MOVES.length;
  var cur = -1;              // -1 = start position (before move 0)
  var timer = null;
  var FILESN = 'abcdefgh';
  var GLYPH = {K:'\\u2654',Q:'\\u2655',R:'\\u2656',B:'\\u2657',N:'\\u2658',P:'\\u2659',
               k:'\\u265A',q:'\\u265B',r:'\\u265C',b:'\\u265D',n:'\\u265E',p:'\\u265F'};

  function fenBoard(fen) {
    return fen.split(' ')[0];
  }

  function squareXY(name, cell, flip) {
    var f = FILESN.indexOf(name[0]);
    var r = parseInt(name[1], 10) - 1;
    var x = flip ? 7 - f : f;
    var y = flip ? r : 7 - r;
    return [x * cell + cell / 2, y * cell + cell / 2];
  }

  // renders position + arrows into the svg; arrows for the move AT cur
  function render() {
    var m = cur >= 0 ? MOVES[cur] : null;
    var fen = m ? m.fenAfter : (N ? MOVES[0].fenBefore : null);
    var svg = ROOT.querySelector('svg.board');
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    if (!fen) return;
    var flip = !!DATA.viewBlack; // fixed white-bottom perspective unless requested
    var placement = fenBoard(fen).split('/');
    var cell = 100;
    var NS = 'http://www.w3.org/2000/svg';
    function el(tag, attrs) {
      var node = document.createElementNS(NS, tag);
      for (var k in attrs) node.setAttribute(k, attrs[k]);
      return node;
    }
    for (var r = 0; r < 8; r++) {
      for (var f = 0; f < 8; f++) {
        var rect = el('rect', {x: f * 100, y: r * 100, width: 100,
                               height: 100,
                               fill: (r + f) % 2 ? '#739552' : '#ebecd0'});
        svg.appendChild(rect);
      }
    }
    // danger/verify marks (fact squares of the CURRENT move)
    if (m && m.marks) {
      m.marks.forEach(function (mk) {
        var p = squareXY(mk.sq, cell, flip);
        svg.appendChild(el('rect', {
          x: p[0] - 50, y: p[1] - 50, width: 100, height: 100,
          fill: 'none', stroke: '#e05a00', 'stroke-width': 6}));
      });
    }
    // pieces
    for (var rr = 0; rr < 8; rr++) {
      var row = placement[rr] || '';
      var file = 0;
      for (var i = 0; i < row.length; i++) {
        var ch = row[i];
        if (ch >= '1' && ch <= '8') { file += parseInt(ch, 10); continue; }
        var name = FILESN[file] + (8 - rr);
        var p = squareXY(name, cell, flip);
        var t = el('text', {x: p[0], y: p[1], 'text-anchor': 'middle',
                            'dominant-baseline': 'central',
                            'font-size': 78});
        t.textContent = GLYPH[ch] || '?';
        t.setAttribute('fill', ch === ch.toLowerCase() ? '#2b2b2b' : '#fafafa');
        t.setAttribute('style', ch === ch.toLowerCase()
          ? 'paint-order: stroke; stroke: #101010; stroke-width: 10px'
          : 'paint-order: stroke; stroke: #555; stroke-width: 10px');
        svg.appendChild(t);
        file++;
      }
    }
    // arrows: played (weak only, orange) then best (green)
    var arrows = [];
    if (m && _WEAK(m.label) && m.playedArrow) {
      arrows.push({a: m.playedArrow, color: 'rgba(224,90,0,0.85)'});
    }
    if (m && m.bestArrow && m.bestSan) {
      arrows.push({a: m.bestArrow, color: 'rgba(22,125,60,0.85)'});
    }
    arrows.forEach(function (ar) {
      var from = squareXY(ar.a.from, cell, flip);
      var to = squareXY(ar.a.to, cell, flip);
      var dx = to[0] - from[0], dy = to[1] - from[1];
      var len = Math.sqrt(dx * dx + dy * dy) || 1;
      var ux = dx / len, uy = dy / len;
      var sx = from[0] + ux * 40, sy = from[1] + uy * 40;
      var ex = to[0] - ux * 55, ey = to[1] - uy * 55;
      var line = el('line', {x1: sx, y1: sy, x2: ex, y2: ey,
                             stroke: ar.color, 'stroke-width': 16,
                             'stroke-linecap': 'round'});
      svg.appendChild(line);
      var ang = Math.atan2(ey - sy, ex - sx);
      function pt(a, d) {
        return (ex - Math.cos(ang + a) * d) + ',' + (ey - Math.sin(ang + a) * d);
      }
      svg.appendChild(el('polygon', {
        points: ex + ',' + ey + ' ' + pt(0.45, 34) + ' ' + pt(-0.45, 34),
        fill: ar.color}));
    });
    svg.appendChild(el('rect', {x: 0, y: 0, width: 800, height: 800,
                                fill: 'none', stroke: '#3b3b3b',
                                'stroke-width': 4}));
  }

  function _WEAK(label) {
    return label === 'inaccuracy' || label === 'mistake' || label === 'blunder';
  }

  function chipText(m) {
    return m.n + m.dots + ' ' + m.san;
  }

  function renderStrip() {
    var strip = ROOT.querySelector('.strip');
    strip.textContent = '';
    MOVES.forEach(function (m, i) {
      var b = document.createElement('button');
      b.textContent = (m.moment ? '\u2605 ' : '') + chipText(m);
      if (i === cur) b.className = 'cur';
      b.style.borderColor = LBL_COLOR(m.label);
      b.title = m.label + ' · win ' + m.wb + '% -> ' + m.wa + '%' +
        (m.moment ? ' · the most instructive moment of the game' : '');
      b.addEventListener('click', function () { goto(i); });
      strip.appendChild(b);
    });
  }

  function LBL_COLOR(label) {
    // W8 taxonomy colors: brilliant/great share chess.com's teal/green
    // family, excellent sits between best and good, book is neutral,
    // forced is grey (no judgement), miss is red like a blunder (a
    // missed win), tricky is the purple family
    var m = {'best': '#167d3c', 'excellent': '#2a8a2a', 'good': '#3c7d16',
             'brilliant': '#009999', 'great': '#00897b', 'book': '#8b7d5c',
             'forced': '#5c6470', 'miss': '#b02020', 'tricky': '#7d3cac',
             'inaccuracy': '#9a7b00', 'mistake': '#b05e00',
             'blunder': '#b02020'};
    return m[label] || '#5c6470';
  }

  function renderCoach() {
    var box = ROOT.querySelector('.coach');
    box.textContent = '';
    if (cur < 0) {
      var p0 = document.createElement('p');
      p0.textContent = 'Start position -- step through with the buttons ' +
        '(or the keyboard arrows). Green arrow = engine best, orange = ' +
        'the weak move you played, orange squares = verified fact squares, ' +
        '\u2605 marks the most instructive moment of the game.';
      box.appendChild(p0);
      return;
    }
    var m = MOVES[cur];
    var head = document.createElement('p');
    var chip = document.createElement('span');
    chip.className = 'lbl';
    chip.style.background = LBL_COLOR(m.label);
    chip.textContent = m.n + m.dots + ' ' + m.san + ' · ' + m.label;
    head.appendChild(chip);
    var ev = document.createElement('b');
    ev.textContent = 'win ' + m.wb + '% -> ' + m.wa + '%' +
      (m.mate ? ' · ' + m.mate : '');
    head.appendChild(ev);
    box.appendChild(head);
    if (m.moment) {
      var pm = document.createElement('p');
      pm.className = 'moment';
      pm.textContent = '\u2605 The most instructive moment of the game.';
      box.appendChild(pm);
    }
    if (m.what) {
      var p1 = document.createElement('p');
      p1.textContent = m.what;
      box.appendChild(p1);
    }
    if (m.why) {
      var p2 = document.createElement('p');
      p2.className = 'why';
      p2.textContent = m.why;
      box.appendChild(p2);
    }
    if (m.better) {
      var p3 = document.createElement('p');
      p3.className = 'better';
      p3.textContent = m.better;
      box.appendChild(p3);
    }
    // improvement chip (the screenshots' "Keep pawns together -6%" row,
    // on verified numbers): what the engine's best keeps vs what the
    // played move left
    if (_WEAK(m.label) && m.bestSan) {
      var pg = document.createElement('p');
      pg.className = 'gain';
      var gc = document.createElement('span');
      gc.className = 'chip';
      gc.style.borderColor = LBL_COLOR(m.label);
      gc.textContent = 'Best: ' + m.bestSan;
      pg.appendChild(gc);
      var gv = document.createElement('span');
      gv.textContent = ' win ' + m.wb + '% -> ' + m.wa + '%';
      pg.appendChild(gv);
      box.appendChild(pg);
    }
    // PV-list row (their engine lines + eval chip, ours deterministic)
    if (m.bestLine) {
      var pv = document.createElement('p');
      pv.className = 'pv';
      var ec = document.createElement('span');
      ec.className = 'evalchip';
      ec.textContent = m.bestEval || '';
      pv.appendChild(ec);
      var pl = document.createElement('span');
      pl.textContent = ' ' + m.bestLine;
      pv.appendChild(pl);
      box.appendChild(pv);
    }
    if (m.humans && m.humans.length) {
      var ph = document.createElement('p');
      ph.className = 'humans';
      ph.textContent = 'What humans play here (Lichess explorer): ' +
        m.humans.map(function (h) {
          return h.san + ' ' + h.pct + '%';
        }).join(' · ');
      box.appendChild(ph);
    }
  }

  function renderClocks() {
    // broadcast-style clock cards: the PGN's own %clk values, shown only
    // when the game really carries them (no fabricated ticking)
    var row = ROOT.querySelector('.clocks');
    if (!N || !MOVES.some(function (m) { return m.clk; })) {
      row.style.display = 'none';
      return;
    }
    row.style.display = '';
    var w = '', b = '';
    for (var i = 0; i <= cur && i < N; i++) {
      if (MOVES[i].clk) {
        if (MOVES[i].dots === '...') { b = MOVES[i].clk; }
        else { w = MOVES[i].clk; }
      }
    }
    ROOT.querySelector('.clockw').textContent = 'White clock: ' + (w || 'start');
    ROOT.querySelector('.clockb').textContent = 'Black clock: ' + (b || 'start');
  }

  function renderGraph() {
    var holder = ROOT.querySelector('.graph');
    while (holder.firstChild) holder.removeChild(holder.firstChild);
    if (!N) return;
    var NS = 'http://www.w3.org/2000/svg';
    var W = 800, H = 120, step = W / N;
    var svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    function el(tag, attrs) {
      var node = document.createElementNS(NS, tag);
      for (var k in attrs) node.setAttribute(k, attrs[k]);
      return node;
    }
    var pts = [];
    var prev = 50;
    for (var i = 0; i < N; i++) {
      prev = MOVES[i].wa;
      pts.push([(i + 0.5) * step, H - prev * (H / 100)]);
    }
    var d = 'M0,' + (H - 50 * (H / 100));
    pts.forEach(function (p) { d += ' L' + p[0].toFixed(1) + ',' + p[1].toFixed(1); });
    d += ' L' + W + ',' + H + ' L0,' + H + ' Z';
    svg.appendChild(el('path', {d: d, fill: '#f4f4ee'}));
    svg.appendChild(el('line', {x1: 0, y1: H / 2, x2: W, y2: H / 2,
                                stroke: '#c8ccd2', 'stroke-width': 1}));
    MOVES.forEach(function (m, i) {
      if (m.label === 'inaccuracy' || m.label === 'mistake' ||
          m.label === 'blunder' || m.label === 'miss' ||
          m.label === 'tricky') {
        svg.appendChild(el('circle', {cx: pts[i][0], cy: pts[i][1], r: 6,
                                      fill: LBL_COLOR(m.label)}));
      }
      if (i === cur) {
        svg.appendChild(el('rect', {x: i * step, y: 0, width: step,
                                    height: H, fill: 'rgba(224,168,0,0.25)'}));
      }
    });
    holder.appendChild(svg);
  }

  function renderAll() {
    render();
    renderStrip();
    renderCoach();
    renderClocks();
    renderGraph();
    var pos = ROOT.querySelector('.pos');
    pos.textContent = (cur < 0 ? 'start' : (cur + 1) + '/' + N);
  }

  function goto(i) {
    cur = Math.max(-1, Math.min(N - 1, i));
    renderAll();
  }

  function stopTimer() {
    if (timer) { clearInterval(timer); timer = null; }
  }

  ROOT.querySelector('.first').addEventListener('click', function () { stopTimer(); goto(-1); });
  ROOT.querySelector('.prev').addEventListener('click', function () { stopTimer(); goto(cur - 1); });
  ROOT.querySelector('.next').addEventListener('click', function () { stopTimer(); goto(cur + 1); });
  ROOT.querySelector('.last').addEventListener('click', function () { stopTimer(); goto(N - 1); });
  ROOT.querySelector('.play').addEventListener('click', function () {
    if (timer) { stopTimer(); return; }
    timer = setInterval(function () {
      if (cur >= N - 1) { stopTimer(); return; }
      goto(cur + 1);
    }, 1200);
  });
  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'ArrowRight') { stopTimer(); goto(cur + 1); }
    if (ev.key === 'ArrowLeft') { stopTimer(); goto(cur - 1); }
  });

  renderAll();
})();
"""

_BOARD_HTML = """
<section class="brv" id="brv-__ID__">
  <div class="pcards">
    <span class="pcard">White: __WHITE__ __WHITE_ELO__</span>
    <span class="pcard">Black: __BLACK__ __BLACK_ELO__</span>
    <span class="pcard">Result: __RESULT__</span>
    <span class="pcard">Accuracy: __ACC__%</span>
  </div>
  <div class="layout">
    <div class="bcol">
      <div class="clocks">
        <span class="pcard clockw"></span>
        <span class="pcard clockb"></span>
      </div>
      <div class="bwrap"><svg class="board" viewBox="0 0 800 800" role="img"
           aria-label="interactive review board"></svg></div>
      <div class="nav">
        <button class="first" title="start">&#9198;</button>
        <button class="prev" title="previous">&#9664;</button>
        <button class="play" title="autoplay">&#9654;&#9207;</button>
        <button class="next" title="next">&#9654;</button>
        <button class="last" title="end">&#9197;</button>
        <span class="pos note"></span>
      </div>
      <div class="strip"></div>
    </div>
    <div class="ccol">
      <div class="coach"></div>
      <div class="graph" aria-label="win percentage graph"></div>
      <p class="srcnote">Every sentence is the deterministic CLI text; every
      arrow and number is re-derivable from the embedded FENs (click a chip
      to jump; keyboard left/right work too).</p>
    </div>
  </div>
  <script type="application/json" id="brv-data-__ID__">__DATA__</script>
  <script>__SCRIPT__</script>
</section>
"""


def board_section(index: int, entries: list[ReviewEntry],
                  headers: dict | None = None,
                  humans: dict[str, list[dict]] | None = None,
                  clocks: list[str | None] | None = None) -> str:
    """The interactive viewer for one game (self-contained, escaped)."""
    if not entries:
        return ""
    payload = game_payload(entries, headers, humans, clocks)
    white = payload.get("white", "?")
    black = payload.get("black", "?")
    white_elo = f"({payload['whiteElo']})" if payload.get("whiteElo") else ""
    black_elo = f"({payload['blackElo']})" if payload.get("blackElo") else ""
    html_txt = (_BOARD_HTML
                .replace("__ID__", str(index))
                .replace("__WHITE__", _esc(white))
                .replace("__BLACK__", _esc(black))
                .replace("__WHITE_ELO__", _esc(white_elo))
                .replace("__BLACK_ELO__", _esc(black_elo))
                .replace("__RESULT__", _esc(payload.get("result", "*")))
                .replace("__ACC__", str(payload["accuracy"]))
                .replace("__DATA__", _json_embed(payload))
                .replace("__SCRIPT__",
                         # the JS carries the id too: substitute there as
                         # well or its lookups hit 'brv-__ID__' and bail
                         _BOARD_JS.replace("__ID__", str(index))))
    return html_txt


def _esc(text: str) -> str:
    import html
    return html.escape(text, quote=True)


def _san_lookup(fen: str) -> dict[str, str]:
    """normalized SAN -> canonical SAN for every legal move in the
    position (board facts computed at build time -- not engine calls,
    so the client can grade legality without any engine)."""
    board = chess.Board(fen)
    out: dict[str, str] = {}
    for move in board.legal_moves:
        san = board.san(move)
        norm = san.replace("0", "O").replace("+", "").replace("#", "")
        out[norm] = san
    return out


def drill_payload(games: list[list[ReviewEntry]],
                  labels: tuple[str, ...] = ("blunder",)) -> list[dict]:
    """The drill ask/reveal data for the browser: EXACTLY the drills
    `teacher drill` selects by default (build_drills, game order),
    each with the CLI's own prompt line and the stored answer key."""
    from .drill import build_drills, drill_prompt, reveal_line
    all_drills: list[tuple[int, object]] = []
    for game_index, entries in enumerate(games):
        for drill in build_drills(entries, labels):
            all_drills.append((game_index, drill))
    items: list[dict] = []
    for index, (game_index, drill) in enumerate(all_drills):
        items.append({
            "game": game_index + 1,
            "prompt": drill_prompt(drill, index + 1, len(all_drills)),
            "fen": drill.fen_before,
            "san": drill.san,
            "label": drill.label,
            "best_san": drill.best_san,
            "best_uci": drill.best_uci,
            "explanation": drill.explanation,
            "reveal": reveal_line(drill),
            "move_number": drill.move_number,
            "is_black": drill.is_black,
            "causes": sorted(drill.causes),
            "legal": _san_lookup(drill.fen_before),
        })
    return items


_DRILLS_CSS = """
.brd { border: 1px solid var(--line); border-radius: .5rem;
       padding: .75rem; margin: 1rem 0; background: var(--card); }
.brd pre { white-space: pre-wrap; margin: .25rem 0; }
.brd input { padding: .3rem .5rem; margin-right: .4rem; }
.brd button { margin-right: .4rem; }
"""

_DRILLS_JS = """
(function () {
  var DATA = JSON.parse(document.getElementById('brd-data').textContent);
  var count = document.getElementById('brd-count');
  var promptEl = document.getElementById('brd-prompt');
  var fenEl = document.getElementById('brd-fen');
  var input = document.getElementById('brd-input');
  var fb = document.getElementById('brd-fb');
  var i = 0;
  function norm(s) { return s.replace(/0/g, 'O').replace(/[+#]/g, ''); }
  function show() {
    var d = DATA[i];
    count.textContent = 'drill ' + (i + 1) + '/' + DATA.length +
        ' (game ' + d.game + ')';
    promptEl.textContent = d.prompt;
    fenEl.textContent = 'position (FEN): ' + d.fen;
    input.value = '';
    fb.textContent = '';
  }
  function check() {
    var d = DATA[i];
    var text = input.value.trim();
    if (!text) { return; }
    var canon = d.legal[norm(text)];
    if (!canon) {
      fb.textContent = "could not parse '" + text + "' as a legal move in this position; enter SAN like Nf3 (or 'skip')";
      return;
    }
    if (canon === d.best_san) {
      fb.textContent = 'Correct -- ' + d.best_san + ' is what the engine prefers.';
    } else {
      fb.textContent = d.reveal;
    }
  }
  document.getElementById('brd-check').addEventListener('click', check);
  input.addEventListener('keydown', function (ev) {
    if (ev.key === 'Enter') { check(); }
  });
  document.getElementById('brd-reveal').addEventListener('click', function () {
    fb.textContent = DATA[i].reveal;
  });
  document.getElementById('brd-skip').addEventListener('click', function () {
    i = (i + 1) % DATA.length;
    show();
  });
  show();
})();
"""


def drills_section(games: list[list[ReviewEntry]]) -> str:
    """W6.2: the in-browser drill mode -- the ask/reveal loop rendered
    client-side against the stored data.  The answer key ships in the
    file BY DESIGN (no engine call exists at view time: the client
    grades legality + the exact stored best move; anything else shows
    the stored answer for self-grading)."""
    payload = drill_payload(games)
    if not payload:
        return ("<h2>Drill mode</h2><p class='note'>(no drills: no "
                "matching weak moves in these games)</p>")
    return (
        "<h2>Drill mode</h2>"
        "<p class='note'>The drill ask/reveal loop, client-side against "
        "the stored data: find the better move (SAN), 'skip' to pass.  "
        "The answer key ships in this file by design; alternatives are "
        "NOT engine-graded here (no engine in the browser) -- the "
        "reveal shows the stored answer for self-grading.</p>"
        f"<style>{_DRILLS_CSS}</style>"
        "<div class='brd' id='brd-root'>"
        "<p><b id='brd-count'></b></p>"
        "<pre id='brd-prompt'></pre>"
        "<pre id='brd-fen'></pre>"
        "<input id='brd-input' placeholder='SAN, e.g. Nf3' "
        "aria-label='your move in SAN'>"
        "<button id='brd-check' type='button'>check</button>"
        "<button id='brd-reveal' type='button'>reveal answer</button>"
        "<button id='brd-skip' type='button'>skip to next</button>"
        "<pre id='brd-fb'></pre>"
        "</div>"
        f"<script type=\"application/json\" id=\"brd-data\">"
        f"{_json_embed({'drills': payload})}</script>"
        f"<script>{_DRILLS_JS}</script>"
    )
