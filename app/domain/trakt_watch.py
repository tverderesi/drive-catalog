"""Read-only watched-state snapshot returned by the optional Trakt connector."""

from dataclasses import dataclass


@dataclass(frozen=True)
class WatchedMovie:
    trakt_id: int
    title: str
    year: int | None


@dataclass(frozen=True, order=True)
class WatchedEpisode:
    season: int
    episode: int


@dataclass(frozen=True)
class WatchedShow:
    trakt_id: int
    title: str
    year: int | None
    episodes: tuple[WatchedEpisode, ...]


@dataclass(frozen=True)
class WatchedSnapshot:
    movies: tuple[WatchedMovie, ...]
    shows: tuple[WatchedShow, ...]
