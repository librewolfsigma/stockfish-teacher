"""stockfish-teacher: explains chess moves in plain language using Stockfish.

The engine is an external, unmodified Stockfish process driven over UCI via
python-chess.  Python never weakens the analysis engine and never invents
chess logic: every claim printed to the user comes from a verified Fact.
"""
# Single source of the version (pyproject.toml reads it via
# tool.setuptools.dynamic); `teacher --version` and `teacher doctor` print it.
__version__ = "0.2.3"
