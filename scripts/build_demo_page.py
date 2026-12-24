#!/usr/bin/env python3
"""Build the static Space page for stockfish-teacher.

The demo review embedded in the page is REAL output of the v0.8.0
pipeline (scripts/make_demo_review.py, the audited sf_19 engine) —
the page labels it as such; it renders the actual API fields
(classification, win% loss, what_happened, why_it_matters, better,
fact chips).  Static hosting, no JS, responsive.

The build runs only as the entry point: the old top-level code read
the demo JSON and wrote the page on IMPORT, so importing this module
required /tmp/demo_review.json to exist.  The output directory is
ROOT-relative (push_hf_static.py reads ROOT / ".hf-space-demo", the
same place); the demo input keeps its documented location —
make_demo_review.py writes /tmp/demo_review.json — and is an
--input flag for anything else.
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / ".hf-space-demo"

BADGE = {
    "best": ("#e6f6e9", "#116631", "best"),
    "good": ("#e3f2f7", "#12556b", "good"),
    "inaccuracy": ("#fff6d9", "#7a5c00", "inaccuracy"),
    "mistake": ("#ffedd9", "#8a4a00", "mistake"),
    "blunder": ("#fde3e3", "#8f1f1f", "blunder"),
}
TACTICAL = {"hanging", "fork", "trapped", "mate_in_1", "mate_threat",
            "pin_absolute", "pin_relative", "pin_change",
            "discovered_attack", "skewer"}
RATES = [("fork", "15/17", "88.2%"), ("hanging", "135/153", "88.2%"),
         ("mate in 1", "4/4", "100%"), ("mate threat", "2/2", "100%"),
         ("trapped", "6/7", "85.7%")]


def esc(x) -> str:
    return html.escape(str(x))


def move_row(mv: dict) -> str:
    cls = mv.get("classification") or {}
    label = cls.get("label", "")
    bg, fg, shown = BADGE.get(label, ("#eee", "#333", label or "—"))
    dots = "" if mv["color"] == "white" else "…"
    loss = cls.get("loss")
    loss_html = (f"<span class='loss'>−{loss:.1f}% win</span>"
                 if isinstance(loss, (int, float)) and loss > 0.5 else "")
    chips = "".join(
        f"<code>{esc(f['kind'])}</code>" for f in (mv.get("facts") or [])
        if f["kind"] in TACTICAL)
    notes = "".join(
        f"<p>{esc(s)}</p>" for s in (mv.get("what_happened") or []))
    why = mv.get("why_it_matters")
    if why:
        notes += f"<p class='why'>{esc(why)}</p>"
    better = mv.get("better")
    if better:
        notes += f"<p class='better'>{esc(better)}</p>"
    return f"""<div class="move">
<div class="mvhead"><b>{mv['move_number']}{dots} {esc(mv['san'])}</b>
<span class="badge" style="background:{bg};color:{fg}">{esc(shown)}</span>
{loss_html}</div>
{f'<div class="chips">{chips}</div>' if chips else ''}
<div class="notes">{notes}</div>
</div>"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path,
                        default=Path("/tmp/demo_review.json"),
                        help="the demo review JSON (scripts/"
                             "make_demo_review.py writes it there)")
    args = parser.parse_args(argv)

    demo = json.loads(args.input.read_text(encoding="utf-8"))
    OUT.mkdir(exist_ok=True)

    moves = "\n".join(move_row(mv) for mv in demo["games"][0]["moves"])
    rates_rows = "\n".join(
        f"<tr><td>{esc(k)}</td><td>{n}</td><td>{r}</td></tr>"
        for k, n, r in RATES)

    PAGE = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>stockfish-teacher — the chess review API that measures its own honesty</title>
