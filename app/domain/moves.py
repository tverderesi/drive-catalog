"""Immutable command describing a proposed file move."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Move:
    source: str
    destination: str
    size: int
    mtime_ns: int
