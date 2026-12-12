"""Rounded selection and season/episode badges for the native episode tree."""

from collections import OrderedDict
from tkinter import ttk

from app.ui.library_style import PANEL


class EpisodeArtwork:
    """Decorate the tree without taking over its selection or scroll state."""

    def __init__(self, parent):
        self.parent = parent
        self.badges = OrderedDict()
        self.available = False
        try:
            from PIL import Image, ImageDraw, ImageFont, ImageTk
        except ImportError:
            return
        self.image = Image
        self.draw = ImageDraw
        self.photo = ImageTk
        try:
            self.font = ImageFont.load_default(size=10)
        except TypeError:  # Older system Pillow; packaged builds use the scalable font.
            self.font = ImageFont.load_default()
        style = ttk.Style(parent)
        self.configure_rows(style, "Episode", PANEL, focus_border=False)
        self.configure_rows(style, "Library", "#ffffff")
        style.layout("Compact.Episode.Treeview.Item",
                     [("Treeitem.padding", {"sticky": "nsew",
                       "children": [("Treeitem.image", {"side": "left", "sticky": ""})]})])
        self.available = True

    def configure_rows(self, style, name, background, focus_border=True):
        root = self.parent._root()
        if not hasattr(root, "_catalog_row_art"):
            root._catalog_row_art = {}
        if name not in root._catalog_row_art:
            root._catalog_row_art[name] = {
                "normal": self.row(background),
                "selected": self.row(background, "#e4effe"),
                "focus": self.row(background, background, "#5f8ede" if focus_border else None),
                "selected_focus": self.row(background, "#e4effe", "#5f8ede" if focus_border else None),
            }
        variants = root._catalog_row_art[name]
        element = f"{name}.roundedRow"
        if element not in style.element_names():
            style.element_create(element, "image", variants["normal"],
                                 ("selected", "focus", variants["selected_focus"]),
                                 ("selected", variants["selected"]),
                                 ("focus", variants["focus"]), border=(11, 11, 11, 11), sticky="nsew")
        style.layout(f"{name}.Treeview.Row", [(element, {"sticky": "nsew"})])
        style.map(f"{name}.Treeview", foreground=[("selected", "#1c2a3b")],
                  background=[("selected", "#e4effe")])

    def row(self, background, color=None, border=None):
        pixels = self.image.new("RGB", (28, 28), background)
        if color:
            self.draw.Draw(pixels).rounded_rectangle((1, 3, 26, 24), radius=8,
                                                      fill=color, outline=border)
        return self.photo.PhotoImage(pixels, master=self.parent)

    def badge(self, number):
        if not self.available:
            return None
        if number not in self.badges:
            # Keep image ownership with the rows when the cache evicts an entry.
            probe = self.draw.Draw(self.image.new("RGBA", (1, 1)))
            width = max(34, round(probe.textlength(number, font=self.font)) + 14)
            image = self.image.new("RGBA", (width + 6, 25))
            paint = self.draw.Draw(image)
            paint.rounded_rectangle((6, 0, width + 5, 24), radius=5, fill="#dbe8fa")
            paint.text((6 + width / 2, 12), number, font=self.font, fill="#184b91", anchor="mm")
            self.badges[number] = self.photo.PhotoImage(image, master=self.parent)
            if len(self.badges) > 128:
                self.badges.popitem(last=False)
        self.badges.move_to_end(number)
        return self.badges[number]
