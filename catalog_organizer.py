"""Preview and safely organize loose files without overwriting existing files."""
import ctypes
import os
import stat
import sys
import sqlite3
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from contextlib import closing
from catalog_data import open_db
from catalog_types import content_type, ORGANIZE_FOLDERS


@dataclass(frozen=True)
class Move:
    source: str
    destination: str
    size: int
    mtime_ns: int


def plan_moves(database, label):
    with closing(open_db(database)) as db:
        row = db.execute('SELECT root FROM drives WHERE label=?', (label,)).fetchone()
        if not row:
            raise ValueError('Select a cataloged drive.')
        root = Path(row['root'])
        if not root.is_dir() or root.resolve() != root:
            raise OSError('Reconnect the original drive and rescan before organizing.')
        rows = db.execute('''SELECT files.path, size, fields FROM files
            LEFT JOIN file_details USING(drive, path) WHERE drive=? ORDER BY files.path''', (label,))
        stems = Counter(p.stem.casefold() for p in root.iterdir())
        moves, skipped = [], []
        for row in rows:
            relative = Path(row['path'])
            # Existing directory structures and companion files stay together.
            if len(relative.parts) != 1 or relative.name.startswith('.'):
                continue
            category = content_type(row['path'], str(root), row['fields'])
            if category == 'Other' or relative.name.lower() in {'cover.jpg', 'folder.jpg', 'poster.jpg'}:
                continue
            source = root / relative
            destination = Path(ORGANIZE_FOLDERS[category]) / relative
            target = root / destination
            try:
                info = source.lstat()
                if not stat.S_ISREG(info.st_mode) or info.st_size != row['size']:
                    raise OSError('File changed; rescan first')
                if target.parent.is_symlink() or (target.parent.exists() and not target.parent.is_dir()):
                    raise OSError('Destination folder is unsafe')
                if os.path.lexists(target):
                    raise OSError('Destination already exists')
                # Leave artwork and other companions in place as a group, not alone.
                if stems[relative.stem.casefold()] > 1:
                    raise OSError('Companion files found; leave together')
            except OSError as error:
                skipped.append((str(relative), str(error)))
                continue
            moves.append(Move(str(relative), str(destination), info.st_size, info.st_mtime_ns))
    return root, moves, skipped


def rename_exclusive(source, destination):
    """Atomic same-volume rename with explicit no-replace semantics."""
    if os.name == 'nt':
        os.rename(source, destination)
        return
    libc = ctypes.CDLL(None, use_errno=True)
    if sys.platform == 'darwin':
        result = libc.renamex_np(os.fsencode(source), os.fsencode(destination), 4)
    elif sys.platform.startswith('linux') and hasattr(libc, 'renameat2'):
        result = libc.renameat2(-100, os.fsencode(source), -100, os.fsencode(destination), 1)
    else:
        raise OSError('Safe non-overwriting moves are not supported on this platform.')
    if result:
        errno = ctypes.get_errno()
        raise OSError(errno, os.strerror(errno), str(source))


def apply_moves(database, label, root, moves, progress=lambda *_: None):
    moved, failures = 0, []
    for move in moves:
        progress(moved, move.source)
        source, target = root / move.source, root / move.destination
        try:
            if root.resolve() != root or target.parent.is_symlink():
                raise OSError('Drive or destination changed')
            info = source.lstat()
            if not stat.S_ISREG(info.st_mode) or (info.st_size, info.st_mtime_ns) != (move.size, move.mtime_ns):
                raise OSError('File changed after preview; rescan')
            target.parent.mkdir(exist_ok=True)
            if target.parent.resolve() != target.parent:
                raise OSError('Destination is not a regular folder')
            with closing(open_db(database)) as db:
                row = db.execute('SELECT root FROM drives WHERE label=?', (label,)).fetchone()
                if not row or Path(row['root']) != root:
                    raise OSError('Catalog drive changed')
                renamed = False
                try:
                    with db:
                        changed = db.execute('''INSERT INTO files SELECT drive, ?, size, match_key, quality, resolution
                            FROM files WHERE drive=? AND path=?''', (move.destination, label, move.source))
                        if changed.rowcount != 1:
                            raise OSError('Catalog entry changed')
                        db.execute('''INSERT INTO file_details SELECT drive, ?, fields, artwork FROM file_details
                            WHERE drive=? AND path=?''', (move.destination, label, move.source))
                        db.execute('DELETE FROM files WHERE drive=? AND path=?', (label, move.source))
                        rename_exclusive(source, target)
                        renamed = True
                except Exception:
                    # If the file was renamed but the database commit failed, restore it.
                    if renamed:
                        try:
                            rename_exclusive(target, source)
                        except OSError as error:
                            raise OSError(f'File moved to {target}; rescan required: {error}') from error
                    raise
            moved += 1
        except (OSError, ValueError, sqlite3.Error) as error:
            failures.append((move.source, str(error)))
    return moved, failures
