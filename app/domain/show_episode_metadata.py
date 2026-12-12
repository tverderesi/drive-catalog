"""Immutable review plans for exact season/episode matches."""

from collections import Counter
from dataclasses import dataclass
import re
from pathlib import PurePosixPath
from unicodedata import normalize

SHOW_METADATA_FIELDS = frozenset(("Title", "Date", "Overview", "Metadata source", "Source URL"))
MAX_SHOW_FILES = 10_000


def show_key(title):
    return normalize("NFC", " ".join(title.split())).casefold()


# A single file covering several episodes is not a safe one-to-one match.
_MULTI = re.compile(r"(?i)(?:s\d{1,2}[ ._-]*e\d{1,3}|\d{1,2}x\d{1,3})(?:[ ._]*e\d|[-–][ ._]*(?:e\d|\d{1,3}(?=$|[ ._\-])))")
_EPISODE_MARKER = re.compile(r"(?i)(?:\b|_)(?:s\d{1,2}[ ._-]*e\d{1,3}|\d{1,2}x\d{1,3})")


def episode_coordinates(path, tags):
    stem = PurePosixPath(path.replace("\\", "/")).stem
    if _MULTI.search(stem) or len(_EPISODE_MARKER.findall(stem)) > 1:
        return None
    season, number = (str(tags.get(key, "")) for key in ("Season", "Episode"))
    if not all(s.isascii() and s.isdecimal() and len(s) <= 3 for s in (season, number)):
        return None
    return int(season), int(number)


@dataclass(frozen=True)
class CatalogEpisode:
    drive: str
    path: str
    coordinates: tuple[int, int] | None
    title: str
    revision: str


@dataclass(frozen=True)
class ProviderEpisode:
    coordinates: tuple[int, int]
    updates: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class EpisodeChange:
    target: CatalogEpisode
    updates: tuple[tuple[str, str], ...] = ()
    skipped: str = ""


@dataclass(frozen=True)
class ShowEpisodePlan:
    key: str
    provider_title: str
    changes: tuple[EpisodeChange, ...]

    @property
    def matched_count(self):
        return sum(bool(change.updates) for change in self.changes)


def plan_updates(key, provider_title, catalog, episodes):
    candidates = {episode.coordinates: episode.updates for episode in episodes}
    counts = Counter(episode.coordinates for episode in episodes)
    changes = []
    for target in catalog:
        coords = target.coordinates
        if not coords:
            change = EpisodeChange(target, skipped="No single season and episode number")
        elif counts[coords] > 1:
            change = EpisodeChange(target, skipped="Provider lists multiple matches")
        elif not candidates.get(coords):
            change = EpisodeChange(target, skipped="No exact provider match")
        else:
            change = EpisodeChange(target, candidates[coords])
        changes.append(change)
    return ShowEpisodePlan(key, provider_title, tuple(changes))
