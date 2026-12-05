"""Platform-specific, non-overwriting filesystem operations."""
import ctypes
import os
import sys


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