<style>
*{{box-sizing:border-box}}
body{{font-family:system-ui,-apple-system,sans-serif;color:#1a1a2e;
margin:0;background:#fafafa;line-height:1.6}}
main{{max-width:46rem;margin:0 auto;padding:clamp(1rem,4vw,2.5rem)}}
h1{{font-size:clamp(1.5rem,5vw,2.1rem);margin:.2em 0}}
h2{{font-size:clamp(1.15rem,4vw,1.45rem);margin-top:2em}}
p.lead{{font-size:clamp(1rem,3vw,1.15rem);color:#444}}
table{{border-collapse:collapse;width:100%;font-size:.92em}}
td,th{{border:1px solid #ddd;padding:.4rem .6rem;text-align:left}}
pre{{background:#16161f;color:#e8e8f0;border-radius:8px;padding:.9rem;
overflow-x:auto;font-size:.85em}}
code{{background:#ececf2;border-radius:4px;padding:.05rem .3rem;
font-size:.9em}}
.move{{background:#fff;border:1px solid #e3e3ea;border-radius:10px;
padding:.7rem .9rem;margin:.6rem 0}}
.mvhead{{display:flex;gap:.6rem;align-items:baseline;flex-wrap:wrap}}
.badge{{border-radius:999px;padding:.1rem .6rem;font-size:.8em;
font-weight:600}}
.loss{{color:#8f1f1f;font-weight:600;font-size:.9em}}
.chips{{margin-top:.35rem}}.chips code{{margin-right:.3rem;font-size:.78em}}
.notes p{{margin:.35rem 0 0;font-size:.92em;color:#3a3a4a}}
.notes .better{{color:#116631}}
.small{{color:#555;font-size:.85em}}
a{{color:#12556b}}
</style>
</head>
<body><main>
<h1>♟ stockfish-teacher</h1>
<p class="lead">A chess move-review API that <strong>explains every
claim it makes — and audits those claims against the engine before
they ship</strong>.  POST a PGN, get a move-by-move review with
classifications, the tactical facts behind them, and what to do
instead.</p>

<h2>Measured honesty (v0.8.0, oracle-audited)</h2>
<p>Every shipped claim kind is re-checked by an independent oracle
run of the engine; the table is the measured agreement, from
<a href="https://huggingface.co/bravesigma/stockfish-teacher/blob/main/docs/CONFIDENCE.md">docs/CONFIDENCE.md</a>:</p>
<table><tr><th>claim kind</th><th>oracle agreement</th><th>rate</th></tr>
{rates_rows}</table>
<p class="small">Every measured kind clears the project's 80% floor.
Consequence-gating drops over-claims at review time; the audit
measures what actually ships.</p>

<h2>A real review, produced by this API</h2>
<p class="small">PGN: <code>1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7#</code>
— output of <code>POST /v1/review</code>, Stockfish sf_19, v0.8.0.
Unedited.</p>
{moves}

<h2>Run it yourself</h2>
<pre>pip install "stockfish-teacher[serve]"   # or: docker build .
teacher-serve                           # PORT=8000, engine on PATH
curl -s localhost:8000/v1/review \\
  -H 'content-type: application/json' \\
  -d '{{"pgn": "1. e4 e5 2. Nf3 Nc6 3. Bb5 *", "time_s": 0.4}}'</pre>
<p>Endpoints: <code>GET /health</code>, <code>POST /v1/review</code>
(full move-by-move review), <code>POST /v1/bestmove</code> (one
position).  Interactive docs at <code>/docs</code> (OpenAPI).
Request budgets are capped server-side (time_s ≤ 2.0, depth ≤ 18).</p>

<h2>Where things live</h2>
<ul>
<li>Code mirror: <a href="https://huggingface.co/bravesigma/stockfish-teacher">huggingface.co/bravesigma/stockfish-teacher</a></li>
<li>Source: <a href="https://github.com/librewolfsigma/stockfish-teacher">github.com/librewolfsigma/stockfish-teacher</a></li>
<li>Deploy path (production): <a href="https://huggingface.co/bravesigma/stockfish-teacher/blob/main/DEPLOY.md">DEPLOY.md</a></li>
</ul>
<p class="small">This page is static hosting, so the sample above is
fixed output — the analysis itself runs server-side (Python + the
audited engine), not in your browser.  License: MIT (the engine it
builds is GPLv3, cloned from the official repo at a pinned ref at
image build time).</p>
</main></body></html>
"""
    (OUT / "index.html").write_text(PAGE, encoding="utf-8")
    print(f"written {OUT}/index.html ({len(PAGE)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
