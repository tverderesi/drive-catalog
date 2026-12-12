"""Sortable, paginated cover gallery. Only the visible page loads artwork."""
from dataclasses import replace
from io import BytesIO
import struct
import tkinter as tk
from tkinter import ttk

from app.domain.cover_library import SORT_KEYS, ShowGroup, collect_shows, ordered_covers
from app.ui.generated_posters import generated_poster
from app.ui.library_icons import CATEGORY_ICONS, library_icon

PAGE_SIZE = 24
ART_SIZE = (122, 168)


def render_cover(master, blob, *, poster=False):
    # Only cached PNGs with bounded dimensions reach the decoder.
    if not blob or len(blob) < 24 or blob[:8] != b"\x89PNG\r\n\x1a\n" or blob[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", blob[16:24])
    if not (0 < width <= 1024 and 0 < height <= 1024):
        return None
    try:
        from PIL import Image, ImageDraw, ImageOps
    except ImportError:
        try:
            original = tk.PhotoImage(master=master, data=blob, format="png")
            factor = max(1, (max(width, height) + ART_SIZE[0] - 1) // ART_SIZE[0])
            return original.subsample(factor)
        except tk.TclError:
            return None
    try:
        with Image.open(BytesIO(blob), formats=("PNG",)) as image:
            source = image.convert("RGBA")
            if poster and 0.4 <= width / height <= 1.0:
                source = ImageOps.fit(source, ART_SIZE, method=Image.Resampling.LANCZOS)
                mask = Image.new("L", ART_SIZE)
                ImageDraw.Draw(mask).rounded_rectangle((0, 0, ART_SIZE[0] - 1, ART_SIZE[1] - 1), radius=10, fill=255)
                source.putalpha(mask)
            else:
                source.thumbnail(ART_SIZE)
            output = BytesIO()
            source.save(output, format="PNG")
            return tk.PhotoImage(master=master, data=output.getvalue(), format="png")
    except (OSError, ValueError, tk.TclError):
        return None


class CoverGrid(ttk.Frame):
    def __init__(self, parent, header, artwork, on_select, on_open, on_menu, on_show_enter, show_details, on_show_edit):
        super().__init__(parent, style="Gallery.TFrame")
        self.artwork = artwork
        self.on_select = on_select
        self.on_open = on_open
        self.on_menu = on_menu
        self.files = []
        self.covers = []
        self.groups = {}
        self.on_show_enter = on_show_enter
        self.show_details = show_details
        self.on_show_edit = on_show_edit
        self.collection_details = {}
        self.generated_covers = True
        self.page = 0
        self.selected_item = None
        self.buttons = {}
        self.images = {}
        self.columns = 0
        self.tiles = {}
        self.sort_by = tk.StringVar(value=SORT_KEYS[0])
        self.descending = tk.BooleanVar()
        self.sort_label = tk.StringVar(value="Sort: Title")
        self.sort_control = ttk.Menubutton(header, textvariable=self.sort_label, style="Library.Menu.TMenubutton")
        sort_menu = tk.Menu(self.sort_control, tearoff=False)
        for kind in SORT_KEYS:
            sort_menu.add_radiobutton(label=kind, variable=self.sort_by, value=kind, command=self.reorder)
        sort_menu.add_separator()
        sort_menu.add_checkbutton(label="Descending", variable=self.descending, command=self.reorder)
        self.sort_control.configure(menu=sort_menu)
        self.canvas_section = ttk.Frame(self, style="Gallery.TFrame")
        self.footer = footer = ttk.Frame(self, style="Gallery.TFrame", padding=(8, 4))
        self.prev = ttk.Button(footer, text="Previous", style="Library.Tool.TButton", command=lambda: self.turn_page(-1))
        self.prev.pack(side="left")
        self.next = ttk.Button(footer, text="Next", style="Library.Tool.TButton", command=lambda: self.turn_page(1))
        self.next.pack(side="right")
        self.count = ttk.Label(footer, style="PosterFooter.TLabel")
        self.count.pack(expand=True)
        self.canvas_section.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(self.canvas_section, background="#ffffff", highlightthickness=0, borderwidth=0)
        scrollbar = ttk.Scrollbar(self.canvas_section, orient="vertical", command=self.canvas.yview)
        self.canvas.pack(side="left", fill="both", expand=True)
        def scroll_position(first, last):
            if float(first) <= 0 and float(last) >= 1:
                if scrollbar.winfo_manager():
                    scrollbar.pack_forget()
            elif not scrollbar.winfo_manager():
                scrollbar.pack(side="right", fill="y", before=self.canvas)
            scrollbar.set(first, last)
        self.canvas.configure(yscrollcommand=scroll_position, yscrollincrement=22)
        self.cards = ttk.Frame(self.canvas, style="Gallery.TFrame", padding=(6, 4))
        self.cards_window = self.canvas.create_window(0, 0, window=self.cards, anchor="nw")
        self.cards.bind("<Configure>", lambda _: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self.resize)
        self.bind_scroll(self.canvas)
        self.bind_scroll(self.cards)
        self.placeholders = {category: self.placeholder_for(icon)
                             for category, icon in CATEGORY_ICONS.items()}
        self.placeholder = self.placeholders["Other"]

    def placeholder_for(self, icon):
        tile = tk.PhotoImage(master=self, width=ART_SIZE[0], height=ART_SIZE[1])
        tile.put("#edf3fb", to=(0, 0, *ART_SIZE))
        tile.put("#dce9f9", to=(0, 96, ART_SIZE[0], ART_SIZE[1]))
        mark = library_icon(self, icon, scale=3)
        tile.tk.call(tile, "copy", mark, "-to", (ART_SIZE[0] - mark.width()) // 2, 38)
        return tile

    def bind_scroll(self, widget):
        def scroll(event):
            step = -1 if event.num == 4 or (event.num != 5 and event.delta > 0) else 1
            self.canvas.yview_scroll(step * 3, "units")
            return "break"
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            widget.bind(sequence, scroll)

    @property
    def current_show(self):
        return self.groups.get(self.selected_item[1]) if isinstance(self.selected_item, tuple) else None

    @staticmethod
    def supports_show_info(card):
        return 0 < len(card.key) <= 512 and all(ord(char) >= 32 for char in card.key)

    def set_results(self, covers):
        files = collect_shows(covers)
        keys = [card.key for card in files if isinstance(card, ShowGroup) and self.supports_show_info(card)]
        self.collection_details = self.show_details.get_many(keys)
        self.files = [
            replace(card, title=self.collection_details[card.key].title)
            if isinstance(card, ShowGroup) and card.key in self.collection_details and self.collection_details[card.key].title
            else card
            for card in files
        ]
        self.groups = {cover.key: cover for cover in self.files if isinstance(cover, ShowGroup)}
        self.reorder()

    def reorder(self):
        self.sort_label.set(f"Sort: {self.sort_by.get()}" + (" (desc.)" if self.descending.get() else ""))
        self.covers = ordered_covers(self.files, self.sort_by.get(), self.descending.get())
        self.page = 0
        if self.current_show:
            index = self.covers.index(self.current_show)
            self.page = index // PAGE_SIZE
        self.render_page()

    def open_group(self, group, focus=False):
        self.select(("show", group.key))
        if focus:
            self.on_show_enter()
        return "break"

    def back(self):
        item = self.selected_item
        self.select(None)
        if item in self.buttons:
            self.buttons[item].focus_set()
        return "break"

    def turn_page(self, delta):
        page = self.page + delta
        if 0 <= page and page * PAGE_SIZE < len(self.covers):
            self.page = page
            self.render_page()

    def select(self, item):
        self.paint_tile(self.selected_item, False)
        self.selected_item = item
        self.paint_tile(item, True)
        self.on_select()

    def paint_tile(self, item, selected):
        if item not in self.tiles:
            return
        frame, title, subtitle = self.tiles[item]
        stem = "ActivePoster" if selected else "Poster"
        frame.configure(style=f"{stem}.TFrame")
        title.configure(style=f"{stem}.Title.TLabel")
        subtitle.configure(style=f"{stem}.Hint.TLabel")
        self.buttons[item].configure(style=f"{stem}.TButton")

    def render_page(self):
        previous = self.selected_item if isinstance(self.selected_item, tuple) else None
        self.selected_item = None
        for widget in self.cards.winfo_children():
            widget.destroy()
        self.buttons.clear()
        self.tiles.clear()
        self.images.clear()
        start = self.page * PAGE_SIZE
        if len(self.covers) > PAGE_SIZE:
            self.footer.pack(fill="x", side="bottom", before=self.canvas_section)
        else:
            self.footer.pack_forget()
        page_covers = self.covers[start:start + PAGE_SIZE]
        self.prev.state(["!disabled"] if start else ["disabled"])
        self.next.state(["!disabled"] if start + len(page_covers) < len(self.covers) else ["disabled"])
        self.count.configure(text=f"{start + 1:,} to {start + len(page_covers):,} of {len(self.covers):,}"
                             if page_covers else "No matching covers")
        if page_covers:
            manual = self.show_details.get_many(
                [card.key for card in page_covers if isinstance(card, ShowGroup) and card.key in self.collection_details],
                include_artwork=True,
            )
            art_covers = [cover.artwork if isinstance(cover, ShowGroup) else cover for cover in page_covers]
            art = self.artwork([(cover.drive, cover.path) for cover in art_covers if cover])
            for cover, source in zip(page_covers, art_covers):
                grouped = isinstance(cover, ShowGroup)
                item = ("show", cover.key) if grouped else cover.item
                category = "TV shows" if grouped else cover.category
                fallback = self.placeholders.get(category, self.placeholder)
                custom = manual.get(cover.key) if grouped else None
                data = custom.artwork if custom and custom.artwork else art.get((source.drive, source.path)) if source else None
                image = render_cover(self, data, poster=category in {"TV shows", "Movies & videos"})
                if image is not None and (image.width(), image.height()) != ART_SIZE:
                    tile = tk.PhotoImage(master=self, width=ART_SIZE[0], height=ART_SIZE[1])
                    tile.put("#f3f6fc", to=(0, 0, *ART_SIZE))
                    tile.tk.call(tile, "copy", image, "-to", (ART_SIZE[0] - image.width()) // 2,
                                 (ART_SIZE[1] - image.height()) // 2)
                    image = tile
                if image is None and self.generated_covers:
                    identity = f"show:{cover.key}" if grouped else f"file:{cover.drive}\0{cover.path}"
                    data = generated_poster(identity, ART_SIZE)
                    if data is not None:
                        image = tk.PhotoImage(master=self, data=data, format="png")
                self.images[item] = image or fallback
                if grouped:
                    count = cover.episode_count
                    subtitle = f"{count} {'episode' if count == 1 else 'episodes'}"
                    action = lambda group=cover: self.open_group(group)
                    open_action = lambda _, group=cover: self.open_group(group, focus=True)
                else:
                    subtitle = cover.drive
                    action = lambda item=item: self.select(item)
                    open_action = lambda _, item=item: self.open(item)
                title = self.truncate(cover.title)
                tile = ttk.Frame(self.cards, style="Poster.TFrame", padding=5)
                button = ttk.Button(tile, text=f"{title}\n{self.truncate(subtitle)}", image=self.images[item],
                                    compound="image", style="Poster.TButton", command=action)
                button.pack(anchor="w")
                title_label = ttk.Label(tile, text=title, style="Poster.Title.TLabel")
                title_label.pack(anchor="w", pady=(5, 0))
                subtitle_label = ttk.Label(tile, text=self.truncate(subtitle), style="Poster.Hint.TLabel")
                subtitle_label.pack(anchor="w", pady=(1, 1))
                for label in (title_label, subtitle_label):
                    label.bind("<Button-1>", lambda _, action=action: action())
                    label.bind("<Button-3>", lambda event, cover=cover: self.context_menu(event, cover))
                    self.bind_scroll(label)
                self.tiles[item] = (tile, title_label, subtitle_label)
                if not grouped:
                    button.bind("<Double-1>", open_action)
                button.bind("<Return>", open_action)
                button.bind("<Escape>", lambda _: self.back())
                button.bind("<FocusIn>", lambda _, control=button: self.reveal(control))
                for sequence, shift in (("<Left>", -1), ("<Right>", 1), ("<Up>", "up"), ("<Down>", "down")):
                    button.bind(sequence, lambda _, item=item, shift=shift: self.move_focus(item, shift))
                button.bind("<Shift-F10>", lambda event, cover=cover: self.context_menu(event, cover, keyboard=True))
                button.bind("<Button-3>", lambda event, cover=cover: self.context_menu(event, cover))
                if self.tk.call("tk", "windowingsystem") == "aqua":
                    for sequence in ("<Button-2>", "<Control-Button-1>"):
                        button.bind(sequence, lambda event, cover=cover: self.context_menu(event, cover))
                self.bind_scroll(button)
                self.buttons[item] = button
        else:
            ttk.Label(self.cards, text="Try another search or category.",
                      style="PosterFooter.TLabel").grid(padx=10, pady=14, sticky="w")
        self.columns = 0
        self.layout(self.canvas.winfo_width())
        self.canvas.yview_moveto(0)
        self.select(previous if previous in self.buttons else None)

    @staticmethod
    def truncate(label):
        return label if len(label) <= 20 else label[:17] + "..."

    def move_focus(self, item, shift):
        items = list(self.buttons)
        if shift in ("up", "down"):
            shift = self.columns if shift == "down" else -self.columns
        target = items.index(item) + shift
        if 0 <= target < len(items):
            self.buttons[items[target]].focus_set()
            self.select(items[target])
        return "break"

    def context_menu(self, event, cover, keyboard=False):
        x = event.widget.winfo_rootx() + 12 if keyboard else event.x_root
        y = event.widget.winfo_rooty() + 18 if keyboard else event.y_root
        if isinstance(cover, ShowGroup):
            menu = tk.Menu(self, tearoff=False)
            menu.add_command(label="Open episodes", command=lambda: self.open_group(cover, focus=True))
            if self.supports_show_info(cover):
                menu.add_command(label="Edit Show Info...", command=lambda: self.on_show_edit(cover))
            try:
                menu.tk_popup(x, y)
            finally:
                menu.grab_release()
        else:
            self.select(cover.item)
            self.on_menu(x, y)
        return "break"

    def open(self, item):
        self.select(item)
        self.on_open()
        return "break"

    def reveal(self, button):
        height = self.cards.winfo_height()
        top = self.canvas.canvasy(0)
        bottom = top + self.canvas.winfo_height()
        y0 = button.master.winfo_y()
        y1 = y0 + button.master.winfo_height()
        if height > 1 and y0 < top:
            self.canvas.yview_moveto(y0 / height)
        elif height > 1 and y1 > bottom:
            self.canvas.yview_moveto((y1 - self.canvas.winfo_height()) / height)

    def resize(self, event):
        width = max(1, event.width - 8)
        self.canvas.itemconfigure(self.cards_window, width=width)
        self.canvas.coords(self.cards_window, -2, 2)
        self.layout(width)

    def layout(self, width):
        columns = max(1, min(4, width // 138))
        if columns == self.columns:
            return
        for index in range(max(columns, self.columns)):
            self.cards.columnconfigure(index, weight=int(index < columns), uniform="covers")
        self.columns = columns
        for index, (tile, _, _) in enumerate(self.tiles.values()):
            column = index % columns
            tile.grid(row=index // columns, column=column,
                      padx=(1, 5) if columns == 4 and column == 0 else (2, 4),
                      pady=3, sticky="n")
