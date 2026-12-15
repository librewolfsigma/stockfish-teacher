# Real-game corpus (coverage benchmark)

- `real_games.pgn`: 120 public games fetched from the Lichess API with teacher.import_games.fetch_lichess (accounts that resolved: DrNykterstein, penguingm1, FirouzjaAlireza, GenghisKhan44, thibault, Lance5500, anselem, ornicar; per-account counts: DrNykterstein: 20, penguingm1: 25, GenghisKhan44: 1, thibault: 25, Lance5500: 25, anselem: 24).
- License: Lichess games are published under CC0 (https://lichess.org/terms-of-service); attribution via the PGN headers (Site/Event/Date/White/Black).
- Rating mix (per-game WhiteElo/BlackElo headers): <1500: 58, 1500-1999: 77, 2000-2499: 45, 2500+: 59.
- Regenerate with `python scripts/fetch_real_games.py`.
