"""Read-only catalog snapshots exchanged through a folder chosen by the user."""
from base64 import b64decode, b64encode
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
import gzip
from itertools import islice
import json
import os
from pathlib import Path, PurePosixPath
import re
import sqlite3
import stat
from tempfile import NamedTemporaryFile
from uuid import UUID, uuid4

from app.domain.classification import content_type, ignored_entry

MAX_FILES = 50_000
MAX_DRIVES = 500
MAX_PEERS = 12
MAX_FOLDER_BYTES = 180 * 1024 * 1024
MAX_FOLDER_ENTRIES = 80_000
MAX_ART = 650_000
MAX_GZIP = 50 * 1024 * 1024
MAX_JSON = 160 * 1024 * 1024
NAME = re.compile(r"drive-catalog-([a-f0-9]{32})\.dccatalog\Z")
PUBLIC_FIELDS = ("Title", "Date", "Genre", "Director", "Artist", "Album", "Show", "Season", "Episode",
                 "Video codec", "Video bit depth", "Video field order", "Audio channels", "Audio layout", "Dimensions", "Overview")
PNG = b"\x89PNG\r\n\x1a\n"


class SnapshotError(ValueError):
    """Metadata could not be exchanged without losing or trusting data."""


@dataclass(frozen=True)
class CatalogEntry:
    drive: str
    relative_path: str
    category: str
    size: int
    resolution: str
    tags: dict[str, str]
    artwork: bytes | None = None


@dataclass(frozen=True)
class SyncedShow:
    key: str
    title: str
    year: str
    genre: str
    overview: str
    artwork: bytes | None = None


@dataclass(frozen=True)
class Snapshot:
    source: str
    device: str
    updated: str
    drives: tuple[str, ...]
    entries: tuple[CatalogEntry, ...]
    shows: tuple[SyncedShow, ...]


def _safe_text(value, size, required=False):
    if not isinstance(value, str) or len(value) > size or (required and not value.strip()) or any(
        ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF for ch in value
    ):
        raise SnapshotError("The shared catalog contains invalid text.")
    return value


def _relative(value):
    value = _safe_text(value, 2048, required=True).replace("\\", "/")
    path = PurePosixPath(value)
    if path.is_absolute() or not path.parts or ":" in value or any(part in {"", ".", ".."} for part in value.split("/")):
        raise SnapshotError("The catalog contains a nonportable file location.")
    return value


