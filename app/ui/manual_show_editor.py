"""File chooser and editor for explicit, local show artwork and details."""
from pathlib import Path
import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from app.domain.manual_media import KEEP, REMOVE, ShowDetails
from app.infrastructure.local_cover import read_local_cover
from app.ui import dialog_style as ui


class ArtworkEditor(ttk.Frame):
    """Use action=KEEP until the user explicitly chooses or removes a cover."""

    def __init__(self, parent, *, existing=None, fallback="Automatic artwork"):
        super().__init__(parent, style="Dialog.TFrame")
        self.action = KEEP
        self.existing = existing
        self.fallback = fallback
        self.preview = ui.label(self)
        self.preview.grid(row=0, column=0, rowspan=3, sticky="nw", padx=(0, 14))
        self.summary = ui.label(self)
        ui.label(self, kind="Section", text="Cover artwork").grid(row=0, column=1, sticky="nw")
        self.summary.grid(row=1, column=1, sticky="nw", pady=(4, 8))
        actions = ui.frame(self)
        actions.grid(row=2, column=1, sticky="nw")
        ui.button(actions, text="Choose cover", command=self.choose).pack(side="left")
        ui.button(actions, text="Remove cover", command=self.remove).pack(side="left", padx=6)
        ui.button(actions, text="Keep current", command=self.keep).pack(side="left")
        self.render()

    def render(self):
        value = self.existing if self.action is KEEP else self.action
        self.preview.image = None
        self.preview.configure(image="")
        if isinstance(value, bytes):
            try:
                image = tk.PhotoImage(master=self, data=value, format="png")
                factor = max(1, (max(image.width(), image.height()) + 119) // 120)
                self.preview.image = image.subsample(factor)
                self.preview.configure(image=self.preview.image)
            except tk.TclError:
                pass
        label = {
            KEEP: "Keep current cover",
            REMOVE: "Remove saved cover",
        }.get(self.action) if not isinstance(self.action, bytes) else "Use the selected local cover"
        if self.action is KEEP and not self.existing:
            label = self.fallback
        self.summary.configure(text=label)

    def choose(self):
        filename = filedialog.askopenfilename(title="Choose local artwork", parent=self.winfo_toplevel(),
                                              filetypes=[("Pictures", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff"),
                                                         ("All files", "*")])
        if filename:
            try:
                chosen = read_local_cover(Path(filename))
            except (OSError, ValueError) as error:
                messagebox.showerror("Artwork not loaded", str(error), parent=self.winfo_toplevel())
                return
            self.action = chosen
            self.render()

    def remove(self):
        self.action = REMOVE
        self.render()

    def keep(self):
        self.action = KEEP
        self.render()


def open_show_editor(parent, existing, fallback_title, on_save):
    """on_save(ShowDetails, artwork_action) writes catalog state if desired."""
    details = existing or ShowDetails()
    panel, close = ui.dialog(parent, "Show Info", geometry="610x560", minsize=(570, 490))
    frame = ui.frame(panel, padding=20)
    frame.pack(fill="both", expand=True)
    ui.header(frame, "Show Info", f"Collection: {fallback_title}").grid(row=0, columnspan=2, sticky="ew")
    ui.label(frame, kind="Hint", text="Blank fields use catalog defaults. Episode files and episode details stay unchanged.",
             wraplength=464, justify="left").grid(row=1, columnspan=2, sticky="w", pady=(7, 13))
    values = {}
    for index, (label, name) in enumerate((("Display title", "title"), ("Year", "year"), ("Genre", "genre")), start=3):
        ui.label(frame, text=label).grid(row=index, column=0, sticky="w", padx=(0, 10))
        value = tk.StringVar(master=panel, value=getattr(details, name))
        values[name] = value
        entry = ttk.Entry(frame, textvariable=value, width=34, style="Dialog.TEntry")
        entry.grid(row=index, column=1, sticky="ew", pady=4)
        if index == 3:
            ui.focus_when_ready(panel, entry)
    ui.label(frame, text="Overview").grid(row=6, column=0, sticky="nw")
    overview = ui.textbox(frame, wrap="word", width=35, height=4)
    ui.tab_through_text(overview)
    overview.insert("1.0", details.overview)
    overview.grid(row=6, column=1, sticky="ew", pady=(3, 8))
    artwork = ArtworkEditor(frame, existing=details.artwork, fallback="Use an episode cover or generated poster")
    artwork.grid(row=7, columnspan=2, sticky="nw", pady=(8, 12))
    frame.columnconfigure(1, weight=1)
    frame.rowconfigure(7, weight=1)

    def save():
        updated = ShowDetails(values["title"].get(), values["year"].get(), values["genre"].get(), overview.get("1.0", "end-1c"))
        try:
            on_save(updated, artwork.action)
        except (OSError, ValueError, sqlite3.Error) as error:
            messagebox.showerror("Show information not saved", str(error), parent=panel)
            return
        close()

    footer, actions = ui.footer(frame)
    footer.grid(row=8, columnspan=2, sticky="ew")
    ui.button(actions, text="Cancel", command=close).pack(side="right")
    ui.button(actions, text="Save Show Info", command=save, primary=True).pack(side="right", padx=6)
    return panel
