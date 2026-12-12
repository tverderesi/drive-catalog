"""Local dialog for labeling physical drives and viewing their saved catalogs."""

import sqlite3
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from app.domain.drive_labels import PREFIXES, next_label, validate_label


class DriveLabelDialog(simpledialog.Dialog):
    def __init__(self, parent, used, category="General", previous=None):
        self.used = used
        self.category = category
        self.previous = previous
        super().__init__(parent, "Physical drive label")

    def body(self, frame):
        ttk.Label(frame, text="Choose a label to print for the drive enclosure.").pack(anchor="w")
        ttk.Label(frame, text="Content type").pack(anchor="w", pady=(10, 3))
        self.category_choice = ttk.Combobox(frame, values=tuple(PREFIXES), state="readonly")
        self.category_choice.set(self.category)
        self.category_choice.pack(fill="x")
        ttk.Label(frame, text="Physical label").pack(anchor="w", pady=(10, 3))
        self.entry = ttk.Entry(frame, width=34)
        self.entry.pack(fill="x")
        self.entry.insert(0, self.previous or next_label(self.category, self.used))
        ttk.Button(frame, text="Use suggested label", command=self.suggest).pack(anchor="w", pady=(6, 0))
        return self.entry

    def suggest(self):
        self.entry.delete(0, "end")
        self.entry.insert(0, next_label(self.category_choice.get(), self.used))

    def validate(self):
        try:
            self.result = validate_label(self.entry.get(), self.used, self.previous)
        except ValueError as error:
            messagebox.showerror("Physical label", str(error), parent=self)
            return False
        return True


def open_drive_registry(parent, registry, on_rename, on_view, display_size, can_rename):
    window = tk.Toplevel(parent)
    window.title("Drive labels")
    window.transient(parent)
    frame = ttk.Frame(window, padding=16, style="Library.TFrame")
    frame.pack(fill="both", expand=True)
    columns = ("label", "root", "scanned", "files", "size")
    table = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse",
                         height=8, style="Library.Treeview")
    for key, title, width in zip(columns, ("Physical label", "Last scanned folder", "Last scan", "Files", "Cataloged size"),
                                 (112, 248, 158, 64, 110)):
        table.heading(key, text=title)
        table.column(key, width=width, stretch=key == "root", anchor="w")
    scroll = ttk.Scrollbar(frame, command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    table.grid(row=0, column=0, sticky="nsew")
    scroll.grid(row=0, column=1, sticky="ns")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    labels = []

    def refresh(selected=None):
        table.delete(*table.get_children())
        labels[:] = []
        for row in registry.rows():
            label = row["label"]
            labels.append(label)
            item = table.insert("", "end", values=(label, row["root"], row["scanned"],
                                                   f"{row['files']:,}", display_size(row["bytes"])))
            if label == selected:
                table.selection_set(item)

    def chosen():
        items = table.selection()
        return table.set(items[0], "label") if items else None

    def copy():
        if (label := chosen()) is not None:
            parent.clipboard_clear()
            parent.clipboard_append(label)

    def view(_=None):
        if (label := chosen()) is not None:
            window.destroy()
            on_view(label)

    def rename():
        if (old := chosen()) is None or not can_rename():
            return
        dialog = DriveLabelDialog(window, labels, registry.suggested_category(old), old)
        if not dialog.result or dialog.result == old or not can_rename():
            return
        try:
            label = registry.rename(old, dialog.result)
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Could not change label", str(error), parent=window)
            return
        on_rename(old, label)
        refresh(label)

    buttons = ttk.Frame(frame, style="Library.TFrame")
    buttons.grid(row=1, column=0, sticky="ew", pady=(12, 0))
    ttk.Button(buttons, text="Change label…", command=rename).pack(side="left")
    ttk.Button(buttons, text="Copy label", command=copy).pack(side="left", padx=8)
    ttk.Button(buttons, text="View files", command=view).pack(side="left")
    ttk.Button(buttons, text="Close", command=window.destroy).pack(side="right")
    table.bind("<Double-1>", view)
    table.bind("<Return>", view)
    window.bind("<Escape>", lambda _: window.destroy())
    refresh()
    return window
