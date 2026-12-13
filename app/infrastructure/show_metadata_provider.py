"""Fetch a TVmaze show profile, never an episode or a different result."""
import re
from urllib.parse import urlsplit

from app.domain.manual_media import ShowDetails, clean_show_details
from app.infrastructure import online_metadata
from app.infrastructure.local_cover import validated_cover


def fetch_tvmaze_show(match):
    if match.provider != "TVmaze" or type(match.identifier) is not int or match.identifier <= 0:
        raise ValueError("Choose a valid TVmaze show.")
    data = online_metadata._json(f"https://api.tvmaze.com/shows/{match.identifier}")
    if not isinstance(data, dict) or type(data.get("id")) is not int or data["id"] != match.identifier:
        raise ValueError("TVmaze returned a different show. Search and choose the match again.")

    def field(key):
        value = data.get(key)
        return value.replace("\x00", "").strip() if isinstance(value, str) else ""

    title = field("name")
    if not title:
        raise ValueError("TVmaze did not return a title for the selected show.")
    premiered = field("premiered")
    year = premiered[:4] if re.fullmatch(r"[1-9][0-9]{3}-[0-9]{2}-[0-9]{2}", premiered) else ""
    genres = data.get("genres")
    genre = ", ".join(item.replace("\x00", "").strip() for item in genres
                      if isinstance(item, str) and item.strip()) if isinstance(genres, list) else ""
    overview = online_metadata._plain(field("summary")).replace("\x00", "")
    details = clean_show_details(ShowDetails(title[:250], year, genre[:250], overview[:4000]))

    image = data.get("image")
    url = image.get("medium") if isinstance(image, dict) else None
    cover = None
    if isinstance(url, str):
        try:
            parsed = urlsplit(url)
            if (parsed.scheme == "https" and parsed.netloc.lower() == "static.tvmaze.com"
                    and not parsed.fragment):
                png = online_metadata.artwork_png(url)
                cover = validated_cover(png) if png else None
        except ValueError:
            pass  # Missing or invalid artwork must not erase an existing cover.
    return details, cover
