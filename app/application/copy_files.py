"""Copy an explicit selection of catalog files without moving or replacing anything."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import stat
from uuid import uuid4

from app.infrastructure.database import open_db


@dataclass(frozen=True)
class CopyItemResult:
    drive: str
    relative: str
    target: Path | None = None
    error: str | None = None


@dataclass(frozen=True)
class CopyReport:
    copied: tuple[CopyItemResult, ...]
    failed: tuple[CopyItemResult, ...]


class CopyUnavailable(OSError):
    """A safe, user-facing reason an individual file could not be copied."""


def _identity(info):
    return info.st_dev, info.st_ino


def _stamp(info):
    return _identity(info), info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _linked(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0)
    )


def _directory(path):
    info = path.lstat()
    if _linked(info) or not stat.S_ISDIR(info.st_mode):
        raise CopyUnavailable('Choose a real folder, not a link.')
    return info


def _source_components(path):
    relative = Path(path)
    if (relative.anchor or not relative.parts or '..' in relative.parts
            or (os.name == 'nt' and any(':' in part for part in relative.parts))):
        raise CopyUnavailable('The catalog path is no longer safe. Rescan the drive.')
    return relative.parts


# On POSIX, hold the checked directories while opening both inputs and outputs.
# On Windows, lstat and reparse-point checks below also reject junctions.
_PIN_DIRECTORIES = os.name != 'nt' and os.open in os.supports_dir_fd and hasattr(os, 'O_NOFOLLOW')


@contextmanager
def _source(root, components):
    try:
        if not root.is_absolute() or root.resolve(strict=True) != root:
            raise CopyUnavailable('Reconnect the original drive and rescan.')
        root_info = _directory(root)
    except (OSError, RuntimeError) as error:
        raise CopyUnavailable('Reconnect the original drive and rescan.') from error

    read_flags = os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NONBLOCK', 0)
    if _PIN_DIRECTORIES:
        directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        directory = os.open(root, directory_flags)
        try:
            if _identity(os.fstat(directory)) != _identity(root_info):
                raise CopyUnavailable('Reconnect the original drive and rescan.')
            for component in components[:-1]:
                child = os.open(component, directory_flags, dir_fd=directory)
                os.close(directory)
                directory = child
                if os.fstat(directory).st_dev != root_info.st_dev:
                    raise CopyUnavailable('This path crosses another drive. Rescan first.')
            descriptor = os.open(components[-1], read_flags | os.O_NOFOLLOW, dir_fd=directory)
        finally:
            os.close(directory)
    else:
        candidate = root
        for component in components[:-1]:
            candidate /= component
            _directory(candidate)
        candidate /= components[-1]
        before = candidate.lstat()
        if _linked(before) or not stat.S_ISREG(before.st_mode):
            raise CopyUnavailable('This file is not a regular file. Rescan first.')
        descriptor = os.open(candidate, read_flags)
        try:
            if _identity(os.fstat(descriptor)) != _identity(before) or _linked(candidate.lstat()):
                raise CopyUnavailable('The source changed before copying. Rescan first.')
        except BaseException:
            os.close(descriptor)
            raise

    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_dev != root_info.st_dev:
            raise CopyUnavailable('This path is not a regular file on the original drive.')
        yield stream, info


@contextmanager
def _destination_folder(destination):
    selected = Path(destination)
    _directory(selected)
    canonical = selected.resolve(strict=True)
    identity = _identity(_directory(canonical))
    descriptor = os.open(canonical, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW) if _PIN_DIRECTORIES else None
    try:
        if descriptor is not None and _identity(os.fstat(descriptor)) != identity:
            raise ValueError('The destination changed. Select the folder again.')
        yield canonical, identity, descriptor
    finally:
        if descriptor is not None:
            os.close(descriptor)


def _check_destination(folder, identity):
    if _identity(_directory(folder)) != identity:
        raise CopyUnavailable('The destination changed. Select the folder again.')


def _copy_one(row, relative, destination):
    components = _source_components(relative)
    folder, identity, dir_fd = destination
    name = components[-1]
    target = folder / name
    part = '.drive-catalog-copy-' + uuid4().hex + '.part'
    temp = folder / part
    stage = part if dir_fd is not None else temp
    _check_destination(folder, identity)
    if os.path.lexists(target):
        raise FileExistsError(name)

    with _source(Path(row['root']), components) as (source, info):
        fields = json.loads(row['fields']) if row['fields'] else {}
        recorded_time = datetime.fromtimestamp(info.st_mtime).isoformat(timespec='seconds')
        if info.st_size != row['size'] or fields.get('Modified') != recorded_time:
            raise CopyUnavailable('The file changed since its scan. Rescan the drive first.')
        options = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0)
        descriptor = os.open(stage, options, 0o600, dir_fd=dir_fd)
        reservation = _identity(os.fstat(descriptor))

        def owns_stage():
            try:
                info = os.stat(stage, dir_fd=dir_fd, follow_symlinks=False)
            except FileNotFoundError:
                return False
            return stat.S_ISREG(info.st_mode) and _identity(info) == reservation

        try:
            with os.fdopen(descriptor, 'wb') as output:
                shutil.copyfileobj(source, output, length=1024 * 1024)
                output.flush()
                if output.tell() != info.st_size or _stamp(os.fstat(source.fileno())) != _stamp(info):
                    raise CopyUnavailable('The source changed during copying. No copy was published.')
                os.fsync(output.fileno())
            _check_destination(folder, identity)
            if not owns_stage():
                raise CopyUnavailable('The temporary copy changed before publishing. No copy was published.')
            if os.name == 'nt':
                # Windows os.rename is exclusive; os.replace must not be used here.
                os.rename(temp, target)
            elif dir_fd is not None:
                os.link(part, name, src_dir_fd=dir_fd, dst_dir_fd=dir_fd, follow_symlinks=False)
            else:
                os.link(temp, target, follow_symlinks=False)
        finally:
            try:
                if owns_stage():
                    os.unlink(stage, dir_fd=dir_fd)
            except FileNotFoundError:
                pass
    return target


def copy_catalog_files(database, entries, destination, *, progress=None):
    """Copy each exact (drive, relative path) to a flat, chosen folder.

    A file is visible under its final name only after a completed copy. Other
    files in the batch may succeed independently. Existing names (including
    other selected files with the same name) always win. The original files
    and catalog rows are never changed.
    """
    keys = list(dict.fromkeys(entries))
    if not keys:
        raise ValueError('Select at least one catalog file to copy.')
    copied, failed = [], []
    with _destination_folder(destination) as opened, closing(open_db(database)) as db:
        # Fetch only the selected inventory before potentially long filesystem copies.
        rows = [
            db.execute('''SELECT root, size, fields FROM files
                JOIN drives ON drives.label=files.drive LEFT JOIN file_details USING(drive,path)
                WHERE files.drive=? AND files.path=?''', (drive, relative)).fetchone()
            for drive, relative in keys
        ]
        for count, ((drive, relative), row) in enumerate(zip(keys, rows), 1):
            try:
                if row is None:
                    raise CopyUnavailable('This file is no longer cataloged.')
                target = _copy_one(row, relative, opened)
            except FileExistsError:
                failed.append(CopyItemResult(drive, relative, error='A file with this name already exists.'))
            except CopyUnavailable as error:
                failed.append(CopyItemResult(drive, relative, error=str(error)))
            except (FileNotFoundError, NotADirectoryError):
                failed.append(CopyItemResult(drive, relative, error='File or folder unavailable. Reconnect the drive and rescan.'))
            except (OSError, ValueError) as error:
                detail = error.strerror if isinstance(error, OSError) else None
                failed.append(CopyItemResult(drive, relative, error=detail or 'Unable to copy this file safely.'))
            else:
                copied.append(CopyItemResult(drive, relative, target=target))
            if progress is not None:
                progress(count, len(keys), relative)
    return CopyReport(tuple(copied), tuple(failed))
