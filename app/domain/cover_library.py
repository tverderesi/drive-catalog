"""Read-model rules for a library of files and TV collections."""
from dataclasses import dataclass
from pathlib import PurePosixPath
import re
from unicodedata import normalize

from app.domain.media_tags import MediaTag

SORT_KEYS = ("Title", "Drive", "File size")
EPISODE_SORT = "Season / episode"


@dataclass(frozen=True)
class Cover:
    item: str
    drive: str
    path: str
    title: str
    size: int
    category: str = ""
    show: str = ""
    season: str = ""
    episode: str = ""
    has_artwork: bool = False
    technical: tuple[MediaTag, ...] = ()
    year: str = ""
    director: str = ""


def release_year(value):
    """Only use an explicit year or ISO-like date, not an arbitrary number."""
    match = re.match(r"^([12][0-9]{3})(?:$|-[0-9]{2}-[0-9]{2}$)", str(value).strip())
    return match[1] if match else ""


def movie_caption(title, year, width=24):
    suffix = f" ({year})" if year else ""
    if suffix and title.endswith(suffix):
        title = title[:-len(suffix)]
    budget = max(5, width - len(suffix))
    if len(title) > budget:
        title = title[:budget - 3].rstrip() + "..."
    return title + suffix


def episode_title(path, title, episode):
    """Keep a saved title; simplify the file-derived episode caption."""
    stem = PurePosixPath(path.replace(chr(92), "/")).stem
    if title and title != stem:
        clean = re.sub(r"(?i)\s+[([](?:[0-9]{3,4}[pi]|4k|8k)(?:[ ._-].*)?[)\]]?\s*$",
                       "", title).rstrip()
        return clean or title
    tail = re.split(r"(?i)(?:^|[._ -])(?:s[0-9]{1,2}[._ -]*e[0-9]{1,3}|[0-9]{1,2}x[0-9]{1,3})", stem, maxsplit=1)
    if len(tail) != 2:
        return title or stem
    release = re.split(
        r"(?i)(?:^|[._ (\[-])(?:[0-9]{3,4}[pi]|4k|8k|hevc|x26[45]|av1|web[._ -]?dl|bluray|amzn|(?:8|10|12)bit)(?:$|[._ )\]-])",
        tail[1], maxsplit=1,
    )[0]
    clean = re.sub(r"[._]+", " ", release).strip(" -([")
    return clean or (f"Episode {episode}" if episode else title or stem)


def episode_order(cover):
    def numeric(value):
        return (0, int(value)) if value.isascii() and value.isdecimal() and len(value) <= 3 else (1, 0)
    return numeric(cover.season), numeric(cover.episode), cover.title.casefold(), cover.drive.casefold(), cover.path


@dataclass(frozen=True)
class ShowGroup:
    key: str
    title: str
    episodes: tuple[Cover, ...]

    @property
    def episode_count(self):
        keys = set()
        for cover in self.episodes:
            season, episode, *_ = episode_order(cover)
            keys.add((season, episode) if season[0] == episode[0] == 0 else (cover.drive, cover.path))
        return len(keys)

    @property
    def season_count(self):
        seasons = {episode_order(cover)[0] for cover in self.episodes}
        return sum(kind == 0 and number > 0 for kind, number in seasons)

    @property
    def artwork(self):
        return next((cover for cover in self.episodes if cover.has_artwork), None)

    @property
    def drives(self):
        return sorted({cover.drive for cover in self.episodes}, key=lambda drive: (drive.casefold(), drive))


def collect_shows(covers):
    singles = []
    grouped = {}
    for cover in covers:
        title = " ".join(cover.show.split())
        if cover.category != "TV shows" or not title:
            singles.append(cover)
            continue
        key = normalize("NFC", title).casefold()
        grouped.setdefault(key, []).append(cover)
    shows = [
        ShowGroup(key, " ".join(episodes[0].show.split()), tuple(sorted(episodes, key=episode_order)))
        for key, episodes in grouped.items()
    ]
    return [*singles, *shows]


def ordered_covers(covers, sort_by, descending):
    if sort_by == EPISODE_SORT:
        return sorted(covers, key=episode_order, reverse=descending)

    def key(cover):
        title = cover.title.casefold()
        if isinstance(cover, ShowGroup):
            drive = cover.drives[0]
            size = sum(episode.size for episode in cover.episodes)
            path = cover.key
        else:
            drive, size, path = cover.drive, cover.size, cover.path
        primary = {"Title": title, "Drive": drive.casefold(), "File size": size}[sort_by]
        return primary, title, drive.casefold(), path.casefold(), drive, path

    return sorted(covers, key=key, reverse=descending)
