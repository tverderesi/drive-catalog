"""Load the bundled Lucide SVG-derived icon atlas without network access."""
from pathlib import Path
import tkinter as tk

CATEGORY_ICONS = {
    "All types": "grid", "Movies & videos": "film", "TV shows": "tv", "Pictures": "photo",
    "Games": "game", "Software": "package", "Disc images": "disc", "Other": "file",
}
LUCIDE_ICONS = {
    "grid": "layout-grid", "list": "list", "film": "clapperboard", "tv": "tv-minimal",
    "photo": "image", "game": "gamepad-2", "package": "package", "disc": "disc-3",
    "file": "file", "drive": "hard-drive", "back": "arrow-left", "search": "search",
    "plus": "plus", "more": "ellipsis",
}
_ICON = 18
_LARGE = _ICON * 3


def library_icon(master, name, scale=1):
    if scale not in (1, 3):
        raise ValueError("The icon atlas supports 1x and 3x tiles.")
    root = master._root()
    if not hasattr(root, "_library_icon_atlas"):
        path = Path(__file__).resolve().parents[1] / "assets" / "library-icons.png"
        root._library_icon_atlas = tk.PhotoImage(master=root, file=str(path))
    index = tuple(LUCIDE_ICONS).index(name)
    size = _ICON * scale
    image = tk.PhotoImage(master=master, width=size, height=size)
    x = index * _LARGE
    y = 0 if scale == 1 else _ICON
    image.tk.call(image, "copy", root._library_icon_atlas, "-from", x, y, x + size, y + size, "-to", 0, 0)
    return image
