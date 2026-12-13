"""Sortable continuous gallery. Fetch artwork only around the viewport."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from io import BytesIO
import struct
import tkinter as tk
from tkinter import font, ttk

from app.ui.library_components import library_menu
from app.domain.cover_library import SORT_KEYS, ShowGroup, collect_shows, movie_caption, ordered_covers
from app.ui.generated_posters import generated_poster
from app.ui.library_icons import CATEGORY_ICONS, library_icon
from app.ui.trackpad_zoom import attach_trackpad_zoom

ARTWORK_BATCH_SIZE = 24
TILE_BATCH_SIZE = 24
# Keep even a single-column, fully zoomed small grid under X11's drawable limit.
VIRTUAL_THRESHOLD = 84
GENERATED_ART_BATCH = 4
OVERSCAN = 220
ART_SIZE = (122, 168)
ZOOM_LEVELS = (.75, .875, 1.0, 1.125, 1.25, 1.5)
DEFAULT_ZOOM = ZOOM_LEVELS.index(1.0)


def render_cover(master, blob, *, poster=False, size=ART_SIZE):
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
            factor = max(1, (max(width, height) + size[0] - 1) // size[0])
            return original.subsample(factor)
        except tk.TclError:
            return None
    try:
        with Image.open(BytesIO(blob), formats=("PNG",)) as image:
            source = image.convert("RGBA")
            if poster and 0.4 <= width / height <= 1.0:
                source = ImageOps.fit(source, size, method=Image.Resampling.LANCZOS)
                mask = Image.new("L", size)
                ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=10, fill=255)
                source.putalpha(mask)
            else:
                source.thumbnail(size)
            output = BytesIO()
            source.save(output, format="PNG")
            return tk.PhotoImage(master=master, data=output.getvalue(), format="png")
    except (OSError, ValueError, tk.TclError):
        return None


def generate_batch(requests, size):
    """Compute PNGs without accessing Tk or the catalog."""
    result = []
    for item, identity in requests:
        try:
            result.append((item, generated_poster(identity, size)))
        except (OSError, ValueError):
            result.append((item, None))
    return result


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
        self.zoom_level = DEFAULT_ZOOM
        self.art_size = ART_SIZE
        self.magnification = 0.
        style = ttk.Style(self)
        self.caption_fonts = {
            variant: font.Font(root=self, font=style.lookup(f"Poster.{variant}.TLabel", "font"))
            for variant in ("Title", "Hint")
        }
        self.caption_sizes = {variant: face.cget("size") for variant, face in self.caption_fonts.items()}
        for variant, face in self.caption_fonts.items():
            for state in ("Poster", "ActivePoster"):
                style.configure(f"{state}.{variant}.TLabel", font=face)
        self.loaded_count = 0
        self.window_rows = None
        self.window_height_rows = 0
        self.window_first = 0
        self.window_y = 2
        self.scroll_job = None
        self.poster_worker = None
        self.poster_future = None
        self.poster_poll = None
        self.poster_epoch = 0
        self.poster_pending = {}
        self.selected_item = None
        self.episode_panel = None
        self.buttons = {}
        self.images = {}
        self.indices = {}
        self.empty_label = None
        self.columns = 0
        self.tiles = {}
        self.sort_by = tk.StringVar(value=SORT_KEYS[0])
        self.descending = tk.BooleanVar()
        self.sort_label = tk.StringVar(value="Sort: Title")
        self.sort_control = ttk.Menubutton(header, textvariable=self.sort_label, style="Library.Menu.TMenubutton")
        sort_menu = library_menu(self.sort_control)
        for kind in SORT_KEYS:
            sort_menu.add_radiobutton(label=kind, variable=self.sort_by, value=kind, command=self.reorder)
        sort_menu.add_separator()
        sort_menu.add_checkbutton(label="Descending", variable=self.descending, command=self.reorder)
        self.sort_control.configure(menu=sort_menu)
        self.canvas_section = ttk.Frame(self, style="Gallery.TFrame")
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
            self.queue_scroll_work()
        self.canvas.configure(yscrollcommand=scroll_position, yscrollincrement=22)
        self.cards = ttk.Frame(self.canvas, style="Gallery.TFrame", padding=(6, 4))
        self.cards_window = self.canvas.create_window(0, 0, window=self.cards, anchor="nw")
        self.cards.bind("<Configure>", self.configure_cards)
        self.canvas.bind("<Configure>", self.resize)
        self.bind("<Map>", lambda _: self.queue_scroll_work())
        self.bind("<Destroy>", self.cancel_scroll_work)
        self.windowing_system = self.tk.call("tk", "windowingsystem")
        self.precise_remainder = 0
        self.precise_scroll = bool(self.tk.call("info", "commands", "::tk::PreciseScrollDeltas"))
        for target in (self.canvas, self.cards, scrollbar):
            self.bind_scroll(target)
        self.drive_icon = library_icon(self, "drive")
        self.placeholders = {category: self.placeholder_for(icon)
                             for category, icon in CATEGORY_ICONS.items()}
        self.placeholder = self.placeholders["Other"]
        attach_trackpad_zoom(self.canvas, self.handle_trackpad_magnification)

    def placeholder_for(self, icon):
        width, height = self.art_size
        tile = tk.PhotoImage(master=self, width=width, height=height)
        tile.put("#edf3fb", to=(0, 0, width, height))
        tile.put("#dce9f9", to=(0, int(height * .57), width, height))
        mark = library_icon(self, icon, scale=3)
        tile.tk.call(tile, "copy", mark, "-to", (width - mark.width()) // 2, max(0, height // 4))
        return tile

    def bind_scroll(self, widget):
        widget.bind("<MouseWheel>", self.scroll_wheel)
        if self.windowing_system == "x11":
            for sequence in ("<Button-4>", "<Button-5>"):
                widget.bind(sequence, self.scroll_wheel)
        if self.precise_scroll:
            widget.bind("<TouchpadScroll>", self.scroll_precisely)

    def scroll_wheel(self, event):
        if event.num == 4:
            ticks = 1
        elif event.num == 5:
            ticks = -1
        elif event.delta:
            ticks = max(1, abs(event.delta) // 120) * (1 if event.delta > 0 else -1)
        else:
            return None
        self.precise_remainder = 0
        if event.state & 0x4:  # Preserve the Control-wheel cover zoom fallback.
            self.zoom_by(1 if ticks > 0 else -1)
        else:
            self.canvas.yview_scroll(-3 * ticks, "units")
        return "break"

    def scroll_precisely(self, event):
        # Tk 9 packs signed horizontal and vertical pixel deltas in event.delta.
        vertical = event.delta & 0xffff
        if vertical & 0x8000:
            vertical -= 0x10000
        if not vertical:
            return None
        # Preserve the gallery's existing scroll unit and top alignment. Small
        # precision events add up across the gesture instead of being dropped.
        self.precise_remainder -= vertical
        unit = int(self.canvas.cget("yscrollincrement"))
        units = int(self.precise_remainder / unit)
        if units:
            self.precise_remainder -= units * unit
            self.canvas.yview_scroll(units, "units")
        return "break"

    def handle_trackpad_magnification(self, amount):
        if not self.winfo_ismapped():
            return False
        self.magnification += amount
        if abs(self.magnification) >= .12:
            direction = 1 if self.magnification > 0 else -1
            self.magnification = 0.
            self.zoom_by(direction)
        return True

    def zoom_by(self, delta):
        return self.set_zoom(self.zoom_level + delta)

    def actual_size(self):
        return self.set_zoom(DEFAULT_ZOOM)

    def set_zoom(self, level):
        if not self.winfo_ismapped():
            return None
        level = max(0, min(level, len(ZOOM_LEVELS) - 1))
        if level == self.zoom_level:
            return "break"
        top = self.canvas.canvasy(0)
        episode = self.episode_row()
        panel_y = self.logical_row_y(episode) - self.panel_height() if self.virtual and episode is not None else None
        panel_visible = panel_y is not None and panel_y < top + self.canvas.winfo_height() and top < panel_y + self.panel_height()
        row = self.cover_row_at(top)
        anchor = min(max(self.loaded_count - 1, 0), row * self.columns)
        self.zoom_level = level
        scale = ZOOM_LEVELS[level]
        self.art_size = tuple(round(size * scale) for size in ART_SIZE)
        for variant, face in self.caption_fonts.items():
            base = self.caption_sizes[variant]
            face.configure(size=round(base * scale))
        self.placeholders = {category: self.placeholder_for(icon)
                             for category, icon in CATEGORY_ICONS.items()}
        self.placeholder = self.placeholders["Other"]
        for item, (_, title, subtitle, drive) in self.tiles.items():
            cover = self.covers[self.indices[item]]
            grouped = isinstance(cover, ShowGroup)
            self.buttons[item].configure(image=self.placeholders.get("TV shows" if grouped else cover.category,
                                                                      self.placeholder))
            title.configure(text=self.title_text(cover))
            if not grouped:
                subtitle.configure(text=self.truncate(cover.director if drive is not None else cover.drive))
            if drive is not None:
                drive.configure(text=self.truncate(cover.drive))
        self.reset_posters()
        self.images.clear()
        self.layout(max(1, self.canvas.winfo_width() - 8), force=True)
        self.update_idletasks()
        if self.virtual:
            self.canvas.yview_moveto(self.logical_row_y(anchor // self.columns) / self.scroll_height())
            if panel_visible:
                panel_y = self.logical_row_y(self.episode_row()) - self.panel_height()
                self.reveal_range(panel_y, panel_y + min(130, self.panel_height()))
        elif self.loaded_count:
            key = self.item_key(self.covers[anchor])
            tile_y = self.tiles[key][0].winfo_y()
            self.canvas.yview_moveto(tile_y / max(1, self.cards.winfo_height()))
        self.queue_scroll_work()
        return "break"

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
        previous = self.selected_item if self.current_show else None
        self.selected_item = None
        for widget in self.cards.winfo_children():
            if widget is not self.episode_panel:
                widget.destroy()
        if self.episode_panel is not None:
            self.episode_panel.grid_remove()
        self.buttons.clear()
        self.tiles.clear()
        self.reset_posters()
        self.images.clear()
        self.indices = {self.item_key(cover): index for index, cover in enumerate(self.covers)}
        self.loaded_count = len(self.covers) if self.virtual else 0
        self.clear_window_rows()
        if self.virtual:
            self.canvas.yview_moveto(0)
        self.layout(max(1, self.canvas.winfo_width() - 8), force=True)
        self.precise_remainder = 0
        self.canvas.yview_moveto(0)
        if self.covers:
            if not self.virtual:
                self.append_tiles()
            self.empty_label = None
        else:
            self.empty_label = ttk.Label(self.cards, text="Try another search or category.",
                                         style="PosterFooter.TLabel")
            self.empty_label.grid(padx=10, pady=14, sticky="w")
        self.select(previous if previous in self.indices and (self.virtual or previous in self.tiles) else None)
        self.queue_scroll_work()

    @staticmethod
    def item_key(cover):
        return ("show", cover.key) if isinstance(cover, ShowGroup) else cover.item

    def cancel_scroll_work(self, event):
        if event.widget is not self:
            return
        for job in (self.scroll_job, self.poster_poll):
            if job is not None:
                self.after_cancel(job)
        self.scroll_job = self.poster_poll = None
        self.reset_posters()
        if self.poster_worker is not None:
            # Finish at most one four-poster batch before Tcl is destroyed.
            self.poster_worker.shutdown(wait=True, cancel_futures=True)

    def reset_posters(self):
        self.poster_epoch += 1
        self.poster_pending.clear()

    def queue_posters(self):
        if self.poster_future is not None or not self.poster_pending:
            return
        if self.poster_worker is None:
            self.poster_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="catalog-poster")
        requests = []
        for _ in range(min(GENERATED_ART_BATCH, len(self.poster_pending))):
            item = next(iter(self.poster_pending))
            requests.append((item, self.poster_pending.pop(item)))
        self.poster_future = (self.poster_epoch, self.poster_worker.submit(generate_batch, requests, self.art_size))
        self.poster_poll = self.after(8, self.finish_posters)

    def finish_posters(self):
        self.poster_poll = None
        epoch, future = self.poster_future
        if not future.done():
            self.poster_poll = self.after(8, self.finish_posters)
            return
        self.poster_future = None
        for item, data in future.result():
            if epoch != self.poster_epoch or not data or item not in self.images:
                continue
            try:
                image = tk.PhotoImage(master=self, data=data, format="png")
            except tk.TclError:
                continue
            self.poster_pending.pop(item, None)
            self.images[item] = image
            self.buttons[item].configure(image=image)
        self.queue_posters()

    def queue_scroll_work(self):
        if self.scroll_job is None:
            self.scroll_job = self.after_idle(self.scroll_work)

    def scroll_work(self):
        self.scroll_job = None
        if not self.winfo_ismapped() or not self.covers:
            return
        top = self.canvas.canvasy(0)
        bottom = top + self.canvas.winfo_height()
        if self.virtual:
            self.render_window(top, bottom)
            self.refresh_visible_art(top, bottom)
            return
        height = self.cards.winfo_height()
        if self.loaded_count < len(self.covers) and bottom + OVERSCAN >= height:
            self.append_tiles()
        self.refresh_visible_art(top, bottom)

    def open_group(self, group, focus=False):
        key = ("show", group.key)
        if not focus and key == self.selected_item:
            return self.back()
        self.select(key)
        self.update_idletasks()
        panel = self.episode_panel
        if self.virtual and panel is not None:
            # Reveal the episode header in logical canvas coordinates. X11
            # window coordinates cannot represent a placement this deep.
            panel_y = self.logical_row_y(self.episode_row()) - self.panel_height()
            self.reveal_range(panel_y, panel_y + min(130, self.panel_height()))
            top = self.canvas.canvasy(0)
            self.render_window(top, top + self.canvas.winfo_height())
            self.update_idletasks()
        elif panel is not None and panel.winfo_ismapped():
            self.reveal_range(panel.winfo_y(), panel.winfo_y() + min(130, panel.winfo_height()))
        if focus:
            self.on_show_enter()
        return "break"

    def back(self):
        item = self.selected_item
        self.select(None)
        if item in self.buttons:
            self.buttons[item].focus_set()
        return "break"

    def select(self, item):
        previous_row = self.episode_row()
        self.paint_tile(self.selected_item, False)
        self.selected_item = item
        self.paint_tile(item, True)
        self.on_select()
        if previous_row != self.episode_row():
            self.layout(max(1, self.canvas.winfo_width() - 8), force=True)
        else:
            self.place_episode_panel()
        self.queue_scroll_work()

    def paint_tile(self, item, selected):
        if item not in self.tiles:
            return
        frame, title, subtitle, drive = self.tiles[item]
        stem = "ActivePoster" if selected else "Poster"
        frame.configure(style=f"{stem}.TFrame")
        title.configure(style=f"{stem}.Title.TLabel")
        subtitle.configure(style=f"{stem}.Hint.TLabel")
        if drive is not None:
            drive.configure(style=f"{stem}.Hint.TLabel")
        self.buttons[item].configure(style=f"{stem}.TButton")

    def append_tiles(self):
        start = self.loaded_count
        stop = min(len(self.covers), start + TILE_BATCH_SIZE)
        for index in range(start, stop):
            self.add_tile(index)
        self.loaded_count = stop

    def add_tile(self, index):
        cover = self.covers[index]
        grouped = isinstance(cover, ShowGroup)
        item = self.item_key(cover)
        fallback = self.placeholders.get("TV shows" if grouped else cover.category, self.placeholder)
        self.make_tile(cover, grouped, item, fallback)
        self.place_tile(index, self.tiles[item][0])
        self.paint_tile(item, item == self.selected_item)

    def make_tile(self, cover, grouped, item, fallback):
        if grouped:
            count = cover.episode_count
            subtitle = f"{count} {'episode' if count == 1 else 'episodes'}"
            if seasons := cover.season_count:
                subtitle = f"{seasons} {'season' if seasons == 1 else 'seasons'}\n{subtitle}"
            action = lambda group=cover: self.open_group(group)
            open_action = lambda _, group=cover: self.open_group(group, focus=True)
        else:
            subtitle = cover.director if cover.category == "Movies & videos" else cover.drive
            action = lambda item=item: self.select(item)
            open_action = lambda _, item=item: self.open(item)
        movie = not grouped and cover.category == "Movies & videos"
        title = self.title_text(cover)
        tile = ttk.Frame(self.cards, style="Poster.TFrame", padding=5)
        self.bind_scroll(tile)
        caption = subtitle if grouped else self.truncate(subtitle)
        button = ttk.Button(tile, text=f"{title}\n{caption}", image=fallback,
                            compound="image", style="Poster.TButton", command=action)
        button.pack(anchor="w")
        title_label = ttk.Label(tile, text=title, style="Poster.Title.TLabel")
        title_label.pack(anchor="w", pady=(5, 0))
        subtitle_label = ttk.Label(tile, text=caption, style="Poster.Hint.TLabel")
        if subtitle or not movie:
            subtitle_label.pack(anchor="w", pady=(1, 1))
        drive = None
        if movie:
            drive = ttk.Label(tile, text=self.truncate(cover.drive), image=self.drive_icon, compound="left",
                              style="Poster.Hint.TLabel")
            drive.pack(anchor="w", pady=(2, 1))
            button.configure(text=" / ".join(filter(None, (title, subtitle, cover.drive))))
        for label in (title_label, subtitle_label, drive):
            if label is None:
                continue
            label.bind("<Button-1>", lambda _, action=action: action())
            label.bind("<Button-3>", lambda event, cover=cover: self.context_menu(event, cover))
            self.bind_scroll(label)
        self.tiles[item] = (tile, title_label, subtitle_label, drive)
        if not grouped:
            button.bind("<Double-1>", open_action)
        button.bind("<Return>", open_action)
        button.bind("<Escape>", lambda _: self.back())
        button.bind("<FocusIn>", lambda event: self.reveal(event.widget))
        for sequence, shift in (("<Left>", -1), ("<Right>", 1), ("<Up>", "up"), ("<Down>", "down")):
            button.bind(sequence, lambda _, item=item, shift=shift: self.move_focus(item, shift))
        button.bind("<Shift-F10>", lambda event, cover=cover: self.context_menu(event, cover, keyboard=True))
        button.bind("<Button-3>", lambda event, cover=cover: self.context_menu(event, cover))
        if self.tk.call("tk", "windowingsystem") == "aqua":
            for sequence in ("<Button-2>", "<Control-Button-1>"):
                button.bind(sequence, lambda event, cover=cover: self.context_menu(event, cover))
        self.bind_scroll(button)
        self.buttons[item] = button

    def refresh_visible_art(self, top, bottom):
        pending = []
        near_items = set()
        first_row = self.cover_row_at(top - OVERSCAN)
        last_row = max(first_row, self.cover_row_at(bottom + OVERSCAN))
        start = first_row * self.columns
        stop = min(self.loaded_count, (last_row + 1) * self.columns)
        for cover in self.covers[start:stop]:
            item = self.item_key(cover)
            tile = self.tiles.get(item)
            if tile and (self.virtual or tile[0].winfo_height() > 1):
                near_items.add(item)
                if item not in self.images:
                    pending.append(cover)
        for item in self.images.keys() - near_items:
            cover = self.covers[self.indices[item]]
            category = "TV shows" if isinstance(cover, ShowGroup) else cover.category
            self.buttons[item].configure(image=self.placeholders.get(category, self.placeholder))
            del self.images[item]
            self.poster_pending.pop(item, None)
        for start in range(0, len(pending), ARTWORK_BATCH_SIZE):
            self.load_artwork(pending[start:start + ARTWORK_BATCH_SIZE])

    def load_artwork(self, covers):
        manual = self.show_details.get_many(
            [cover.key for cover in covers if isinstance(cover, ShowGroup) and cover.key in self.collection_details],
            include_artwork=True,
        )
        sources = [cover.artwork if isinstance(cover, ShowGroup) else cover for cover in covers]
        art = self.artwork([(source.drive, source.path) for source in sources if source])
        for cover, source in zip(covers, sources):
            grouped = isinstance(cover, ShowGroup)
            item = self.item_key(cover)
            category = "TV shows" if grouped else cover.category
            custom = manual.get(cover.key) if grouped else None
            data = custom.artwork if custom and custom.artwork else art.get((source.drive, source.path)) if source else None
            image = render_cover(self, data, poster=category in {"TV shows", "Movies & videos"}, size=self.art_size)
            if image is not None and (image.width(), image.height()) != self.art_size:
                tile = tk.PhotoImage(master=self, width=self.art_size[0], height=self.art_size[1])
                tile.put("#f3f6fc", to=(0, 0, *self.art_size))
                tile.tk.call(tile, "copy", image, "-to", (self.art_size[0] - image.width()) // 2,
                             (self.art_size[1] - image.height()) // 2)
                image = tile
            if image is None and self.generated_covers:
                identity = f"show:{cover.key}" if grouped else f"file:{cover.drive}\0{cover.path}"
                self.poster_pending[item] = identity
            self.images[item] = image or self.placeholders.get(category, self.placeholder)
            self.buttons[item].configure(image=self.images[item])
        self.queue_posters()

    def title_text(self, cover):
        budget = round(20 * ZOOM_LEVELS[self.zoom_level])
        if not isinstance(cover, ShowGroup) and cover.category == "Movies & videos":
            return movie_caption(cover.title, cover.year, width=budget)
        return self.truncate(cover.title)

    def truncate(self, label):
        budget = round(20 * ZOOM_LEVELS[self.zoom_level])
        return label if len(label) <= budget else label[:budget - 3] + "..."

    def move_focus(self, item, shift):
        if shift in ("up", "down"):
            shift = self.columns if shift == "down" else -self.columns
        target = self.indices[item] + shift
        if 0 <= target < len(self.covers):
            target_item = self.item_key(self.covers[target])
            if self.virtual and target_item not in self.buttons:
                y = self.logical_row_y(target // self.columns)
                self.reveal_range(y, y + self.row_height())
                self.render_window(self.canvas.canvasy(0), self.canvas.canvasy(0) + self.canvas.winfo_height())
                self.update_idletasks()
            elif target >= self.loaded_count:
                self.append_tiles()
                self.update_idletasks()
            self.buttons[target_item].focus_set()
            self.reveal(self.buttons[target_item])
            self.select(target_item)
        return "break"

    def context_menu(self, event, cover, keyboard=False):
        x = event.widget.winfo_rootx() + 12 if keyboard else event.x_root
        y = event.widget.winfo_rooty() + 18 if keyboard else event.y_root
        if isinstance(cover, ShowGroup):
            menu = library_menu(self)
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
        if self.virtual:
            # Resolve the logical row from the focused widget, not its X11 position.
            key = next((item for item, candidate in self.buttons.items() if candidate is button), None)
            if key is not None:
                y0 = self.logical_row_y(self.indices[key] // self.columns)
                self.reveal_range(y0, y0 + self.row_height())
            return
        y0 = button.master.winfo_y()
        self.reveal_range(y0, y0 + button.master.winfo_height())

    def reveal_episode_range(self, panel_y, height):
        """Reveal an episode row measured in the physical grid window."""
        y0 = panel_y + (self.window_y if self.virtual else 0)
        self.reveal_range(y0, y0 + height)

    def reveal_range(self, y0, y1):
        height = self.scroll_height() if self.virtual else self.cards.winfo_height()
        top = self.canvas.canvasy(0)
        bottom = top + self.canvas.winfo_height()
        if height > 1 and y0 < top:
            self.canvas.yview_moveto(y0 / height)
        elif height > 1 and y1 > bottom:
            self.canvas.yview_moveto((y1 - self.canvas.winfo_height()) / height)

    def resize(self, event):
        width = max(1, event.width - 8)
        self.canvas.itemconfigure(self.cards_window, width=width)
        self.canvas.coords(self.cards_window, -2, self.window_y if self.virtual else 2)
        self.layout(width)
        self.queue_scroll_work()

    def layout(self, width, force=False):
        limit = 4 if self.zoom_level == DEFAULT_ZOOM else 6
        columns = max(1, min(limit, width // (self.art_size[0] + 16)))
        if columns == self.columns and not force:
            return
        for index in range(max(columns, self.columns)):
            self.cards.columnconfigure(index, weight=int(index < columns), uniform="covers")
        self.columns = columns
        if self.virtual:
            top = self.canvas.canvasy(0)
            self.render_window(top, top + self.canvas.winfo_height(), force=True)
            return
        if self.window_y != 2:
            self.window_y = 2
            self.canvas.coords(self.cards_window, -2, self.window_y)
        for item, (tile, *_) in self.tiles.items():
            self.place_tile(self.indices[item], tile)
        self.place_episode_panel()

    @property
    def virtual(self):
        return len(self.covers) > VIRTUAL_THRESHOLD

    def configure_cards(self, _=None):
        if self.virtual:
            self.queue_scroll_work()  # Tk may have recalculated the episode panel's height.
        else:
            bounds = self.canvas.bbox("all")
            if bounds:
                self.canvas.configure(scrollregion=bounds)

    def row_count(self):
        return (len(self.covers) + self.columns - 1) // self.columns

    def row_height(self):
        # Allow a title and two subtitle lines at this zoom. Small collections
        # retain their original variable-height rows; the virtual range is fixed.
        return self.art_size[1] + 46 + self.caption_fonts["Title"].metrics("linespace") + 2 * self.caption_fonts["Hint"].metrics("linespace")

    def panel_height(self):
        return self.episode_panel.winfo_reqheight() + 18 if self.episode_row() is not None and self.episode_panel is not None else 0

    def logical_row_y(self, row):
        episode = self.episode_row()
        return 6 + row * self.row_height() + (self.panel_height() if episode is not None and row >= episode else 0)

    def scroll_height(self):
        return self.logical_row_y(self.row_count()) + 4

    def clear_window_rows(self):
        for row in range(self.window_height_rows):
            self.cards.rowconfigure(row, minsize=0)
        self.window_height_rows = 0
        self.window_rows = None

    def render_window(self, top, bottom, force=False):
        stride = self.row_height()
        episode = self.episode_row()
        panel_height = self.panel_height()
        panel_y = 6 + episode * stride if episode is not None else 0
        first = self.cover_row_at(top - OVERSCAN)
        last = self.cover_row_at(bottom + OVERSCAN)
        inline = (episode is not None and first < episode and
                  bottom + OVERSCAN >= panel_y and top - OVERSCAN < panel_y + panel_height)
        layout = (first, last, inline, episode, panel_height)
        if not force and self.window_rows == layout:
            return
        self.clear_window_rows()
        self.window_rows = layout
        self.window_first = first
        self.window_y = self.logical_row_y(first) - 4
        self.canvas.coords(self.cards_window, -2, self.window_y)
        self.canvas.configure(scrollregion=(-2, 0, max(1, self.canvas.winfo_width() - 8), self.scroll_height()))

        start = first * self.columns
        end = min(len(self.covers), (last + 1) * self.columns)
        visible = {self.item_key(cover) for cover in self.covers[start:end]}
        for item in self.tiles.keys() - visible:
            self.tiles.pop(item)[0].destroy()
            self.buttons.pop(item)
            self.images.pop(item, None)
            self.poster_pending.pop(item, None)

        self.window_height_rows = last - first + 1 + inline
        for row in range(self.window_height_rows):
            height = panel_height if inline and row == episode - first else stride
            self.cards.rowconfigure(row, minsize=height)
        for index in range(start, end):
            item = self.item_key(self.covers[index])
            if item in self.tiles:
                self.place_tile(index, self.tiles[item][0])
            else:
                self.add_tile(index)
        self.place_episode_panel()

    def episode_row(self):
        index = self.indices.get(self.selected_item)
        if self.current_show is not None and index is not None and self.columns:
            return index // self.columns + 1
        return None

    def cover_row_at(self, y):
        if self.virtual:
            pixel = max(0, y - 6)
            episode = self.episode_row()
            stride = self.row_height()
            if episode is not None and pixel >= episode * stride:
                pixel = max(episode * stride - 1, pixel - self.panel_height())
            return min(self.row_count() - 1, int(pixel // stride))
        row = max(0, self.cards.grid_location(10, max(0, int(y)))[1])
        episode_row = self.episode_row()
        return row - 1 if episode_row is not None and row >= episode_row else row

    def place_episode_panel(self):
        if self.episode_panel is None:
            return
        row = self.episode_row()
        if row is None or (self.virtual and (not self.window_rows or not self.window_rows[2])):
            self.episode_panel.grid_remove()
        else:
            if self.virtual:
                row -= self.window_first
            self.episode_panel.grid(row=row, column=0, columnspan=self.columns,
                                    padx=(1, 4), pady=(7, 11), sticky="ew")

    def place_tile(self, index, tile):
        column = index % self.columns
        row = index // self.columns
        episode_row = self.episode_row()
        if episode_row is not None and row >= episode_row and (not self.virtual or self.window_rows[2]):
            row += 1
        if self.virtual:
            row -= self.window_first
        tile.grid(row=row, column=column,
                  padx=(1, 5) if self.columns == 4 and column == 0 else (2, 4),
                  pady=3, sticky="n")
