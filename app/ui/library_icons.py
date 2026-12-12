"""Small original icons drawn in Tk; no font glyphs or external assets."""
import tkinter as tk

CATEGORY_ICONS = {
    "All types": "grid", "Movies & videos": "film", "TV shows": "tv", "Pictures": "photo",
    "Games": "game", "Software": "package", "Disc images": "disc", "Other": "file",
}

# Each mark is drawn into a 16 px transparent tile from pixel-aligned shapes.
SHAPES = {
    "plus": [(7,2,9,14),(2,7,14,9)],
    "more": [(2,7,4,9),(7,7,9,9),(12,7,14,9)],
    "grid": [(2,2,7,7),(9,2,14,7),(2,9,7,14),(9,9,14,14)],
    "list": [(2,3,4,5),(6,3,14,5),(2,7,4,9),(6,7,14,9),(2,11,4,13),(6,11,14,13)],
    "film": [(1,3,15,5),(1,11,15,13),(1,5,3,11),(13,5,15,11),(6,6,8,10),(8,7,10,9)],
    "tv": [(1,3,15,5),(1,10,15,12),(1,5,3,10),(13,5,15,10),(6,12,10,14)],
    "photo": [(1,2,15,4),(1,12,15,14),(1,4,3,12),(13,4,15,12),(9,5,11,7),(4,10,12,11),(6,8,8,10)],
    "game": [(3,5,13,11),(1,7,3,12),(13,7,15,12),(2,11,5,13),(11,11,14,13)],
    "package": [(2,3,14,5),(2,11,14,13),(2,5,4,11),(12,5,14,11),(6,6,10,8)],
    "disc": [(5,1,11,3),(3,3,5,5),(11,3,13,5),(1,5,3,11),(13,5,15,11),
             (3,11,5,13),(11,11,13,13),(5,13,11,15),(7,7,9,9)],
    "file": [(3,1,13,3),(3,13,13,15),(3,3,5,13),(11,3,13,13),(6,6,10,7),(6,9,10,10)],
    "drive": [(2,4,14,6),(2,10,14,12),(2,6,4,10),(12,6,14,10),(9,8,11,10)],
    "back": [(2,7,14,9),(4,5,6,7),(6,3,8,5),(4,9,6,11),(6,11,8,13)],
    "search": [(4,2,10,4),(2,4,4,10),(4,10,10,12),(10,4,12,10),(10,10,12,12),(12,12,14,14)],
}


def library_icon(master, name, color="#3165a3", scale=1):
    image = tk.PhotoImage(master=master, width=16 * scale, height=16 * scale)
    for shape in SHAPES[name]:
        image.put(color, to=tuple(coordinate * scale for coordinate in shape))
    return image
