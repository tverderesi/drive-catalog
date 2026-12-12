"""Recoverable single-file removal; never fall back to permanent deletion."""
import json
import stat
from contextlib import closing
from datetime import datetime
from pathlib import Path
from app.infrastructure.database import open_db


def move_to_trash(database, label, relative):
    try:
        from send2trash import send2trash
    except ImportError as error:
        raise OSError('Install the optional tools before using Move to Trash.') from error
    if send2trash.__module__.endswith('.legacy'):
        raise OSError('Install optional tools to enable the modern system Trash / Recycle Bin adapter.')
    with closing(open_db(database)) as db:
        row = db.execute('''SELECT root, size, fields FROM files JOIN drives ON drives.label=files.drive
            LEFT JOIN file_details USING(drive,path) WHERE files.drive=? AND files.path=?''', (label, relative)).fetchone()
        if not row:
            raise ValueError('This file is no longer cataloged.')
        root = Path(row['root'])
        rel = Path(relative)
        if rel.is_absolute() or '..' in rel.parts or not root.is_dir() or root.resolve() != root:
            raise OSError('Reconnect the original drive and rescan first.')
        candidate = root / rel
        if candidate.resolve() != candidate or not candidate.is_relative_to(root):
            raise OSError('This file path is no longer safe. Rescan first.')
        info = candidate.lstat()
        fields = json.loads(row['fields']) if row['fields'] else {}
        if (not stat.S_ISREG(info.st_mode) or info.st_size != row['size']
                or info.st_dev != root.stat().st_dev
                or fields.get('Modified') != datetime.fromtimestamp(info.st_mtime).isoformat(timespec='seconds')):
            raise OSError('File changed since the scan. Rescan before moving it to Trash.')
        # Send2Trash uses the platform recycle bin. If it fails, leave the catalog intact.
        send2trash(str(candidate))
        try:
            with db:
                db.execute('DELETE FROM files WHERE drive=? AND path=?', (label, relative))
                db.execute('DELETE FROM metadata_overrides WHERE drive=? AND path=?', (label, relative))
        except Exception as error:
            raise OSError('The file was moved to Trash but catalog update failed. Rescan the drive.') from error
