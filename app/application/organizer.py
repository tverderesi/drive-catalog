"""Plan and execute reviewed, non-overwriting file and folder organization."""
import os
import stat
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path
from contextlib import closing
from app.domain.classification import content_type, ORGANIZE_FOLDERS, MACOS_VOLUME_SYSTEM_DIRS, is_system_artifact
from app.domain.moves import Move
from app.infrastructure.database import open_db
from app.infrastructure.filesystem import rename_exclusive
from app.application.scanner import walk_files


CATEGORY_ROOTS = {name.casefold() for name in ORGANIZE_FOLDERS.values()}
SYSTEM_ROOTS = MACOS_VOLUME_SYSTEM_DIRS | {'$recycle.bin', 'system volume information'}
ARTWORK_NAMES = {'cover.jpg', 'folder.jpg', 'poster.jpg', 'cover.png', 'folder.png', 'poster.png'}


def validate_destination(root, destination):
    target = root / destination
    if target.parent.is_symlink() or (target.parent.exists() and not target.parent.is_dir()):
        raise OSError('Destination folder is unsafe')
    if os.path.lexists(target):
        raise OSError('Destination already exists')


def folder_members(root, folder):
    return tuple(sorted((str(path.relative_to(root)), metadata.st_size) for path, metadata in walk_files(folder)))


def plan_moves(database, label):
    with closing(open_db(database)) as db:
        row = db.execute('SELECT root FROM drives WHERE label=?', (label,)).fetchone()
        if not row:
            raise ValueError('Select a cataloged drive.')
        root = Path(row['root'])
        if not root.is_dir() or root.resolve() != root:
            raise OSError('Reconnect the original drive and rescan before organizing.')
        rows = db.execute('''SELECT files.path, size, fields FROM files
            LEFT JOIN file_details USING(drive, path) WHERE drive=? ORDER BY files.path''', (label,)).fetchall()
    stems = Counter(p.stem.casefold() for p in root.iterdir())
    moves, skipped = [], []
    groups = defaultdict(list)
    for row in rows:
        relative = Path(row['path'])
        if not relative.parts or is_system_artifact(relative.name) or relative.is_absolute() or '..' in relative.parts:
            continue
        top = relative.parts[0]
        if top.startswith('.') or top.casefold() in SYSTEM_ROOTS | CATEGORY_ROOTS:
            continue
        if len(relative.parts) > 1:
            groups[top].append(row)
            continue
        category = content_type(row['path'], str(root), row['fields'])
        if category in {'Other', 'Music'} or relative.name.lower() in ARTWORK_NAMES:
            continue
        source = root / relative
        destination = Path(ORGANIZE_FOLDERS[category]) / relative
        try:
            info = source.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_size != row['size']:
                raise OSError('File changed; rescan first')
            validate_destination(root, destination)
            if stems[relative.stem.casefold()] > 1:
                raise OSError('Companion files found; leave together')
        except OSError as error:
            skipped.append((str(relative), str(error)))
            continue
        moves.append(Move(str(relative), str(destination), info.st_size, info.st_mtime_ns))
    # A folder is a bundle; ignore unknown companion files and cover art when
    # determining its primary media category, but preserve them in the move.
    for top, members in sorted(groups.items()):
        folder = root / top
        categories = {content_type(row['path'], str(root), row['fields']) for row in members}
        if 'Music' in categories:
            if categories - {'Music', 'Other', 'Pictures'}:
                skipped.append((top, 'Folder includes music; left untouched'))
            continue
        categories.discard('Other')
        primary = categories - {'Pictures'}
        if primary:
            categories = primary
        if not categories:
            continue
        try:
            if len(categories) != 1:
                raise OSError('Folder mixes several categories; leave together')
            category = next(iter(categories))
            info = folder.lstat()
            if not stat.S_ISDIR(info.st_mode) or folder.resolve() != folder:
                raise OSError('Folder is not a regular directory')
            snapshot = tuple(sorted((row['path'], row['size']) for row in members))
            if folder_members(root, folder) != snapshot:
                raise OSError('Folder contents changed; rescan first')
            children = [child for child in folder.iterdir() if not is_system_artifact(child.name)]
            if len(children) == 1 and len(members) == 1 and children[0].is_file() and not children[0].is_symlink():
                source = children[0]
                relative = source.relative_to(root)
                destination = Path(ORGANIZE_FOLDERS[category]) / source.name
                validate_destination(root, destination)
                info = source.lstat()
                moves.append(Move(str(relative), str(destination), info.st_size, info.st_mtime_ns, cleanup_dir=top))
            else:
                destination = Path(ORGANIZE_FOLDERS[category]) / top
                validate_destination(root, destination)
                moves.append(Move(top, str(destination), info.st_size, info.st_mtime_ns, True, snapshot))
        except OSError as error:
            skipped.append((top, str(error)))
    # Reject collisions between proposed operations even when neither target exists yet.
    seen = set()
    safe = []
    for move in moves:
        key = move.destination.casefold()
        if key in seen:
            skipped.append((move.source, 'Another proposed move has the same destination'))
        else:
            seen.add(key)
            safe.append(move)
    return root, safe, skipped


def update_catalog_path(db, label, old, new):
    changed = db.execute('''INSERT INTO files SELECT drive, ?, size, match_key, quality, resolution
                            FROM files WHERE drive=? AND path=?''', (new, label, old))
    if changed.rowcount != 1:
        raise OSError('Catalog entry changed')
    db.execute('''INSERT INTO file_details SELECT drive, ?, fields, artwork FROM file_details
                  WHERE drive=? AND path=?''', (new, label, old))
    db.execute('UPDATE metadata_overrides SET path=? WHERE drive=? AND path=?', (new, label, old))
    db.execute('DELETE FROM files WHERE drive=? AND path=?', (label, old))


def apply_moves(database, label, root, moves, progress=lambda *_: None):
    moved, failures = 0, []
    for move in moves:
        progress(moved, move.source)
        source, target = root / move.source, root / move.destination
        try:
            if root.resolve() != root or source.resolve() != source or target.parent.is_symlink():
                raise OSError('Drive or path changed')
            info = source.lstat()
            if (info.st_size, info.st_mtime_ns) != (move.size, move.mtime_ns):
                raise OSError('Source changed after preview; rescan')
            if move.directory:
                if not stat.S_ISDIR(info.st_mode) or folder_members(root, source) != move.members:
                    raise OSError('Folder contents changed after preview; rescan')
                paths = [(old, str(Path(move.destination) / Path(old).relative_to(move.source))) for old, _ in move.members]
            else:
                if not stat.S_ISREG(info.st_mode):
                    raise OSError('Source is no longer a regular file')
                paths = [(move.source, move.destination)]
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
                        for old, new in paths:
                            update_catalog_path(db, label, old, new)
                        rename_exclusive(source, target)
                        renamed = True
                except Exception:
                    if renamed:
                        try:
                            rename_exclusive(target, source)
                        except OSError as error:
                            raise OSError(f'File moved to {target}; rescan required: {error}') from error
                    raise
            moved += 1
            if move.cleanup_dir:
                # An ordinary rmdir cannot delete any files, even if the folder
                # received new content after the preview. Leave it intact then.
                try:
                    (root / move.cleanup_dir).rmdir()
                except OSError:
                    pass
        except (OSError, ValueError, sqlite3.Error) as error:
            failures.append((move.source, str(error)))
    return moved, failures
