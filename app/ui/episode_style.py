"""Draw episode selection without taking over the native tree's text or events."""

from tkinter import ttk

from app.ui.library_components import TOKENS
from app.ui.library_style import PANEL


def configure_episode_selection(parent):
    """Use rounded selection tint; episode identifiers stay native text."""
    try:
        from PIL import Image, ImageDraw, ImageTk
    except ImportError:
        return  # Standard ttk selection remains available.

    def row(background, color=None, border=None):
        pixels = Image.new("RGB", (28, 28), background)
        if color:
            ImageDraw.Draw(pixels).rounded_rectangle((1, 3, 26, 24), radius=8,
                                                      fill=color, outline=border)
        return ImageTk.PhotoImage(pixels, master=parent)

    style = ttk.Style(parent)
    root = parent._root()
    if not hasattr(root, "_catalog_row_art"):
        root._catalog_row_art = {}
    for name, background in (("Episode", PANEL), ("Library", TOKENS.surface)):
        element = f"{name}.roundedRow"
        if element not in style.element_names():
            normal = row(background)
            selected = row(background, TOKENS.selected)
            border = None if name == "Episode" else TOKENS.focus
            focus = row(background, background, border)
            selected_focus = row(background, TOKENS.selected, border)
            root._catalog_row_art[name] = (normal, selected, focus, selected_focus)
            style.element_create(element, "image", normal,
                                 ("selected", "focus", selected_focus),
                                 ("selected", selected), ("focus", focus),
                                 border=(11,) * 4, sticky="nsew")
        style.layout(f"{name}.Treeview.Row", [(element, {"sticky": "nsew"})])
        style.map(f"{name}.Treeview", foreground=[("selected", TOKENS.ink)],
                  background=[("selected", TOKENS.selected)])
