"""S16 probe: UCI_ShowWDL with Stockfish 19 via python-chess 1.11.2.

Answers three questions before implementing WDL win%:
1. Does the engine emit info["wdl"] when the option is set?
2. What POV is the tuple in (side to move, like PovScore, or white)?
3. How big is the sigmoid-vs-WDL divergence on dead-drawn endgames
   (the critique's +2.1 cp -> 70% claim)?
"""
import chess
import chess.engine

SF = "/tmp/my-project/bin/stockfish"

CASES = {
    # (label, fen) -- the first two are sharp legal middlegames (control),
    # the last two are dead-drawn endgames where the sigmoid should
    # overstate the winning chances.  NOTE: the probe's original second
    # case (Fool's-mate target with two white queens) turned out INVALID
    # and crashed Stockfish regardless of UCI_ShowWDL -- invalid-position
    # crash, now guarded at the engine level in S16.
    "sharp_mate_threat": "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4",
    "black_fools_mate_in_1": "rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2",
    "opp_bishops_passer": "4k3/8/1b6/8/8/8/1P2B3/4K3 w - - 0 1",
    "rook_vs_bishop_draw": "8/8/4k3/8/8/1b6/2K5/3R4 w - - 0 1",
}


def sigmoid_cp(cp: float) -> float:
    # the project's classify.py formula (Lichess)
    import math
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp / 4)) - 1)


def main() -> None:
    eng = chess.engine.SimpleEngine.popen_uci(SF)
    eng.configure({"UCI_ShowWDL": True, "Threads": 2, "Hash": 64})
    for label, fen in CASES.items():
        board = chess.Board(fen)
        info = eng.analyse(board, chess.engine.Limit(time=1.0))
        wdl = info.get("wdl")
        score = info["score"]
        cp_white = score.white().score(mate_score=100000)
        print(f"{label}:")
        print(f"  turn={'W' if board.turn else 'B'}  cp(white)={cp_white}  "
              f"sigmoid_white={sigmoid_cp(cp_white):.1f}%")
        print(f"  wdl={wdl}")
        if wdl is not None:
            w = wdl.white()  # PovWdl -> white's perspective
            win, draw, loss = (w.wins, w.draws, w.losses)
            print(f"  WHITE-pov wdl: win%={(win + draw / 2) / 10:.1f}  "
                  f"(draws {draw / 10:.1f}%)")
    eng.quit()


if __name__ == "__main__":
    main()
