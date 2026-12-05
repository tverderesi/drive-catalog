"""File classification and duplicate identification."""
import json
import re
import unicodedata
from pathlib import Path

VIDEO = {".mkv", ".mp4", ".avi", ".mov", ".m4v", ".wmv", ".webm", ".mpg", ".mpeg", ".ts"}
AUDIO = {".mp3", ".flac", ".wav", ".aac", ".m4a", ".aiff", ".aif", ".ogg", ".opus", ".wma", ".alac"}
PICTURE = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".heif", ".avif",
           ".bmp", ".tiff", ".tif", ".dng", ".cr2", ".cr3", ".nef", ".arw", ".raf", ".svg"}
MEDIA = VIDEO | AUDIO | PICTURE
# macOS maintains these private service directories on mounted volumes.
MACOS_VOLUME_SYSTEM_DIRS = frozenset({".spotlight-v100", ".fseventsd", ".trashes", ".temporaryitems", ".documentrevisions-v100"})
SYSTEM_VOLUME_DIRS = MACOS_VOLUME_SYSTEM_DIRS | {"$recycle.bin", "system volume information"}
GAME = {".nes", ".sfc", ".smc", ".gb", ".gbc", ".gba", ".nds", ".3ds",
        ".n64", ".z64", ".v64", ".gcm", ".wbfs", ".xci", ".nsp"}
SOFTWARE = {".exe", ".msi", ".msix", ".appimage", ".deb", ".rpm",
            ".dmg", ".pkg", ".apk", ".appx"}
CATEGORIES = ("All types", "Movies & videos", "TV shows", "Music", "Pictures",
              "Games", "Software", "Disc images", "Other")
LIBRARY_CATEGORIES = tuple(category for category in CATEGORIES if category != "Music")
ORGANIZE_FOLDERS = dict(zip(CATEGORIES[1:], ("Movies", "TV Shows", "Music", "Pictures", "Games", "Software", "Disc Images", "Other")))
TV_FOLDERS = {"tv", "tv shows", "tv series", "television", "series"}
GAME_FOLDERS = {"games", "video games", "roms", "steamapps", "gog games"}
SOFTWARE_FOLDERS = {"software", "applications", "apps", "installers"}
QUALITY = {"8k": 4320, "4320p": 4320, "4k": 2160, "2160p": 2160,
           "1440p": 1440, "1080p": 1080, "1080i": 1080, "720p": 720,
           "576p": 576, "480p": 480}
RELEASE = re.compile(r"\b(?:" + "|".join(QUALITY) + r"|uhd|blu[ -]?ray|bdrip|remux|web[ -]?(?:dl|rip)|hdtv|x26[45]|hevc|av1)\b")
RESOLUTION = re.compile(r"\b(?:" + "|".join(QUALITY) + r")\b")
EDITION = re.compile(r"\b(?:extended|directors? cut|theatrical|unrated|uncut|criterion|remastered|final cut|special edition)\b")
EPISODE = re.compile(r"\b(?:s\d{1,2}\s*e\d{1,3}|\d{1,2}x\d{1,3})")
YEAR = re.compile(r"(?<= )(?:19\d{2}|20\d{2})(?=$| )")


def normalized(value):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", value).casefold()))


def video_category(name, folders, fields):
    if name.suffix.casefold() not in VIDEO:
        return None
    tags = json.loads(fields) if fields else {}
    if tags.get("Show") or (tags.get("Season") and tags.get("Episode")):
        return "TV shows"
    if tags.get("Audio codec") and not tags.get("Video codec"):
        return "Music"
    is_episode = EPISODE.search(normalized(name.stem))
    is_tv_folder = any(folder in TV_FOLDERS or re.fullmatch(r"season \d+", folder)
                       for folder in folders)
    return "TV shows" if is_episode or is_tv_folder else "Movies & videos"


def extension_category(name, folders, fields):
    suffix = name.suffix.casefold()
    for extensions, category in ((AUDIO, "Music"), (PICTURE, "Pictures"), (GAME, "Games")):
        if suffix in extensions:
            return category
    return None


def folder_category(name, folders, fields):
    for folder in reversed(folders):
        if folder in GAME_FOLDERS:
            return "Games"
        if folder in SOFTWARE_FOLDERS:
            return "Software"
    return None


def installer_category(name, folders, fields):
    suffix = name.suffix.casefold()
    if suffix in SOFTWARE:
        return "Software"
    if suffix in {".iso", ".img", ".bin", ".cue", ".chd"}:
        return "Disc images"
    return None


CLASSIFICATION_RULES = (video_category, extension_category, folder_category, installer_category)


def content_type(path, root="", fields=None):
    tags = json.loads(fields) if fields else {}
    if tags.get("Category") in CATEGORIES[1:]:
        return tags["Category"]
    # Relative paths from both Windows and POSIX catalogs may appear here.
    parts = path.replace("\\", "/").split("/")
    folders = [normalized(part) for part in root.replace("\\", "/").split("/") if part]
    folders = folders[-1:] + [normalized(part) for part in parts[:-1]]
    name = Path(parts[-1])
    for rule in CLASSIFICATION_RULES:
        category = rule(name, folders, fields)
        if category is not None:
            return category
    return "Other"


def is_system_artifact(name):
    return name.startswith('._') or name.casefold() == '.ds_store'


def ignored_music(path, root="", fields=None):
    """MusicBee owns music collections; hide them from Drive Catalog."""
    relative = path.replace("\\", "/").split("/")
    root_folder = root.replace("\\", "/").rstrip("/").split("/")[-1]
    folders = [root_folder, *relative[:-1]]
    return (Path(relative[-1]).suffix.casefold() in AUDIO
            or any(folder.casefold() in {"music", "musicbee"} for folder in folders)
            or content_type(path, root, fields) == "Music")


def ignored_entry(path, root="", fields=None):
    parts = path.replace("\\", "/").split("/")
    return (any(part.casefold() in SYSTEM_VOLUME_DIRS for part in parts[:-1])
            or is_system_artifact(parts[-1]) or ignored_music(path, root, fields))


def identify(name):
    path = Path(name)
    if path.suffix.casefold() not in VIDEO:
        return "file:" + unicodedata.normalize("NFKC", name).casefold(), 0, "—"
    stem = normalized(path.stem)
    resolution = RESOLUTION.search(stem)
    release = RELEASE.search(stem)
    title = stem[:release.start()].strip() if release and release.start() else stem
    years = list(YEAR.finditer(title))
    if years and not EPISODE.search(title):
        year = years[-1]
        if year.end() == len(title) or EDITION.search(title[year.end():]):
            title = title[:year.end()]
    editions = sorted(set(EDITION.findall(stem)))
    kind = "episode:" if EPISODE.search(stem) else "video:"
    return kind + (title or stem) + "|" + ",".join(editions), (
        QUALITY[resolution[0]] if resolution else 0
    ), (resolution[0].upper() if resolution else "Unknown")


