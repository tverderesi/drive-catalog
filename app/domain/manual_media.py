"""Manual catalog metadata values. Group identity is not a display title."""
from dataclasses import dataclass
from enum import Enum
from unicodedata import normalize


class ArtworkChange(Enum):
    KEEP = "keep"
    REMOVE = "remove"


KEEP = ArtworkChange.KEEP
REMOVE = ArtworkChange.REMOVE


@dataclass(frozen=True)
class ShowDetails:
    title: str = ""
    year: str = ""
    genre: str = ""
    overview: str = ""
    artwork: bytes | None = None


@dataclass(frozen=True)
class ShowInfoPreview:
    key: str
    provider_id: int
    previous: ShowDetails | None
    details: ShowDetails
    cover: bytes | None


def show_identity(group_title):
    if not isinstance(group_title, str):
        raise ValueError("The show key must be text.")
    key = normalize("NFC", " ".join(group_title.split())).casefold()
    if not key or len(key) > 512 or any(ord(char) < 32 for char in key):
        raise ValueError("Choose a valid TV show before saving its details.")
    return key


def clean_show_details(details):
    values = []
    for value, limit in zip((details.title, details.year, details.genre, details.overview), (250, 4, 250, 4000)):
        if not isinstance(value, str) or "\x00" in value or len(value.strip()) > limit:
            raise ValueError(f"One of the metadata fields exceeds its {limit}-character limit.")
        values.append(value.strip())
    year = values[1]
    if year and (len(year) != 4 or not year.isascii() or not year.isdecimal() or int(year) < 1000):
        raise ValueError("Enter a four-digit year, or leave it blank.")
    return ShowDetails(*values)
