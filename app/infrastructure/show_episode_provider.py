"""TVmaze show-episode list, using only the explicitly chosen provider ID."""

from urllib.parse import urlparse

from app.domain.show_episode_metadata import ProviderEpisode
from app.infrastructure import online_metadata


def fetch_tvmaze_episodes(match):
    if match.provider != "TVmaze" or type(match.identifier) is not int or match.identifier <= 0:
        raise ValueError("Choose a valid TVmaze show.")
    payload = online_metadata._json(f"https://api.tvmaze.com/shows/{match.identifier}/episodes?specials=1")
    if not isinstance(payload, list) or len(payload) > 20_000:
        raise ValueError("TVmaze returned an invalid episode list.")
    episodes = []
    for item in payload:
        if not isinstance(item, dict):
            raise ValueError("TVmaze returned invalid episode details.")
        season, number = item.get("season"), item.get("number")
        if any(type(value) is not int or not 0 <= value <= 999 for value in (season, number)):
            continue
        fields = {"Metadata source": "TVmaze"}
        for source, target in (("name", "Title"), ("summary", "Overview"), ("airdate", "Date"), ("url", "Source URL")):
            value = item.get(source)
            if not isinstance(value, str) or not value.strip():
                continue
            value = online_metadata._plain(value) if source == "summary" else value.strip()
            if source == "url":
                try:
                    parsed = urlparse(value)
                    if parsed.hostname not in {"tvmaze.com", "www.tvmaze.com"} or parsed.scheme not in {"http", "https"}:
                        continue
                except ValueError:
                    continue
            if value:
                fields[target] = value[:4000]
        updates = tuple(fields.items()) if len(fields) > 1 else ()
        episodes.append(ProviderEpisode((season, number), updates))
    return tuple(episodes)
