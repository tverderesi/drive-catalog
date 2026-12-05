"""Immutable command describing a proposed file or folder move."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Move:
    source: str
    destination: str
    size: int
    mtime_ns: int
    directory: bool = False
    members: tuple = ()  # (relative catalog path, size) pairs for an entire folder
    cleanup_dir: str = ''  # remove this original folder only if completely empty
