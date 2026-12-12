"""Opt-in, GET-only Trakt watched-state fetcher; no account or catalog writes."""

import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from app.domain.trakt_watch import WatchedEpisode, WatchedMovie, WatchedShow, WatchedSnapshot

_HOST = "https://api.trakt.tv"
_LIMIT = 100
_MAX_PAGES = 100
_MAX_BYTES = 4 * 1024 * 1024
_TIMEOUT = 12
_CREDENTIAL = re.compile(r"[A-Za-z0-9._~+/=-]{1,512}", re.ASCII)


class TraktError(Exception):
    """Sanitized failure; a rejected read never returns a partial snapshot."""


class TraktAuthError(TraktError):
    """The explicit credentials are missing, invalid or lack access."""


class TraktRateLimitError(TraktError):
    """The provider asked us to slow down. No automatic retry is attempted."""


class _NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never carry explicit bearer credentials to a second endpoint or host.
        return None


def _fetch(request, *, timeout, max_bytes):
    opener = build_opener(_NoRedirects())
    with opener.open(request, timeout=timeout) as response:
        return response.read(max_bytes + 1)


def _object(value):
    if not isinstance(value, dict):
        raise TraktError("Trakt returned an invalid watched item.")
    return value


def _list(value):
    if not isinstance(value, list):
        raise TraktError("Trakt returned an invalid watched list.")
    return value


def _number(value, minimum):
    # bool is an int subclass, but never a valid provider ID or episode number.
    if type(value) is not int or not minimum <= value <= 2**63 - 1:
        raise TraktError("Trakt returned an invalid watched item number.")
    return value


def _media(row, key):
    item = _object(row.get(key))
    identity = _number(_object(item.get("ids")).get("trakt"), 1)
    title = item.get("title")
    if not isinstance(title, str) or not title.strip() or len(title) > 512:
        raise TraktError("Trakt returned an invalid watched item title.")
    year = item.get("year")
    if year is not None:
        year = _number(year, 1)
        if year > 9999:
            raise TraktError("Trakt returned an invalid watched item year.")
    return identity, title.strip(), year


def _movie(row):
    return WatchedMovie(*_media(row, "movie"))


def _show(row):
    details = _media(row, "show")
    watched = set()
    for value in _list(row.get("seasons")):
        season = _object(value)
        number = _number(season.get("number"), 0)  # Trakt uses season 0 for specials.
        for raw_episode in _list(season.get("episodes")):
            episode = _object(raw_episode)
            episode_number = _number(episode.get("number"), 1)
            if _number(episode.get("plays"), 0):
                watched.add(WatchedEpisode(number, episode_number))
    return WatchedShow(*details, tuple(sorted(watched)))


def _page(kind, page, headers, fetch):
    params = {"page": page, "limit": _LIMIT}
    if kind == "shows":
        params["extended"] = "progress"
    request = Request(f"{_HOST}/sync/watched/{kind}?{urlencode(params)}", headers=headers, method="GET")
    try:
        body = fetch(request, timeout=_TIMEOUT, max_bytes=_MAX_BYTES)
    except HTTPError as error:
        code = error.code
        error.close()
        if code in {401, 403}:
            raise TraktAuthError("Trakt did not authorize the watched-state read.") from None
        if code == 429:
            raise TraktRateLimitError("Trakt rate-limited this read. Try again later.") from None
        raise TraktError("Trakt could not complete the watched-state read.") from None
    except (URLError, OSError, TimeoutError):
        raise TraktError("Trakt could not complete the watched-state read.") from None
    if not isinstance(body, bytes) or len(body) > _MAX_BYTES:
        raise TraktError("The watched-state response exceeded its size limit.")
    try:
        return _list(json.loads(body))
    except (UnicodeError, ValueError, RecursionError):
        raise TraktError("Trakt returned invalid watched-state data.") from None


def _read(kind, parse, headers, fetch):
    seen = set()
    results = []
    for index in range(1, _MAX_PAGES + 1):
        rows = _page(kind, index, headers, fetch)
        # Trakt may clamp page size. A short page does not mean we are done.
        if not rows:
            return tuple(results)
        for value in rows:
            item = parse(_object(value))
            if item.trakt_id in seen:
                raise TraktError("Trakt returned repeated watched items. Try again later.")
            seen.add(item.trakt_id)
            results.append(item)
    raise TraktError("The watched-state snapshot exceeded its page limit.")


def read_watched(client_id, access_token, *, fetch=_fetch):
    """Read one explicitly authorized snapshot. Never persist tokens or send local media data."""
    for value in (client_id, access_token):
        if not isinstance(value, str) or not _CREDENTIAL.fullmatch(value):
            raise TraktAuthError("A valid Trakt client ID and OAuth access token are required.")
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "trakt-api-version": "2",
        "trakt-api-key": client_id,
        "Authorization": f"Bearer {access_token}",
    }
    return WatchedSnapshot(
        movies=_read("movies", _movie, headers, fetch),
        shows=_read("shows", _show, headers, fetch),
    )
