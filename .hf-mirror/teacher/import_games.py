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
import urllib.error
import urllib.request

from .config import RETRY_AFTER_CAP_S, RETRY_ATTEMPTS, RETRY_BACKOFF_S

USER_AGENT = "stockfish-teacher/0.1 (https://github.com/librewolfsigma/stockfish-teacher)"

RETRYABLE_CODES = {429, 500, 502, 503, 504}


def _retry_delay_s(attempt: int,
                   error: urllib.error.HTTPError | None) -> float:
    """Retry-After when the server sent one (capped), else exponential
    backoff RETRY_BACKOFF_S * 2**attempt."""
    if error is not None:
        raw = error.headers.get("Retry-After") if error.headers else None
        if raw:
            try:
                return min(float(raw), RETRY_AFTER_CAP_S)
            except ValueError:
                pass
    return min(RETRY_BACKOFF_S * (2 ** attempt), RETRY_AFTER_CAP_S)


def _get(url: str, headers: dict[str, str] | None = None,
         timeout: float = 30.0) -> str:
    """GET with retry/backoff on transient failures: 429/5xx and
    network errors retry (RETRY_ATTEMPTS attempts, exponential
    backoff); a non-retryable HTTPError (403 -- the documented
    datacenter Cloudflare block, 404 -- unknown user) raises
    immediately, because retrying cannot fix it; exhausted retries
    raise the LAST error, never a swallowed one."""
    last_error: Exception | None = None
    for attempt in range(RETRY_ATTEMPTS):
        try:
            request = urllib.request.Request(url, headers=headers or {})
            with urllib.request.urlopen(request,
                                        timeout=timeout) as response:
                return response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            if exc.code not in RETRYABLE_CODES:
                raise
            last_error = exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
        if attempt + 1 < RETRY_ATTEMPTS:
            http_error = (last_error if isinstance(
                last_error, urllib.error.HTTPError) else None)
            time.sleep(_retry_delay_s(attempt, http_error))
    assert last_error is not None
    raise last_error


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


def _game_key(game) -> tuple[str, str, str, str, str]:
    """A game's identity for dedup: players, date, result, moves."""
    import chess

    board = game.board()
    sans: list[str] = []
    for move in game.mainline_moves():
        sans.append(board.san(move))
        board.push(move)
    headers = game.headers
    return (headers.get("White", "?"), headers.get("Black", "?"),
            headers.get("Date", "?"), headers.get("Result", "?"),
            " ".join(sans))


def dedup_pgn(pgn_text: str) -> tuple[str, int, int, int]:
    """(deduped_pgn, kept, duplicates, malformed) -- the ONE rule set
    for site and file imports: a game's identity is its (players,
    date, result, moves); the first occurrence wins.  Malformed games
    (moves that stop parsing) are dropped and counted, never
    imported.  Games are re-serialized canonically, so output is
    deterministic."""
    import io

    import chess.pgn

    stream = io.StringIO(pgn_text)
    kept: list[str] = []
    seen: set[tuple[str, str, str, str, str]] = set()
    duplicates = malformed = 0
    while True:
        try:
            game = chess.pgn.read_game(stream)
        except Exception:
            malformed += 1
            break  # unreadable stream: cannot resync, count and stop
        if game is None:
            break
        if game.errors:
            malformed += 1
            continue
        key = _game_key(game)
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        kept.append(str(game))
    text = "\n\n".join(kept) + ("\n" if kept else "")
    return text, len(kept), duplicates, malformed


def save_pgn_report(pgn_text: str, out_path: str) -> tuple[int, int, int]:
    """Dedup + validity in one pass, then write: (imported, duplicates,
    malformed).  save_pgn still enforces the strict non-empty rule on
    the deduped text, so a truly empty source still fails loudly."""
    deduped, _kept, duplicates, malformed = dedup_pgn(pgn_text)
    count = save_pgn(deduped, out_path)
    return count, duplicates, malformed
