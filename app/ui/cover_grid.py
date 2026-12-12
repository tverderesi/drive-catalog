"""Sortable, paginated cover gallery. Only the visible page loads artwork."""
from dataclasses import dataclass
from io import BytesIO
import struct
import tkinter as tk
from tkinter import ttk

from app.ui.library_style import PANEL

PAGE_SIZE = 24
ART_SIZE = (112, 112)
SORT_KEYS = ("Title", "Drive", "File size")


@dataclass(frozen=True)
class Cover:
    item: str
    drive: str
    path: str
    title: str
    size: int


def ordered_covers(covers, sort_by, descending):
    def key(cover):
        title = cover.title.casefold()
        drive = cover.drive.casefold()
        primary = {"Title": title, "Drive": drive, "File size": cover.size}[sort_by]
        return primary, title, drive, cover.path.casefold(), cover.drive, cover.path
    return sorted(covers, key=key, reverse=descending)


def render_cover(master, blob):
    # Only cached PNGs with bounded dimensions reach the decoder.
    if not blob or len(blob) < 24 or blob[:8] != b"\x89PNG\r\n\x1a\n" or blob[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", blob[16:24])
    if not (0 < width <= 1024 and 0 < height <= 1024):
        return None
    try:
        from PIL import Image
    except ImportError:
        try:
            original = tk.PhotoImage(master=master, data=blob, format="png")
            factor = max(1, (max(width, height) + ART_SIZE[0] - 1) // ART_SIZE[0])
            return original.subsample(factor)
        except tk.TclError:
            return None
    try:
        with Image.open(BytesIO(blob), formats=("PNG",)) as image:
            image.thumbnail(ART_SIZE)
            output = BytesIO()
            image.save(output, format="PNG")
            return tk.PhotoImage(master=master, data=output.getvalue(), format="png")
    except (OSError, ValueError, tk.TclError):
        return None


class CoverGrid(ttk.Frame):
    def __init__(self, parent, artwork, on_select, on_open):
        super().__init__(parent, style="Inspector.TFrame")
        self.artwork = artwork
        self.on_select = on_select
        self.on_open = on_open
        self.covers = []
        self.page = 0
        self.selected_item = None
        self.buttons = {}
        self.images = {}
        self.columns = 0
        controls = ttk.Frame(self, style="Inspector.TFrame", padding=(8, 6))
        controls.pack(fill="x")
        ttk.Label(controls, text="Sort covers", style="Inspector.TLabel").pack(side="left")
        self.sort_by = tk.StringVar(value=SORT_KEYS[0])
        self.sort_control = ttk.Combobox(controls, textvariable=self.sort_by, values=SORT_KEYS,
                                         state="readonly", width=9)
        self.sort_control.pack(side="left", padx=5)
        self.sort_control.bind("<<ComboboxSelected>>", lambda _: self.reorder())
        self.descending = tk.BooleanVar()
        ttk.Checkbutton(controls, text="Descending", variable=self.descending,
                        command=self.reorder).pack(side="left")
        footer = ttk.Frame(self, style="Inspector.TFrame", padding=(8, 4))
        footer.pack(fill="x", side="bottom")
        self.prev = ttk.Button(footer, text="Previous", command=lambda: self.turn_page(-1))
        self.prev.pack(side="left")
        self.next = ttk.Button(footer, text="Next", command=lambda: self.turn_page(1))
        self.next.pack(side="right")
        self.count = ttk.Label(footer, style="Inspector.Hint.TLabel")
        self.count.pack(expand=True)
        self.canvas = tk.Canvas(self, background=PANEL, highlightthickness=0, borderwidth=0)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        scrollbar.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=scrollbar.set, yscrollincrement=22)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.cards = ttk.Frame(self.canvas, style="Inspector.TFrame", padding=4)
        self.cards_window = self.canvas.create_window(0, 0, window=self.cards, anchor="nw")
        self.cards.bind("<Configure>", lambda _: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self.resize)
        self.bind_scroll(self.canvas)
        self.bind_scroll(self.cards)
        self.placeholder = tk.PhotoImage(master=self, width=112, height=112)
        self.placeholder.put("#e7edf6", to=(0, 0, 112, 112))
        self.placeholder.put("#b6c6de", to=(34, 26, 78, 86))
        self.placeholder.put("#f5f7fb", to=(39, 31, 73, 81))
        for y in (48, 56, 64):
            self.placeholder.put("#8198b9", to=(45, y, 67, y + 2))

    def bind_scroll(self, widget):
        def scroll(event):
            step = -1 if event.num == 4 or (event.num != 5 and event.delta > 0) else 1
            self.canvas.yview_scroll(step * 3, "units")
            return "break"
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            widget.bind(sequence, scroll)

    def set_results(self, covers):
        self.covers = covers
        self.reorder()

    def reorder(self):
        self.covers = ordered_covers(self.covers, self.sort_by.get(), self.descending.get())
        self.page = 0
        self.render_page()

    def turn_page(self, delta):
        page = self.page + delta
        if 0 <= page and page * PAGE_SIZE < len(self.covers):
            self.page = page
            self.render_page()

    def select(self, item):
        if self.selected_item in self.buttons:
            self.buttons[self.selected_item].configure(style="Cover.TButton")
        self.selected_item = item
        if item in self.buttons:
            self.buttons[item].configure(style="SelectedCover.TButton")
        self.on_select()

    def render_page(self):
        self.select(None)
        for widget in self.cards.winfo_children():
            widget.destroy()
        self.buttons.clear()
        self.images.clear()
        start = self.page * PAGE_SIZE
        page_covers = self.covers[start:start + PAGE_SIZE]
        self.prev.state(["!disabled"] if start else ["disabled"])
        self.next.state(["!disabled"] if start + len(page_covers) < len(self.covers) else ["disabled"])
        self.count.configure(text=f"{start + 1:,} to {start + len(page_covers):,} of {len(self.covers):,}"
                             if page_covers else "No matching covers")
        if page_covers:
            art = self.artwork([(cover.drive, cover.path) for cover in page_covers])
            for cover in page_covers:
                image = render_cover(self, art.get((cover.drive, cover.path))) or self.placeholder
                self.images[cover.item] = image
                title = cover.title if len(cover.title) <= 17 else cover.title[:14] + "..."
                drive = cover.drive if len(cover.drive) <= 17 else cover.drive[:14] + "..."
                button = ttk.Button(self.cards, text=f"{title}\n{drive}", image=image, compound="top",
                                    style="Cover.TButton", command=lambda item=cover.item: self.select(item))
                button.bind("<Double-1>", lambda _, item=cover.item: self.open(item))
                button.bind("<Return>", lambda _, item=cover.item: self.open(item))
                button.bind("<FocusIn>", lambda _, control=button: self.reveal(control))
                self.bind_scroll(button)
                self.buttons[cover.item] = button
        else:
            ttk.Label(self.cards, text="Try another search or category.",
                      style="Inspector.Hint.TLabel").grid(padx=10, pady=14, sticky="w")
        self.columns = 0
        self.layout(self.canvas.winfo_width())
        self.canvas.yview_moveto(0)

    def open(self, item):
        self.select(item)
        self.on_open()
        return "break"

    def reveal(self, button):
        height = self.cards.winfo_height()
        top = self.canvas.canvasy(0)
        bottom = top + self.canvas.winfo_height()
        y0 = button.winfo_y()
        y1 = y0 + button.winfo_height()
        if height > 1 and y0 < top:
            self.canvas.yview_moveto(y0 / height)
        elif height > 1 and y1 > bottom:
            self.canvas.yview_moveto((y1 - self.canvas.winfo_height()) / height)

    def resize(self, event):
        self.canvas.itemconfigure(self.cards_window, width=event.width)
        self.layout(event.width)

    def layout(self, width):
        columns = max(1, width // 155)
        if columns == self.columns:
            return
        for index in range(max(columns, self.columns)):
            self.cards.columnconfigure(index, weight=int(index < columns), uniform="covers")
        self.columns = columns
        for index, button in enumerate(self.buttons.values()):
            button.grid(row=index // columns, column=index % columns, padx=4, pady=4, sticky="nsew")
