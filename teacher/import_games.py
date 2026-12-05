"""Fetch recent games from Lichess or Chess.com as PGN text.

This is the ONLY network-touching step in the product and it is explicitly
opt-in (`teacher import ...`).  Everything else stays fully offline: the
fetched games are written to a local PGN file that the offline commands
(review, patterns, drill, accuracy) consume.

- Lichess: GET /api/games/user/{user} with Accept: application/x-chess-pgn
  returns the games themselves as PGN (public API, no token).  `since_days`
  maps to the API's `since=` epoch-milliseconds parameter.
- Chess.com: /pub/player/{user}/games/archives lists monthly archive URLs;
  the newest archives contain {"games": [{"pgn": ...}]}.  `since_days`
  stops the walk at the first archive older than the cutoff (archives are
  monthly, so the filter is month-granular there).  Chess.com sits behind
  Cloudflare, which may challenge non-browser clients even with a proper
  User-Agent; in that case use --site lichess (documented, not hidden).
"""
from __future__ import annotations

import json
import time
import urllib.request

USER_AGENT = "stockfish-teacher/0.1 (https://github.com/librewolfsigma/stockfish-teacher)"


def _get(url: str, headers: dict[str, str] | None = None,
         timeout: float = 30.0) -> str:
    request = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8")


def fetch_lichess(username: str, max_games: int = 10,
                  timeout: float = 30.0, since_days: float | None = None) -> str:
    """PGN text of the user's most recent games (public API, no token)."""
    url = (f"https://lichess.org/api/games/user/{username}"
           f"?max={max_games}&moves=true&tags=true")
    if since_days is not None:
        since_ms = int((time.time() - since_days * 86400) * 1000)
        url += f"&since={since_ms}"
    return _get(url, {"Accept": "application/x-chess-pgn"}, timeout)


def _archive_older_than(archive_url: str, cutoff_month: str) -> bool:
    """/games/2026/11 style URL vs "2026-11"; True when strictly older."""
    parts = archive_url.rstrip("/").split("/")
    year, month = parts[-2], parts[-1]
    return f"{year}-{month}" < cutoff_month


def fetch_chesscom(username: str, max_games: int = 10,
                   timeout: float = 30.0, since_days: float | None = None) -> str:
    """PGN text from the newest monthly archives, newest games first."""
    lower = username.lower()
    listing = json.loads(_get(
        f"https://api.chess.com/pub/player/{lower}/games/archives",
        {"User-Agent": USER_AGENT}, timeout))
    cutoff_month = None
    if since_days is not None:
        cutoff = time.gmtime(time.time() - since_days * 86400)
        cutoff_month = f"{cutoff.tm_year}-{cutoff.tm_mon:02d}"
    games: list[str] = []
    for archive_url in reversed(listing.get("archives", [])):
        if cutoff_month is not None and _archive_older_than(archive_url,
                                                            cutoff_month):
            break
        payload = json.loads(_get(archive_url, {"User-Agent": USER_AGENT},
                                  timeout))
        for game in payload.get("games", []):
            pgn = game.get("pgn")
            if pgn:
                games.append(pgn)
        if len(games) >= max_games:
            break
    return "\n\n".join(games[:max_games]) + "\n"


FETCHERS = {"lichess": fetch_lichess, "chesscom": fetch_chesscom}


def import_games(site: str, username: str, max_games: int = 10,
                 timeout: float = 30.0, since_days: float | None = None) -> str:
    try:
        fetcher = FETCHERS[site]
    except KeyError:
        raise ValueError(f"unknown site {site!r}; use one of "
                         f"{sorted(FETCHERS)}") from None
    return fetcher(username, max_games=max_games, timeout=timeout,
                   since_days=since_days)


def save_pgn(pgn_text: str, out_path: str) -> int:
    """Write the PGN and return how many games it contains (parsed, so a
    broken download cannot masquerade as a successful import)."""
    import io

    import chess.pgn

    stream = io.StringIO(pgn_text)
    count = 0
    plies = 0
    games = []
    try:
        while True:
            game = chess.pgn.read_game(stream)
            if game is None:
                break
            games.append(game)
    except Exception as exc:
        raise ValueError("the site returned 0 parsable games (unparsable "
                         f"response: {exc.__class__.__name__})") from exc
    for index, game in enumerate(games):
        if game.errors:
            # a game whose moves stop parsing mid-line would otherwise be
            # counted and silently truncated at save time
            raise ValueError(
                f"game {index + 1} does not parse completely "
                f"({game.errors[0].__class__.__name__})")
        count += 1
        plies += len(list(game.mainline_moves()))
    if count == 0 or plies == 0:
        raise ValueError("the site returned 0 parsable games (user has no "
                         "public games, or the site blocked the request)")
    with open(out_path, "w", encoding="utf-8") as handle:
        handle.write(pgn_text)
    return count
