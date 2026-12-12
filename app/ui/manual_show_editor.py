"""File chooser and editor for explicit, local show artwork and details."""
from pathlib import Path
import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from app.domain.manual_media import KEEP, REMOVE, ShowDetails
from app.infrastructure.local_cover import read_local_cover


class ArtworkEditor(ttk.Frame):
    """Use action=KEEP until the user explicitly chooses or removes a cover."""

    def __init__(self, parent, *, existing=None, fallback="Automatic artwork"):
        super().__init__(parent)
        self.action = KEEP
        self.existing = existing
        self.fallback = fallback
        self.preview = ttk.Label(self)
        self.preview.pack(anchor="w")
        self.summary = ttk.Label(self)
        self.summary.pack(anchor="w", pady=(4, 5))
        actions = ttk.Frame(self)
        actions.pack(anchor="w")
        ttk.Button(actions, text="Choose cover…", command=self.choose).pack(side="left")
        ttk.Button(actions, text="Remove cover", command=self.remove).pack(side="left", padx=6)
        ttk.Button(actions, text="Keep current", command=self.keep).pack(side="left")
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
    panel = tk.Toplevel(parent)
    panel.title("Show Info")
    panel.transient(parent)
    panel.grab_set()
    frame = ttk.Frame(panel, padding=16)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Edit show information", style="Inspector.Title.TLabel").grid(row=0, columnspan=2, sticky="w")
    ttk.Label(frame, text=f"Collection: {fallback_title}", wraplength=410).grid(row=1, columnspan=2, sticky="w")
    ttk.Label(frame, text="Applies to this collection only. Blank fields use catalog defaults. Episode files and individual episode details stay unchanged.",
              wraplength=410).grid(row=2, columnspan=2, sticky="w", pady=(4, 8))
    values = {}
    for index, (label, name) in enumerate((("Display title", "title"), ("Year", "year"), ("Genre", "genre")), start=3):
        ttk.Label(frame, text=label).grid(row=index, column=0, sticky="w", padx=(0, 10))
        value = tk.StringVar(master=panel, value=getattr(details, name))
        values[name] = value
        ttk.Entry(frame, textvariable=value, width=34).grid(row=index, column=1, sticky="ew", pady=3)
    ttk.Label(frame, text="Overview").grid(row=6, column=0, sticky="nw")
    overview = tk.Text(frame, wrap="word", width=35, height=4)
    overview.insert("1.0", details.overview)
    overview.grid(row=6, column=1, sticky="ew", pady=(3, 8))
    artwork = ArtworkEditor(frame, existing=details.artwork, fallback="Use an episode cover or generated poster")
    artwork.grid(row=7, columnspan=2, sticky="w", pady=(3, 8))
    frame.columnconfigure(1, weight=1)

    def save():
        updated = ShowDetails(values["title"].get(), values["year"].get(), values["genre"].get(), overview.get("1.0", "end-1c"))
        try:
            on_save(updated, artwork.action)
        except (OSError, ValueError, sqlite3.Error) as error:
            messagebox.showerror("Show information not saved", str(error), parent=panel)
            return
        panel.destroy()

    actions = ttk.Frame(frame)
    actions.grid(row=8, columnspan=2, sticky="e")
    ttk.Button(actions, text="Cancel", command=panel.destroy).pack(side="right")
    ttk.Button(actions, text="Save Show Info", command=save).pack(side="right", padx=6)
    panel.bind("<Escape>", lambda _: panel.destroy())
    return panel
