"""W7.2 PGN file/dir import: zero-platform-lock coaching -- upload a
tournament file (or a directory of them) with the SAME dedup +
validity rules as the site imports, in ONE shared code path.

Pinned here: a game's identity is (players, date, result, moves) --
the first occurrence wins and later duplicates are counted, never
imported twice; malformed games (illegal moves, unreadable blocks)
are dropped and counted (a broken file cannot masquerade as a
successful import -- the same rule the site imports already had);
a directory of .pgn files is read in sorted order (deterministic);
the empty/missing case is an honest error, exit 1; the CLI line
reports imported, duplicate and malformed counts exactly like the
site import line.
"""
from __future__ import annotations

import chess.pgn

from teacher.import_games import dedup_pgn, save_pgn_report

GAME_A = ('[Event "a"]\n[White "W"]\n[Black "B"]\n[Date "2026.12.01"]\n'
          '[Result "1-0"]\n\n1. e4 e5 2. Nf3 1-0\n')
GAME_B = ('[Event "b"]\n[White "X"]\n[Black "Y"]\n[Date "2026.12.02"]\n'
          '[Result "0-1"]\n\n1. d4 d5 0-1\n')


def test_dedup_keeps_the_first_occurrence() -> None:
    text, kept, dupes, malformed = dedup_pgn(
        GAME_A + "\n\n" + GAME_A + "\n\n" + GAME_B + "\n")
    assert kept == 2 and dupes == 1 and malformed == 0
    assert text.count("[Event") == 2
    # order preserved: A first
    assert text.index("[Event \"a\"]") < text.index("[Event \"b\"]")


def test_dedup_counts_malformed_games() -> None:
    # 1.d4 d5 is legal; make the block unreadable by an illegal move
    broken = ('[Event "bad"]\n[Result "*"]\n\n1. e4 e5 2. e4 e5 *\n')
    text, kept, dupes, malformed = dedup_pgn(GAME_A + "\n\n" + broken)
    assert kept == 1 and malformed == 1 and dupes == 0
    assert "[Event \"bad\"]" not in text


def test_save_pgn_report_writes_and_counts(tmp_path) -> None:
    out = tmp_path / "out.pgn"
    count, dupes, malformed = save_pgn_report(
        GAME_A + "\n\n" + GAME_A + "\n\n" + GAME_B + "\n", str(out))
    assert count == 2 and dupes == 1 and malformed == 0
    assert out.read_text(encoding="utf-8").count("[Event") == 2


def test_cli_import_file_and_dir(tmp_path, capsys) -> None:
    from teacher import cli
    src = tmp_path / "src"
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    src.mkdir()
    (src / "a.pgn").write_text(GAME_A, encoding="utf-8")
    rc = cli.main(["import-file", str(src / "a.pgn"), "-o",
                   str(out_dir / "o1.pgn")])
    out1 = capsys.readouterr().out
    assert rc == 0 and "imported 1 game(s)" in out1

    (src / "b.pgn").write_text(GAME_B + "\n\n" + GAME_A,
                               encoding="utf-8")
    rc = cli.main(["import-file", str(src), "-o",
                   str(out_dir / "o2.pgn")])
    out2 = capsys.readouterr().out
    assert rc == 0
    # dir import: both source files, sorted; outputs live elsewhere so
    # the glob cannot read them back
    assert "imported 2 game(s)" in out2 and "1 duplicate(s)" in out2
    merged = (out_dir / "o2.pgn").read_text(encoding="utf-8")
    assert merged.count("[Event") == 2


def test_cli_import_file_reports_malformed(tmp_path, capsys) -> None:
    from teacher import cli
    one = tmp_path / "broken.pgn"
    one.write_text(GAME_A + "\n\n[Event \"bad\"]\n\n1. e4 e5 2. e4 e5 *\n",
                   encoding="utf-8")
    rc = cli.main(["import-file", str(one), "-o", str(tmp_path / "o.pgn")])
    out = capsys.readouterr().out
    assert rc == 0
    assert "imported 1 game(s)" in out and "1 malformed" in out


def test_cli_import_file_honest_errors(tmp_path, capsys) -> None:
    from teacher import cli
    empty = tmp_path / "empty"
    empty.mkdir()
    rc = cli.main(["import-file", str(empty), "-o",
                   str(tmp_path / "o.pgn")])
    assert rc == 1
    assert "no .pgn files" in capsys.readouterr().out
    rc = cli.main(["import-file", str(tmp_path / "missing.pgn"), "-o",
                   str(tmp_path / "o.pgn")])
    assert rc == 1


def test_site_import_line_uses_the_same_counts(tmp_path, capsys,
                                               monkeypatch) -> None:
    from teacher import cli
    monkeypatch.setattr(cli, "import_games", lambda *a, **k: GAME_A)
    rc = cli.main(["import", "lichess", "someone", "--out",
                   str(tmp_path / "o.pgn")])
    out = capsys.readouterr().out
    assert rc == 0 and "imported 1 game(s)" in out


def test_import_file_never_demands_an_engine(tmp_path, capsys,
                                            monkeypatch) -> None:
    """nosf-CI regression (S35): import-file is a pure file
    operation -- main() must not call find_stockfish for it."""
    from teacher import cli

    def no_engine():
        raise AssertionError("find_stockfish called for import-file")

    monkeypatch.setattr(cli, "find_stockfish", no_engine)
    one = tmp_path / "a.pgn"
    one.write_text(GAME_A, encoding="utf-8")
    rc = cli.main(["import-file", str(one), "-o",
                   str(tmp_path / "o.pgn")])
    assert rc == 0 and "imported 1 game(s)" in capsys.readouterr().out
