"""Drive traversal and transactional inventory scans."""
import json
import os
import shutil
import stat
from contextlib import closing
from datetime import datetime
from pathlib import Path
from app.domain.classification import SYSTEM_VOLUME_DIRS, MEDIA, VIDEO, AUDIO, PICTURE, identify, content_type, is_system_artifact
from app.infrastructure.database import open_db
from app.infrastructure.drive_registry import available_label
from app.infrastructure.media_metadata import inspect_media, thumbnail

def walk_files(root, *, exclude_music=False):
    def fail(error):
        raise error

    for directory, folders, files in os.walk(root, onerror=fail):
        base = Path(directory)
        folders[:] = [name for name in folders
                      if not (base == root and name.casefold() in SYSTEM_VOLUME_DIRS)
                      and not (exclude_music and name.casefold() in {"music", "musicbee"})
                      and not (base / name).is_symlink()
                      and not getattr(base / name, "is_junction", lambda: False)()]
        for name in files:
            if is_system_artifact(name):
                continue
            path = base / name
            metadata = path.lstat()
            if stat.S_ISREG(metadata.st_mode):
                yield path, metadata


def scan(database, label, root, progress, replace=False):
    if not root.is_dir():
        raise OSError(f"Folder unavailable: {root}")
    batch = []
    details = []
    count = 0
    processed = 0
    ffprobe = shutil.which("ffprobe")
    ffmpeg = shutil.which("ffmpeg")
    thumbnail.cache_clear()

    def flush(db):
        db.executemany("INSERT INTO files VALUES (?, ?, ?, ?, ?, ?)", batch)
        db.executemany("INSERT INTO file_details VALUES (?, ?, ?, ?)", details)
        batch.clear()
        details.clear()

    progress(0, None, None)
    def candidates():
        if root.name.casefold() in {"music", "musicbee"}:
            return
        for path, metadata in walk_files(root, exclude_music=True):
            if path.suffix.casefold() not in AUDIO:
                yield path, metadata

    total = sum(1 for _ in candidates())
    progress(0, None, total)

    with closing(open_db(database)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if replace:
            changed = db.execute("UPDATE drives SET root=?, scanned=? WHERE label=?",
                                 (str(root), datetime.now().isoformat(timespec="seconds"), label))
            if not changed.rowcount:
                raise ValueError("The selected catalog entry no longer exists.")
            db.execute("DELETE FROM files WHERE drive=?", (label,))
        else:
            label = available_label(db, label)
            db.execute("INSERT INTO drives VALUES (?, ?, ?)",
                       (label, str(root), datetime.now().isoformat(timespec="seconds")))
        overrides = {row["path"]: (json.loads(row["fields"]), row["artwork"]) for row in db.execute("SELECT path, fields, artwork FROM metadata_overrides WHERE drive=?", (label,))}
        for path, metadata in candidates():
            name = path.name
            key, quality, resolution = identify(name)
            relative = str(path.relative_to(root))
            progress(processed, relative, total)
            processed += 1
            suffix = path.suffix.casefold()
            fields = {"Modified": datetime.fromtimestamp(metadata.st_mtime).isoformat(timespec="seconds")}
            artwork = b""
            if suffix in MEDIA:
                media, height, artwork = inspect_media(
                    path, ffprobe, ffmpeg, picture=suffix in PICTURE, audio=suffix in AUDIO
                )
                fields.update(media)
                if height:
                    quality = height
                    resolution = fields["Dimensions"]
                if suffix in VIDEO:
                    if quality:
                        fields["Resolution source"] = "Video stream" if height else "Filename"
            tags, online_artwork = overrides.get(relative, ({}, None))
            artwork = online_artwork or artwork
            for field, value in tags.items():
                if value:
                    fields[field] = value
                else:
                    fields.pop(field, None)
            if content_type(relative, str(root), json.dumps(fields, ensure_ascii=False)) == "Music":
                continue
            batch.append((label, relative, metadata.st_size, key, quality, resolution))
            details.append((label, relative, json.dumps(fields, ensure_ascii=False), artwork or None))
            count += 1
            if len(batch) == 1000:
                flush(db)
        flush(db)
        db.execute("DELETE FROM metadata_overrides WHERE drive=? AND NOT EXISTS (SELECT 1 FROM files WHERE files.drive=metadata_overrides.drive AND files.path=metadata_overrides.path)", (label,))
    return count


