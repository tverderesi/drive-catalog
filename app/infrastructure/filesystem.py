"""Platform-specific, non-overwriting filesystem operations."""
import ctypes
import errno
import os
import stat
import sys


def _same_reservation(path, reservation):
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return False
    return (stat.S_ISREG(info.st_mode) and info.st_size == 0
            and (info.st_dev, info.st_ino) == (reservation.st_dev, reservation.st_ino))


def _rename_reserved(source, destination):
    """Fallback for exFAT and similar filesystems lacking exclusive rename."""
    if os.stat(os.path.dirname(source)).st_dev != os.stat(os.path.dirname(destination)).st_dev:
        raise OSError(errno.EXDEV, 'Cross-volume moves are not supported', str(source))
    if stat.S_ISDIR(os.lstat(source).st_mode):
        os.mkdir(destination)
        reservation = os.lstat(destination)
        def same_directory():
            try:
                info = os.lstat(destination)
                return (stat.S_ISDIR(info.st_mode) and (info.st_dev, info.st_ino) == (reservation.st_dev, reservation.st_ino)
                        and not os.listdir(destination))
            except OSError:
                return False
        try:
            if not same_directory():
                raise OSError(errno.EEXIST, 'Destination reservation changed', str(destination))
            os.replace(source, destination)
        except BaseException:
            if same_directory():
                os.rmdir(destination)
            raise
        return
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        reservation = os.fstat(descriptor)
        if not _same_reservation(destination, reservation):
            raise OSError(errno.EEXIST, 'Destination reservation changed', str(destination))
        os.replace(source, destination)
    except BaseException:
        if _same_reservation(destination, os.fstat(descriptor)):
            os.unlink(destination)
        raise
    finally:
        os.close(descriptor)


def rename_exclusive(source, destination, *, allow_reservation=True):
    """Rename on one volume, rejecting an occupied destination.

    Disable reservation for callers that require native no-replace semantics.
    """
    if os.name == 'nt':
        os.rename(source, destination)
        return
    libc = ctypes.CDLL(None, use_errno=True)
    if sys.platform == 'darwin':
        result = libc.renamex_np(os.fsencode(source), os.fsencode(destination), 4)
    elif sys.platform.startswith('linux') and hasattr(libc, 'renameat2'):
        result = libc.renameat2(-100, os.fsencode(source), -100, os.fsencode(destination), 1)
    else:
        if allow_reservation:
            return _rename_reserved(source, destination)
        raise OSError(errno.ENOTSUP, 'This volume does not support exclusive rename', str(source))
    if result:
        code = ctypes.get_errno()
        if allow_reservation and code in {errno.ENOTSUP, errno.EOPNOTSUPP, errno.ENOSYS}:
            return _rename_reserved(source, destination)
        raise OSError(code, os.strerror(code), str(source))
