"""Drive traversal and transactional inventory scans."""
import json
import os
import shutil
import stat
from contextlib import closing
from datetime import datetime
from pathlib import Path
from app.domain.classification import MACOS_VOLUME_SYSTEM_DIRS, MEDIA, VIDEO, AUDIO, PICTURE, identify
from app.infrastructure.database import open_db
from app.infrastructure.media_metadata import inspect_media, thumbnail

def walk_files(root):
    def fail(error):
        raise error

    for directory, folders, files in os.walk(root, onerror=fail):
        base = Path(directory)
        folders[:] = [name for name in folders
                      if not (base == root and name.casefold() in MACOS_VOLUME_SYSTEM_DIRS)
                      and not (base / name).is_symlink()
                      and not getattr(base / name, "is_junction", lambda: False)()]
        for name in files:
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
    ffprobe = shutil.which("ffprobe")
    ffmpeg = shutil.which("ffmpeg")
    thumbnail.cache_clear()

    def flush(db):
        db.executemany("INSERT INTO files VALUES (?, ?, ?, ?, ?, ?)", batch)
        db.executemany("INSERT INTO file_details VALUES (?, ?, ?, ?)", details)
        batch.clear()
        details.clear()

    progress(0, None, None)
    total = sum(1 for _ in walk_files(root))
    progress(0, None, total)

    with closing(open_db(database)) as db, db:
        if replace:
            changed = db.execute("UPDATE drives SET root=?, scanned=? WHERE label=?",
                                 (str(root), datetime.now().isoformat(timespec="seconds"), label))
            if not changed.rowcount:
                raise ValueError("The selected catalog entry no longer exists.")
            db.execute("DELETE FROM files WHERE drive=?", (label,))
        else:
            db.execute("INSERT INTO drives VALUES (?, ?, ?)",
                       (label, str(root), datetime.now().isoformat(timespec="seconds")))
        for path, metadata in walk_files(root):
            name = path.name
            key, quality, resolution = identify(name)
            relative = str(path.relative_to(root))
            progress(count, relative, total)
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
            batch.append((label, relative, metadata.st_size, key, quality, resolution))
            details.append((label, relative, json.dumps(fields, ensure_ascii=False), artwork or None))
            count += 1
            if len(batch) == 1000:
                flush(db)
        flush(db)
    return count


