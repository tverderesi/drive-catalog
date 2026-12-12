"""Preview and apply a single-file, same-directory catalog rename."""
import json
import os
import re
import stat
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from unicodedata import normalize

from app.application.organizer import update_catalog_path
from app.domain.classification import identify, is_system_artifact
from app.infrastructure.database import open_db
from app.infrastructure.filesystem import rename_exclusive


_COMPANION_SUFFIXES = {".ass", ".idx", ".jpeg", ".jpg", ".nfo", ".png", ".srt",
                       ".ssa", ".sub", ".vtt", ".webp"}
_RESERVED = re.compile(r"(?:CON(?:IN\$|OUT\$)?|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])", re.I)


@dataclass(frozen=True)
class RenamePlan:
    label: str
    root: Path
    source: str
    destination: str
    size: int
    _file: tuple[int, int, int, int]
    _parent: tuple[int, int]
    _root: tuple[int, int]


def _fold(name):
    return normalize("NFC", name).casefold()


def _new_filename(source, new_stem):
    stem = new_stem.strip()
    name = stem + source.suffix
    if (not stem or stem.startswith(".") or stem.endswith(".") or
            any(ord(c) < 32 or c in '<>:"/\\|?*' for c in stem) or
            _RESERVED.fullmatch(stem.split(".", 1)[0].rstrip()) or
            len(os.fsencode(name)) > 255 or len(name.encode("utf-16-le")) > 510 or
            Path(name).suffix != source.suffix or is_system_artifact(name)):
        raise ValueError("Enter a valid file name without its extension.")
    if _fold(name) == _fold(source.name):
        raise ValueError("Choose a different name. Case-only renames are not supported.")
    return name


def _identity(info):
    return info.st_dev, info.st_ino


def _regular_prefix(path):
    info = path.lstat()
    if (not stat.S_ISDIR(info.st_mode) or path.resolve(strict=True) != path or
            getattr(path, "is_junction", lambda: False)()):
        raise OSError("The cataloged drive or parent folder is no longer safe.")
    return info


def _inspect(db, label, relative, new_stem):
    row = db.execute("""SELECT drives.root, files.size, file_details.fields
        FROM files JOIN drives ON drives.label=files.drive
        LEFT JOIN file_details USING (drive,path) WHERE files.drive=? AND files.path=?""",
                     (label, relative)).fetchone()
    if row is None:
        raise ValueError("This file is no longer cataloged.")
    path = Path(relative)
    root = Path(row["root"])
    if (not root.is_absolute() or not path.name or path.anchor or ".." in path.parts or
            is_system_artifact(path.name)):
        raise OSError("This cataloged path cannot be safely renamed.")
    target = path.with_name(_new_filename(path, new_stem))
    try:
        root_info = _regular_prefix(root)
        source = root / path
        parent_info = _regular_prefix(source.parent)
        info = source.lstat()
    except FileNotFoundError as error:
        raise OSError("Reconnect the original drive and rescan before renaming.") from error
    fields = json.loads(row["fields"]) if row["fields"] else {}
    if (not stat.S_ISREG(info.st_mode) or info.st_size != row["size"] or
            info.st_dev != root_info.st_dev or parent_info.st_dev != root_info.st_dev or
            fields.get("Modified") != datetime.fromtimestamp(info.st_mtime).isoformat(timespec="seconds")):
        raise OSError("The file changed since the scan. Rescan before renaming.")
    source_stem = _fold(path.stem)
    for neighbor in source.parent.iterdir():
        if _fold(neighbor.name) == _fold(target.name):
            raise FileExistsError("A file or folder already has that name.")
        if (neighbor.name != path.name and neighbor.suffix.casefold() in _COMPANION_SUFFIXES
                and _fold(neighbor.name).startswith(source_stem + ".")):
            raise OSError("A companion subtitle, metadata file, or artwork shares this name. Leave them together.")
    if db.execute("""SELECT 1 FROM files WHERE drive=? AND path=?
        UNION ALL SELECT 1 FROM metadata_overrides WHERE drive=? AND path=?""",
                  (label, str(target), label, str(target))).fetchone():
        raise FileExistsError("That name is already cataloged. Rescan before renaming.")
    return (RenamePlan(label, root, relative, str(target), info.st_size,
                       (*_identity(info), info.st_mtime_ns, info.st_ctime_ns),
                       _identity(parent_info), _identity(root_info)), fields)


def plan_rename(database, label, relative, new_stem):
    """Return a read-only preview; new_stem must not include the kept extension."""
    with closing(open_db(database)) as db:
        plan, _ = _inspect(db, label, relative, new_stem)
    return plan


def apply_rename(database, plan):
    """Apply an approved preview without overwrites; return its new catalog key."""
    source = plan.root / plan.source
    destination = plan.root / plan.destination
    renamed = False
    with closing(open_db(database)) as db:
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                verified, fields = _inspect(db, plan.label, plan.source, destination.stem)
                if verified != plan:
                    raise OSError("The drive or file changed after preview. Rescan and try again.")
                update_catalog_path(db, plan.label, plan.source, plan.destination)
                match_key, quality, resolution = identify(destination.name)
                if fields.get("Resolution source") == "Video stream":
                    db.execute("UPDATE files SET match_key=? WHERE drive=? AND path=?",
                               (match_key, plan.label, plan.destination))
                else:
                    db.execute("UPDATE files SET match_key=?, quality=?, resolution=? WHERE drive=? AND path=?",
                               (match_key, quality, resolution, plan.label, plan.destination))
                    if "Resolution source" in fields or quality:
                        if quality:
                            fields["Resolution source"] = "Filename"
                        else:
                            fields.pop("Resolution source")
                        db.execute("UPDATE file_details SET fields=? WHERE drive=? AND path=?",
                                   (json.dumps(fields, ensure_ascii=False), plan.label, plan.destination))
                rename_exclusive(source, destination, allow_reservation=False)
                renamed = True
        except Exception:
            if renamed:
                # SQLite's context manager rolls back a failed transaction.
                # Recover only when the database confirms the old catalog key.
                try:
                    if db.in_transaction or not db.execute(
                        "SELECT 1 FROM files WHERE drive=? AND path=?",
                        (plan.label, plan.source),
                    ).fetchone():
                        raise OSError("Catalog outcome could not be confirmed.")
                    moved_info = destination.lstat()
                    if not stat.S_ISREG(moved_info.st_mode) or _identity(moved_info) != plan._file[:2]:
                        raise OSError("Destination changed during recovery.")
                    rename_exclusive(destination, source, allow_reservation=False)
                except OSError as error:
                    raise OSError(f"File was renamed to {destination}; rescan required: {error}") from error
            raise
    return plan.destination