def _source(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{32}", value):
        raise SnapshotError("The device identity is invalid.")
    return UUID(hex=value).hex


def device_id(database):
    path = Path(database).with_name("sync-device-id.txt")
    if path.is_symlink():
        raise SnapshotError("The local device identity is not a regular file.")
    try:
        with path.open("x", encoding="ascii") as stream:
            identity = uuid4().hex
            stream.write(identity)
            return identity
    except FileExistsError:
        with path.open(encoding="ascii") as stream:
            return _source(stream.read(33))


def _object(value, names):
    if not isinstance(value, dict) or set(value) != set(names):
        raise SnapshotError("The shared catalog format is invalid or unsupported.")
    return value


def _items(value, limit):
    if not isinstance(value, list) or len(value) > limit:
        raise SnapshotError("The shared catalog has too many entries or is invalid.")
    return value


def _check_cover(data):
    if data is None:
        return None
    if not isinstance(data, bytes) or not 24 <= len(data) <= MAX_ART or not data.startswith(PNG) or data[12:16] != b"IHDR":
        raise SnapshotError("The shared catalog contains invalid artwork.")
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    if not (0 < width <= 1024 and 0 < height <= 1024 and width * height <= 750_000):
        raise SnapshotError("The shared catalog contains oversized artwork.")
    return data


def _art_from_wire(value):
    if value is None:
        return None
    if not isinstance(value, str) or len(value) > (MAX_ART + 2) // 3 * 4:
        raise SnapshotError("The shared catalog artwork is too large.")
    try:
        return _check_cover(b64decode(value, validate=True))
    except (ValueError, TypeError) as error:
        raise SnapshotError("The shared catalog contains invalid artwork.") from error


def _art_to_wire(value):
    if not value:
        return None
    try:
        return b64encode(_check_cover(bytes(value))).decode("ascii")
    except (SnapshotError, TypeError, ValueError):
        # Old or unsupported artwork never prevents sharing the inventory.
        return None


def _tags(value):
    if not isinstance(value, dict) or not value.keys() <= set(PUBLIC_FIELDS):
        raise SnapshotError("The shared catalog contains unsupported tags.")
    return {key: _safe_text(tag, 4000 if key == "Overview" else 700) for key, tag in value.items()}


def _published_text(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", value):
        raise SnapshotError("The snapshot date is invalid.")
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as error:
        raise SnapshotError("The snapshot date is invalid.") from error
    return value


def from_document(raw, expected_source):
    if not isinstance(raw, dict) or type(raw.get("version")) is not int or raw["version"] != 1:
        raise SnapshotError("The shared catalog version is unsupported.")
    doc = _object(raw, ("version", "source", "device", "updated", "drives", "entries", "shows"))
    identity = _source(doc["source"])
    if identity != expected_source:
        raise SnapshotError("The snapshot name and device identity do not match.")
    drives = tuple(_safe_text(x, 128, required=True) for x in _items(doc["drives"], MAX_DRIVES))
    drive_keys = set(drives)
    if len(drive_keys) != len(drives):
        raise SnapshotError("The shared catalog contains repeated drives.")
    entries = []
    seen = set()
    for row in _items(doc["entries"], MAX_FILES):
        row = _object(row, ("drive", "path", "category", "bytes", "resolution", "tags", "cover"))
        drive = _safe_text(row["drive"], 128, required=True)
        relative = _relative(row["path"])
        size = row["bytes"]
        key = drive, relative
        if drive not in drive_keys or key in seen or type(size) is not int or not 0 <= size <= 2**63 - 1:
            raise SnapshotError("The shared catalog contains an invalid or repeated file.")
        seen.add(key)
        entries.append(CatalogEntry(drive, relative, _safe_text(row["category"], 80), size,
                                    _safe_text(row["resolution"], 80), _tags(row["tags"]), _art_from_wire(row["cover"])))
    shows = []
    show_keys = set()
    for row in _items(doc["shows"], MAX_FILES):
        row = _object(row, ("key", "title", "year", "genre", "overview", "cover"))
        key = _safe_text(row["key"], 512, required=True)
        if key in show_keys:
            raise SnapshotError("The shared catalog contains repeated show details.")
        show_keys.add(key)
        shows.append(SyncedShow(key, _safe_text(row["title"], 250), _safe_text(row["year"], 4),
                                _safe_text(row["genre"], 250), _safe_text(row["overview"], 4000), _art_from_wire(row["cover"])))
    return Snapshot(identity, _safe_text(doc["device"], 80, required=True), _published_text(doc["updated"]),
                    drives, tuple(entries), tuple(shows))


def _regular(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
        raise SnapshotError("The snapshot is not a regular downloaded file.")
    return info


def read_snapshot(path):
    path = Path(path)
    match = NAME.fullmatch(path.name)
    if not match:
        raise SnapshotError("Choose a Drive Catalog snapshot.")
    try:
        if _regular(path).st_size > MAX_GZIP:
            raise SnapshotError("The catalog snapshot is too large.")
        with gzip.open(path, "rb") as stream:
            payload = stream.read(MAX_JSON + 1)
            if len(payload) > MAX_JSON:
                raise SnapshotError("The catalog snapshot exceeds the expanded size limit.")
            raw = json.loads(payload)
        return from_document(raw, match[1])
    except (OSError, EOFError, UnicodeError, RecursionError, json.JSONDecodeError) as error:
        raise SnapshotError("The snapshot is unavailable, incomplete, or invalid.") from error


def _safe_export_tag(value, limit):
    if not isinstance(value, str):
        return ""
    return _safe_text(" ".join(value.split())[:limit], limit)


def _write_document(database, device, identity, stream, include_artwork):
    """Stream one consistent read transaction; never save or query a mount path externally."""
    uri = Path(database).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=10)) as db:
        db.row_factory = sqlite3.Row
        db.create_function("content_type", 3, content_type, deterministic=True)
        db.create_function("ignored_entry", 3, ignored_entry, deterministic=True)
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        drives = [_safe_text(row[0], 128, required=True) for row in db.execute("SELECT label FROM drives ORDER BY label")]
        if len(drives) > MAX_DRIVES:
            raise SnapshotError("The catalog contains too many drives to publish.")
        header = {"version": 1, "source": identity, "device": device,
                  "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "drives": drives}
        stream.write(json.dumps(header, ensure_ascii=True, separators=(",", ":"))[:-1].encode("ascii") + b',"entries":[')
        art_column = "CASE WHEN length(artwork) <= 650000 THEN artwork END" if include_artwork else "NULL"
        count = 0
        seen = set()
        for row in db.execute(f"""SELECT files.drive, files.path, files.size, files.resolution, fields,
                               content_type(files.path, root, fields) AS category, {art_column} AS picture
                               FROM files JOIN drives ON drives.label=files.drive LEFT JOIN file_details USING(drive,path)
                               WHERE NOT ignored_entry(files.path, root, fields) ORDER BY files.drive, files.path LIMIT ?""",
                              (MAX_FILES + 1,)):
            if count >= MAX_FILES:
                raise SnapshotError("The catalog has too many files to publish as one snapshot.")
            fields = json.loads(row["fields"] or "{}")
            tags = {tag: _safe_export_tag(fields[tag], 4000 if tag == "Overview" else 700) for tag in PUBLIC_FIELDS
                    if tag in fields and isinstance(fields[tag], str)}
            key = row["drive"], _relative(row["path"])
            size = row["size"]
            if key in seen or type(size) is not int or not 0 <= size <= 2**63 - 1:
                raise SnapshotError("A catalog path or size is not portable. Rescan the affected drive.")
            seen.add(key)
            item = {"drive": key[0], "path": key[1], "category": _safe_text(row["category"], 80),
                    "bytes": size, "resolution": _safe_text(row["resolution"] or "", 80), "tags": tags,
                    "cover": _art_to_wire(row["picture"])}
            if count:
                stream.write(b",")
            stream.write(json.dumps(item, ensure_ascii=True, separators=(",", ":")).encode("ascii"))
            count += 1
            if stream.tell() > MAX_JSON:
                raise SnapshotError("This snapshot is too large. Try publishing without artwork.")
        stream.write(b'],"shows":[')
        for index, row in enumerate(db.execute(f"""SELECT show_key,title,year,genre,overview,{art_column} AS picture
                                                  FROM show_details ORDER BY show_key LIMIT ?""", (MAX_FILES + 1,))):
            if index >= MAX_FILES:
                raise SnapshotError("There are too many show details to publish.")
            item = {"key": _safe_text(row["show_key"], 512, required=True), "title": _safe_export_tag(row["title"], 250),
                    "year": _safe_export_tag(row["year"], 4), "genre": _safe_export_tag(row["genre"], 250),
                    "overview": _safe_export_tag(row["overview"], 4000),
                    "cover": _art_to_wire(row["picture"])}
            if index:
                stream.write(b",")
            stream.write(json.dumps(item, ensure_ascii=True, separators=(",", ":")).encode("ascii"))
            if stream.tell() > MAX_JSON:
                raise SnapshotError("This snapshot is too large. Try publishing without artwork.")
        stream.write(b"]}")
        return count


def catalog_revision(database):
    """Cheap local change detection; ignore SQLite's read-only shared-memory file."""
    path = Path(database)
    revision = []
    for candidate in (path, path.with_name(path.name + "-wal")):
        try:
            info = candidate.stat()
            revision.append((info.st_mtime_ns, info.st_size, info.st_ino))
        except FileNotFoundError:
            revision.append(None)
    return tuple(revision)


def publish_snapshot(database, folder, device, *, artwork=False):
    folder = Path(folder).resolve(strict=True)
    if not folder.is_dir():
        raise SnapshotError("Choose an existing shared folder.")
    device = _safe_text(device.strip(), 80, required=True)
    identity = device_id(database)
    destination = folder / f"drive-catalog-{identity}.dccatalog"
    if destination.exists() or destination.is_symlink():
        read_snapshot(destination)  # Never replace a link or unrelated/incomplete file.
    stage = None
    try:
        with NamedTemporaryFile(dir=folder, prefix=".catalog-", suffix=".tmp", delete=False) as file:
            stage = Path(file.name)
            with gzip.GzipFile(filename="", fileobj=file, mode="wb", mtime=0) as stream:
                count = _write_document(database, device, identity, stream, artwork)
            file.flush()
            os.fsync(file.fileno())
        if stage.stat().st_size > MAX_GZIP:
            raise SnapshotError("This snapshot is too large. Try publishing without artwork.")
        os.replace(stage, destination)
        return destination, count
    finally:
        if stage is not None:
            stage.unlink(missing_ok=True)


def read_shared_folder(folder, previous=None):
    """Only read the selected directory's snapshot files; keep good versions on a partial refresh."""
    root = Path(folder).resolve(strict=True)
    paths = sorted(islice((p for p in root.iterdir() if NAME.fullmatch(p.name)), MAX_PEERS + 1))
    if len(paths) > MAX_PEERS:
        raise SnapshotError(f"Choose a folder with at most {MAX_PEERS} publishing devices.")
    current = {}
    pending = 0
    previous = previous or {}
    count = 0
    artwork_bytes = 0
    for path in paths:
        prior = previous.get(path.name)
        try:
            info = _regular(path)
            stamp = info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size
            next_peer = prior if prior and stamp == prior[0] else (stamp, read_snapshot(path))
        except (OSError, SnapshotError):
            pending += 1
            next_peer = prior
        if next_peer is not None:
            snapshot = next_peer[1]
            entries = len(snapshot.entries) + len(snapshot.shows)
            media_bytes = sum(len(item.artwork or b"") for item in (*snapshot.entries, *snapshot.shows))
            if count + entries > MAX_FOLDER_ENTRIES or artwork_bytes + media_bytes > MAX_FOLDER_BYTES:
                raise SnapshotError("These devices exceed the combined snapshot limit. Choose a folder with fewer snapshots.")
            count += entries
            artwork_bytes += media_bytes
            current[path.name] = next_peer
    return current, pending
