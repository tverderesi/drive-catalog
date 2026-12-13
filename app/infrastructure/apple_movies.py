"""Key-free factual metadata from the Apple iTunes Store movie catalog."""

from datetime import date
import re
from urllib.parse import urlencode, urlparse

APPLE_MOVIES = "Apple Movies"
SEARCH = "https://itunes.apple.com/search?"
LOOKUP = "https://itunes.apple.com/lookup?"


def storefront_code(value):
    if not re.fullmatch(r"[A-Za-z]{2}", value.strip()):
        raise ValueError("Use a two-letter Apple store country, such as BR or US.")
    return value.strip().upper()


def movie_reference(value, storefront):
    """Extract a trusted numeric iTunes identifier without requesting the pasted URL."""
    if re.fullmatch(r"[0-9]{1,19}", value):
        return int(value), storefront_code(storefront)
    if not value.lower().startswith(("https://", "http://")):
        if value.startswith(("/", "~/", "\\")) or re.match(r"(?i)^[a-z][a-z0-9+.-]*:", value):
            raise ValueError("Enter a movie title or iTunes ID, not a file path or another link.")
        return None
    try:
        link = urlparse(value)
        if (link.scheme == "https" and link.hostname == "itunes.apple.com" and link.username is None
                and link.password is None and link.port in (None, 443)):
            match = re.fullmatch(r"/(?:([A-Za-z]{2})/)?movie/[^/]+/id([0-9]{1,19})/?", link.path)
            if match:
                return int(match[2]), storefront_code(match[1] or storefront)
    except ValueError:
        pass
    raise ValueError("Paste a legacy iTunes movie link with a numeric id, or enter the numeric id directly.")


def _store_link(value):
    try:
        url = urlparse(value)
        if (url.scheme == "https" and url.hostname in {"itunes.apple.com", "tv.apple.com"}
                and url.username is None and url.password is None and url.port in (None, 443)):
            return value if value.isprintable() and len(value) <= 800 else ""
    except (AttributeError, TypeError, ValueError):
        pass
    return ""


def _movie(row):
    if not isinstance(row, dict) or row.get("kind") != "feature-movie":
        return None
    identifier, title = row.get("trackId"), row.get("trackName")
    if type(identifier) is not int or not 0 < identifier <= 2**63 - 1 or not isinstance(title, str) or not title.strip():
        return None
    fields = {"Title": " ".join(title.split())[:400]}
    try:
        fields["Date"] = date.fromisoformat(row.get("releaseDate", "")[:10]).isoformat()
    except (TypeError, ValueError):
        pass
    if isinstance(genre := row.get("primaryGenreName"), str) and genre.strip():
        fields["Genre"] = " ".join(genre.split())[:100]
    if link := _store_link(row.get("trackViewUrl")):
        fields["Source URL"] = link
    return identifier, fields


def _results(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        raise ValueError("Apple returned an invalid movie response.")
    return [_movie(row) for row in payload["results"][:30] if isinstance(row, dict)]


def search_movies(request_json, title, year, storefront):
    if not title or len(title) > 180:
        raise ValueError("Enter a movie title of up to 180 characters.")
    region = storefront_code(storefront)
    params = {"term": title, "media": "movie", "entity": "movie", "country": region,
              "limit": 25, "explicit": "No"}
    results = {}
    for result in _results(request_json(SEARCH + urlencode(params))):
        if result:
            identifier, fields = result
            results.setdefault(identifier, fields)
    candidates = list(results.items())
    if year:
        exact = [candidate for candidate in candidates if candidate[1].get("Date", "").startswith(year + "-")]
        if exact:
            return exact
    # A storefront can list a different release year from the catalog entry.
    # Keep those candidates for explicit review rather than presenting an empty search.
    return candidates


def movie_details(request_json, identifier, storefront):
    if type(identifier) is not int or not 0 < identifier <= 2**63 - 1:
        raise ValueError("Choose a valid Apple movie result.")
    params = {"id": identifier, "country": storefront_code(storefront), "entity": "movie"}
    matches = [fields for result in _results(request_json(LOOKUP + urlencode(params))) if result
               for key, fields in (result,) if key == identifier]
    if len(matches) != 1:
        raise ValueError("Apple no longer lists the selected movie in this store. Search again.")
    return {"Metadata source": APPLE_MOVIES, **matches[0]}
