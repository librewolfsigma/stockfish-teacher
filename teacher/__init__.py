"""stockfish-teacher: explains chess moves in plain language using Stockfish.

The engine is an external, unmodified Stockfish process driven over UCI via
python-chess.  Python never weakens the analysis engine and never invents
chess logic: every claim printed to the user comes from a verified Fact.
"""
